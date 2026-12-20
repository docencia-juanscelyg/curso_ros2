"""
Gestor de patrulla autónoma independiente del stack de navegación (proyecto P3, Python).

Qué hace
--------
Patrulla una lista de waypoints con nombre (``config/patrol.yaml``) enviando cada
uno con la acción ``nav2_msgs/action/NavigateToPose``. Funciona igual con Nav2 que
con EasyNav (a través de ``easynav_nav2_bridge``): el stack se elige en el launch.

- Es un nodo gestionado (lifecycle): ``configure`` lee y valida la ruta, ``activate``
  empieza a patrullar y ``deactivate`` cancela el objetivo y detiene el robot.
- Servicio ``~/pause`` (``std_srvs/srv/SetBool``): ``true`` pausa (cancela el
  objetivo en curso), ``false`` reanuda hacia el mismo waypoint.
- Publica ``patrol_status`` (``curso_interfaces/msg/PatrolStatus``, el mensaje del
  proyecto P1) con el estado, el waypoint actual, las vueltas y la distancia
  restante que informa el feedback de la acción.
- Si un objetivo falla, lo reintenta ``max_retries`` veces y después lo abandona
  y sigue con el siguiente (``PatrolPlan``).
- No envía el primer objetivo hasta que el stack está listo: el servidor de la
  acción existe y la TF ``global_frame -> robot_frame`` (la que publica el
  localizador) está disponible; después espera ``start_delay`` segundos.

Conceptos de ROS 2 que integra (todo el curso)
----------------------------------------------
Parámetros desde YAML (1.7), servicios (1.5), acciones con feedback y cancelación
(1.6), mensajes propios (1.4), TF2 (2.1), nodos gestionados (2.6), tiempo simulado
(2.3) y navegación con Nav2 o EasyNav (3.2-3.5).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-up-to p3_autonomous_nav_py
    source install/setup.bash
    ros2 launch p3_autonomous_nav_py p3.launch.py stack:=nav2      # o stack:=easynav
    ros2 service call /patrol_manager/pause std_srvs/srv/SetBool "{data: true}"
    ros2 topic echo /patrol_status

Documentación oficial
---------------------
- Nodos gestionados:
  https://design.ros2.org/articles/node_lifecycle.html
- NavigateToPose en Nav2:
  https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/
"""

import math

from action_msgs.msg import GoalStatus
from curso_interfaces.msg import PatrolStatus
from nav2_msgs.action import NavigateToPose
import rclpy
from rclpy.action import ActionClient
from rclpy.action.client import ClientGoalHandle
from rclpy.executors import ExternalShutdownException
from rclpy.lifecycle import LifecycleNode, LifecyclePublisher, LifecycleState
from rclpy.lifecycle import TransitionCallbackReturn
from rclpy.service import Service
from rclpy.task import Future
from rclpy.time import Time
from rclpy.timer import Timer
from rclpy.type_support import FeedbackMessage
from std_srvs.srv import SetBool
from tf2_ros import Buffer, TransformListener

from .patrol_logic import PatrolPlan, Waypoint


class PatrolManager(LifecycleNode):
    """Patrulla waypoints con NavigateToPose; pausa, reintentos y estado."""

    def __init__(self) -> None:
        super().__init__('patrol_manager')
        # --- Parámetros ----------------------------------------------------
        # La ruta llega como una lista de nombres y un parámetro por waypoint
        # (waypoints.<nombre>: [x, y, yaw]); así el YAML es legible:
        #   waypoint_names: [puerta, sala_este]
        #   waypoints: {puerta: [0.5, 1.6, 0.0], sala_este: [3.5, -0.5, -1.57]}
        self.declare_parameter('waypoint_names', ['inicio'])
        for name in self.get_parameter('waypoint_names').value:
            # ERROR TÍPICO: no declarar los parámetros que vienen del YAML. rclpy
            # los ignora (o falla) si el nodo no los declara antes de leerlos.
            self.declare_parameter(f'waypoints.{name}', [0.0, 0.0, 0.0])
        self.declare_parameter('laps', 0)                  # 0 = sin fin
        self.declare_parameter('max_retries', 1)
        self.declare_parameter('goal_timeout', 180.0)      # [s] por objetivo
        self.declare_parameter('status_rate_hz', 2.0)
        self.declare_parameter('action_name', 'navigate_to_pose')
        self.declare_parameter('global_frame', 'map')
        self.declare_parameter('robot_frame', 'base_footprint')
        self.declare_parameter('start_delay', 2.0)         # [s] tras ver el stack listo

        # --- Estado (se crea en configure/activate) ------------------------
        self.plan_: PatrolPlan | None = None
        self.client_: ActionClient | None = None
        self.status_pub_: LifecyclePublisher[PatrolStatus] | None = None
        self.pause_srv_: Service | None = None
        self.control_timer_: Timer | None = None
        self.status_timer_: Timer | None = None
        self.state_: int = PatrolStatus.STATE_IDLE
        self.goal_handle_: ClientGoalHandle | None = None
        self.goal_seq_ = 0             # identifica el objetivo en curso
        self.goal_pending_ = False     # hay que enviar el objetivo actual
        self.goal_start_ = 0.0
        self.distance_remaining_ = 0.0
        self.accepted_any_ = False     # el stack ya ha aceptado algún objetivo
        self.stack_ready_ = False      # acción + TF del localizador disponibles
        self.retry_at_ = 0.0           # no reenviar antes de este instante [s]
        # TF2 (módulo 2.1): solo para saber si el localizador ya publica
        # global_frame -> robot_frame. spin_thread=False: el listener usa el
        # executor del propio nodo, no un hilo aparte.
        self.tf_buffer_ = Buffer()
        self.tf_listener_ = TransformListener(self.tf_buffer_, self, spin_thread=False)

    # ------------------------------------------------------------------
    # Transiciones del ciclo de vida
    # ------------------------------------------------------------------
    def on_configure(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Lee y valida la ruta; crea el cliente de acción, el servicio y el publicador."""
        waypoints = []
        for name in self.get_parameter('waypoint_names').value:
            values = list(self.get_parameter(f'waypoints.{name}').value)
            # Validar aquí permite rechazar la transición (FAILURE): el nodo
            # vuelve a unconfigured en vez de patrullar con una ruta rota.
            if len(values) != 3:
                self.get_logger().error(f'waypoints.{name} debe ser [x, y, yaw]')
                return TransitionCallbackReturn.FAILURE
            waypoints.append(Waypoint(name, *[float(v) for v in values]))
        try:
            self.plan_ = PatrolPlan(
                waypoints, self.get_parameter('laps').value,
                self.get_parameter('max_retries').value)
        except ValueError as ex:
            self.get_logger().error(str(ex))
            return TransitionCallbackReturn.FAILURE

        self.client_ = ActionClient(
            self, NavigateToPose, self.get_parameter('action_name').value)
        # Publicador gestionado: solo publica cuando el nodo está activo.
        self.status_pub_ = self.create_lifecycle_publisher(PatrolStatus, 'patrol_status', 10)
        self.pause_srv_ = self.create_service(SetBool, '~/pause', self.on_pause)
        self.get_logger().info(
            'Configurado: ' + ' -> '.join(w.name for w in waypoints) +
            f" ({self.get_parameter('laps').value or 'sin fin'} vueltas)")
        return TransitionCallbackReturn.SUCCESS

    def on_activate(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Empieza (o retoma) la patrulla."""
        # ERROR TÍPICO: olvidar super().on_activate(): el publicador gestionado
        # sigue inactivo y patrol_status no publica nada.
        super().on_activate(state)
        self.state_ = PatrolStatus.STATE_MOVING
        self.goal_pending_ = True
        # Timer de control (10 Hz): envía objetivos cuando toca y vigila el
        # timeout. Timer de estado: publica patrol_status a status_rate_hz.
        self.control_timer_ = self.create_timer(0.1, self.on_control)
        self.status_timer_ = self.create_timer(
            1.0 / self.get_parameter('status_rate_hz').value, self.publish_status)
        self.get_logger().info('Activo: patrullando')
        return TransitionCallbackReturn.SUCCESS

    def on_deactivate(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Cancela el objetivo en curso (el stack detiene el robot) y para los timers."""
        self.cancel_goal()
        self.state_ = PatrolStatus.STATE_IDLE
        self.publish_status()
        self.destroy_timers()
        super().on_deactivate(state)
        self.get_logger().info('Inactivo: patrulla detenida')
        return TransitionCallbackReturn.SUCCESS

    def on_cleanup(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Libera lo creado en configure (vuelta a unconfigured)."""
        self.release()
        return TransitionCallbackReturn.SUCCESS

    def on_shutdown(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Cancela y libera todo antes de terminar."""
        self.cancel_goal()
        self.destroy_timers()
        self.release()
        return TransitionCallbackReturn.SUCCESS

    def destroy_timers(self) -> None:
        for timer in (self.control_timer_, self.status_timer_):
            if timer is not None:
                self.destroy_timer(timer)
        self.control_timer_ = self.status_timer_ = None

    def release(self) -> None:
        if self.client_ is not None:
            self.client_.destroy()
            self.client_ = None
        if self.pause_srv_ is not None:
            self.destroy_service(self.pause_srv_)
            self.pause_srv_ = None
        if self.status_pub_ is not None:
            self.destroy_publisher(self.status_pub_)
            self.status_pub_ = None
        self.plan_ = None

    # ------------------------------------------------------------------
    # Patrulla
    # ------------------------------------------------------------------
    def now_s(self) -> float:
        return self.get_clock().now().nanoseconds * 1e-9

    def on_control(self) -> None:
        """Envía el objetivo pendiente y vigila el timeout del objetivo en curso."""
        if self.plan_ is None or self.client_ is None or self.state_ != PatrolStatus.STATE_MOVING:
            return
        if self.goal_pending_:
            if self.now_s() < self.retry_at_:
                return
            if not self.stack_ready_:
                self.check_stack_ready()
                return
            # server_is_ready() no bloquea: si el servidor ha desaparecido,
            # lo intentamos en el siguiente ciclo.
            if self.client_.server_is_ready():
                self.send_current_goal()
            return
        if self.goal_handle_ is not None and \
                self.now_s() - self.goal_start_ > self.get_parameter('goal_timeout').value:
            self.get_logger().warning(f'{self.plan_.current.name}: timeout, se cancela')
            # El resultado (CANCELED) llegará a on_result y contará como fallo.
            self.goal_handle_.cancel_goal_async()
            self.goal_start_ = math.inf      # no volver a cancelar

    def check_stack_ready(self) -> None:
        """Marca el stack como listo cuando hay acción y TF del localizador."""
        assert self.client_ is not None
        global_frame = self.get_parameter('global_frame').value
        robot_frame = self.get_parameter('robot_frame').value
        # ERROR TÍPICO: enviar el objetivo en cuanto server_is_ready(). Con
        # EasyNav, easynav_nav2_bridge ofrece la acción antes de que EasyNav
        # esté activo, acepta el objetivo y este se pierde: el robot no se
        # mueve y el puente ignora los objetivos siguientes. Los localizadores
        # de los dos stacks solo publican map -> odom cuando están activos.
        # can_transform no bloquea (sin timeout): se vuelve a mirar en el
        # siguiente ciclo del timer.
        if not self.client_.server_is_ready() or \
                not self.tf_buffer_.can_transform(global_frame, robot_frame, Time()):
            return
        self.stack_ready_ = True
        delay = self.get_parameter('start_delay').value
        self.retry_at_ = self.now_s() + delay
        self.get_logger().info(
            f'Stack listo (acción y TF {global_frame} -> {robot_frame}); '
            f'primer objetivo en {delay:.0f} s')

    def send_current_goal(self) -> None:
        assert self.plan_ is not None and self.client_ is not None
        wp = self.plan_.current
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = self.get_parameter('global_frame').value
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x = wp.x
        goal.pose.pose.position.y = wp.y
        goal.pose.pose.orientation.z = math.sin(wp.yaw / 2.0)
        goal.pose.pose.orientation.w = math.cos(wp.yaw / 2.0)
        self.goal_pending_ = False
        # La distancia del objetivo anterior ya no vale: 0 hasta el primer feedback.
        self.distance_remaining_ = 0.0
        self.goal_seq_ += 1
        seq = self.goal_seq_
        self.get_logger().info(f'Hacia {wp.name} ({wp.x:.2f}, {wp.y:.2f})')
        # Capturamos seq en las lambdas: si el objetivo se cancela (pausa) y se
        # envía otro, las respuestas del antiguo se reconocen y se ignoran.
        # ERROR TÍPICO: no distinguir objetivos viejos de nuevos; el CANCELED de
        # una pausa se interpretaría como un fallo del objetivo nuevo.
        self.client_.send_goal_async(
            goal, feedback_callback=self.on_feedback).add_done_callback(
            lambda f: self.on_goal_response(f, seq))

    def on_goal_response(self, future: Future, seq: int) -> None:
        handle = future.result()
        if seq != self.goal_seq_:
            return
        if (handle is None or not handle.accepted) and not self.accepted_any_:
            # bt_navigator (Nav2) crea la acción al configurarse pero rechaza
            # objetivos hasta activarse: un rechazo al arrancar no es un fallo.
            self.get_logger().info(
                'Objetivo rechazado: el stack aún no está activo; reintento en 2 s')
            self.retry_at_ = self.now_s() + 2.0
            self.goal_pending_ = True
            return
        if handle is None or not handle.accepted:
            self.get_logger().warning('Objetivo rechazado')
            self.handle_failure()
            return
        self.goal_handle_ = handle
        self.accepted_any_ = True
        self.goal_start_ = self.now_s()
        handle.get_result_async().add_done_callback(lambda f: self.on_result(f, seq))

    def on_feedback(self, feedback_msg: FeedbackMessage[NavigateToPose.Feedback]) -> None:
        self.distance_remaining_ = feedback_msg.feedback.distance_remaining

    def on_result(self, future: Future, seq: int) -> None:
        result = future.result()
        if seq != self.goal_seq_ or result is None or self.plan_ is None:
            return
        self.goal_handle_ = None
        if self.state_ != PatrolStatus.STATE_MOVING:
            return      # cancelado por una pausa o una desactivación: no cuenta
        name = self.plan_.current.name
        if result.status == GoalStatus.STATUS_SUCCEEDED:
            self.get_logger().info(f'{name} alcanzado')
            self.plan_.on_success()
            if self.plan_.finished:
                self.state_ = PatrolStatus.STATE_FINISHED
                self.get_logger().info(
                    f'Patrulla terminada: {self.plan_.laps_completed} vueltas, '
                    f'{self.plan_.skipped} objetivos abandonados')
                return
        else:
            self.get_logger().warning(f'{name} ha fallado (estado {result.status})')
            self.handle_failure()
            return
        self.goal_pending_ = True

    def handle_failure(self) -> None:
        assert self.plan_ is not None
        failed = self.plan_.current.name
        if self.plan_.on_failure() == 'skip':
            self.get_logger().warning(
                f'Se abandona {failed}; siguiente: {self.plan_.current.name}')
            if self.plan_.finished:
                self.state_ = PatrolStatus.STATE_FINISHED
                return
        self.goal_pending_ = True

    def cancel_goal(self) -> None:
        if self.goal_handle_ is not None:
            self.goal_handle_.cancel_goal_async()
            self.goal_handle_ = None
        # Invalidamos el objetivo en curso: sus respuestas se ignorarán.
        self.goal_seq_ += 1

    def on_pause(self, request: SetBool.Request, response: SetBool.Response) -> SetBool.Response:
        """Pausa (data=true) o reanuda (data=false) la patrulla."""
        if self.state_ == PatrolStatus.STATE_FINISHED:
            response.success, response.message = False, 'la patrulla ya ha terminado'
        elif request.data and self.state_ == PatrolStatus.STATE_MOVING:
            self.cancel_goal()
            self.state_ = PatrolStatus.STATE_PAUSED
            response.success, response.message = True, 'patrulla en pausa'
        elif not request.data and self.state_ == PatrolStatus.STATE_PAUSED:
            self.state_ = PatrolStatus.STATE_MOVING
            self.goal_pending_ = True
            response.success, response.message = True, 'patrulla reanudada'
        else:
            response.success, response.message = False, 'nada que hacer en este estado'
        self.get_logger().info(f'~/pause({request.data}): {response.message}')
        return response

    def publish_status(self) -> None:
        if self.status_pub_ is None or self.plan_ is None:
            return
        msg = PatrolStatus()
        msg.stamp = self.get_clock().now().to_msg()
        msg.state = self.state_
        msg.current_waypoint = self.plan_.index
        msg.total_waypoints = len(self.plan_.waypoints)
        msg.laps_completed = self.plan_.laps_completed
        # En P3 la distancia está en metros (feedback de NavigateToPose).
        msg.distance_to_waypoint = float(self.distance_remaining_)
        self.status_pub_.publish(msg)


def main(args: list[str] | None = None) -> None:
    """Crea el nodo gestionado y lo hace girar."""
    try:
        with rclpy.init(args=args):
            node = PatrolManager()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
