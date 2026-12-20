"""
Controlador de patrulla de la tortuga (proyecto P1, versión Python).

Qué hace
--------
Calcula los vértices de un polígono regular (número de lados, radio y centro
configurables por parámetros) y envía la tortuga de vértice en vértice usando la
acción ``goto`` (servidor ``goto_server``). Además:

- ofrece el servicio ``~/pause`` (std_srvs/SetBool): ``true`` pausa la patrulla
  (cancela el objetivo en curso) y ``false`` la reanuda;
- publica en ``patrol_status`` (curso_interfaces/msg/PatrolStatus) el estado, el
  vértice objetivo, las vueltas completadas y la distancia restante.

Conceptos de ROS 2 que demuestra
--------------------------------
Integra la fase 1: parámetros, publicador con mensaje propio, servicio, cliente
de acciones asíncrono (objetivo, feedback, resultado y cancelación) y nombres
relativos/privados.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-up-to p1_turtle_patrol_py
    source install/setup.bash
    ros2 launch p1_turtle_patrol_py patrol.launch.py
    ros2 service call /patrol_controller/pause std_srvs/srv/SetBool "{data: true}"

Documentación oficial
---------------------
- Cliente de acciones en Python:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Py.html
- Parámetros: https://docs.ros.org/en/rolling/ROS-Framework/About-Parameters.html
"""

import math

from action_msgs.msg import GoalStatus
from curso_interfaces.action import GoTo
from curso_interfaces.msg import PatrolStatus
import rclpy
from rclpy.action import ActionClient
from rclpy.action.client import ClientGoalHandle
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.task import Future
from rclpy.type_support import FeedbackMessage
from std_srvs.srv import SetBool


class PatrolController(Node):
    """Encadena objetivos GoTo para recorrer un polígono."""

    def __init__(self) -> None:
        super().__init__('patrol_controller')

        # --- Parámetros ------------------------------------------------------
        # El centro por defecto (5.544, 5.544) es donde aparece la tortuga.
        self.declare_parameter('num_sides', 4)
        self.declare_parameter('radius', 3.0)
        self.declare_parameter('center_x', 5.544)
        self.declare_parameter('center_y', 5.544)
        self.declare_parameter('laps', 0)             # 0 = patrullar sin fin
        self.declare_parameter('status_rate_hz', 2.0)

        sides = self.get_parameter('num_sides').value
        if sides < 3:
            # Un polígono necesita al menos 3 lados: corregimos y avisamos en
            # lugar de fallar, para que el sistema arranque igualmente.
            self.get_logger().warning(f'num_sides={sides} no es válido; se usa 3.')
            sides = 3
        self.waypoints_ = self._compute_polygon(
            sides,
            self.get_parameter('radius').value,
            self.get_parameter('center_x').value,
            self.get_parameter('center_y').value)
        self.laps_goal_: int = self.get_parameter('laps').value

        # --- Estado de la patrulla ---------------------------------------------
        # Anotamos int: si no, mypy deduce el tipo literal de la constante.
        self.state_: int = PatrolStatus.STATE_IDLE
        self.current_ = 0
        self.laps_done_ = 0
        self.distance_ = 0.0
        self.goal_handle_: ClientGoalHandle | None = None

        # --- Interfaces de comunicación ----------------------------------------
        # Cliente de acción con nombre relativo: dentro de un namespace se
        # conectará al goto_server de ese mismo namespace.
        self.client_ = ActionClient(self, GoTo, 'goto')
        # '~/pause' es un nombre PRIVADO: se expande a /patrol_controller/pause.
        # Así dos patrullas en el mismo namespace no se pisan el servicio.
        self.create_service(SetBool, '~/pause', self._pause_callback)
        self.status_pub_ = self.create_publisher(PatrolStatus, 'patrol_status', 10)
        self.create_timer(1.0 / self.get_parameter('status_rate_hz').value,
                          self._publish_status)

        # Arranque diferido: un timer de un solo uso espera al servidor sin
        # bloquear el constructor.
        # ERROR TÍPICO: llamar a wait_for_server() en el constructor. Bloquea el
        # arranque del nodo y, en un launch, retrasa a todos los demás.
        self.start_timer_ = self.create_timer(0.5, self._try_start)

        pts = ', '.join(f'({x:.2f}, {y:.2f})' for x, y in self.waypoints_)
        self.get_logger().info(f'Polígono de {len(self.waypoints_)} vértices: {pts}')

    # ------------------------------------------------------------------------
    @staticmethod
    def _compute_polygon(sides: int, radius: float, cx: float,
                         cy: float) -> list[tuple[float, float]]:
        """Devuelve los vértices de un polígono regular centrado en (cx, cy)."""
        return [(cx + radius * math.cos(2.0 * math.pi * i / sides),
                 cy + radius * math.sin(2.0 * math.pi * i / sides))
                for i in range(sides)]

    def _try_start(self) -> None:
        """Comprueba (sin bloquear) si el servidor está listo y empieza."""
        if not self.client_.server_is_ready():
            self.get_logger().info('Esperando al servidor de la acción goto...',
                                   throttle_duration_sec=5.0)
            return
        self.start_timer_.cancel()
        self.state_ = PatrolStatus.STATE_MOVING
        self._send_current_goal()

    def _send_current_goal(self) -> None:
        """Envía como objetivo el vértice actual."""
        x, y = self.waypoints_[self.current_]
        goal = GoTo.Goal()
        goal.x = float(x)
        goal.y = float(y)
        self.get_logger().info(f'Vértice {self.current_} -> ({x:.2f}, {y:.2f})')
        # send_goal_async NO bloquea: devuelve un Future que se completa cuando
        # el servidor acepta o rechaza el objetivo.
        future = self.client_.send_goal_async(goal, feedback_callback=self._feedback_callback)
        future.add_done_callback(self._goal_response_callback)

    def _goal_response_callback(self, future: Future) -> None:
        """El servidor ha respondido a la petición de objetivo."""
        goal_handle = future.result()
        if goal_handle is None or not goal_handle.accepted:
            self.get_logger().error('El servidor rechazó el objetivo; se reintenta en 1 s.')
            self.retry_timer_ = self.create_timer(1.0, self._retry)
            return
        self.goal_handle_ = goal_handle
        goal_handle.get_result_async().add_done_callback(self._result_callback)

    def _retry(self) -> None:
        """Reintento de un solo uso tras un rechazo."""
        self.retry_timer_.cancel()
        if self.state_ == PatrolStatus.STATE_MOVING:
            self._send_current_goal()

    def _feedback_callback(self, feedback_msg: FeedbackMessage[GoTo.Feedback]) -> None:
        """Guarda la distancia restante que envía el servidor."""
        self.distance_ = feedback_msg.feedback.distance_remaining

    def _result_callback(self, future: Future) -> None:
        """Ha terminado el objetivo: decide el siguiente paso."""
        response = future.result()
        self.goal_handle_ = None
        if response is None:
            # El future se completó sin resultado (p. ej. al apagar el nodo).
            return
        if response.status == GoalStatus.STATUS_CANCELED:
            # Cancelado por una pausa: nos quedamos en el mismo vértice.
            return
        if response.status != GoalStatus.STATUS_SUCCEEDED or not response.result.success:
            self.get_logger().warning('El objetivo no terminó con éxito; se repite.')
        else:
            self.current_ += 1
            if self.current_ == len(self.waypoints_):
                self.current_ = 0
                self.laps_done_ += 1
                self.get_logger().info(f'Vuelta {self.laps_done_} completada.')
                if self.laps_goal_ > 0 and self.laps_done_ >= self.laps_goal_:
                    self.state_ = PatrolStatus.STATE_FINISHED
                    self.get_logger().info('Patrulla terminada.')
                    return
        if self.state_ == PatrolStatus.STATE_MOVING:
            self._send_current_goal()

    def _pause_callback(self, request: SetBool.Request,
                        response: SetBool.Response) -> SetBool.Response:
        """Servicio ~/pause: true = pausar, false = reanudar."""
        if request.data:
            if self.state_ != PatrolStatus.STATE_MOVING:
                response.success = False
                response.message = 'La patrulla no está en movimiento.'
                return response
            self.state_ = PatrolStatus.STATE_PAUSED
            if self.goal_handle_ is not None:
                # Cancelación asíncrona: el servidor parará la tortuga.
                self.goal_handle_.cancel_goal_async()
            response.success = True
            response.message = f'Patrulla en pausa en el vértice {self.current_}.'
        else:
            if self.state_ != PatrolStatus.STATE_PAUSED:
                response.success = False
                response.message = 'La patrulla no está en pausa.'
                return response
            self.state_ = PatrolStatus.STATE_MOVING
            self._send_current_goal()
            response.success = True
            response.message = 'Patrulla reanudada.'
        self.get_logger().info(response.message)
        return response

    def _publish_status(self) -> None:
        """Publica el estado periódicamente."""
        msg = PatrolStatus()
        msg.stamp = self.get_clock().now().to_msg()
        msg.state = self.state_
        msg.current_waypoint = self.current_
        msg.total_waypoints = len(self.waypoints_)
        msg.laps_completed = self.laps_done_
        msg.distance_to_waypoint = float(self.distance_)
        self.status_pub_.publish(msg)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada."""
    try:
        with rclpy.init(args=args):
            node = PatrolController()
            try:
                # Aquí basta el executor de un hilo: ningún callback bloquea,
                # todo es asíncrono (futures + callbacks).
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
