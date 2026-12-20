r"""
Recorre una lista de waypoints con la acción NavigateToPose de Nav2 (módulo 3.2, Python).

Qué hace
--------
Lee del parámetro ``waypoints`` una lista plana ``[x1, y1, yaw1, x2, y2, yaw2, ...]``
(en el frame ``frame_id``, por defecto ``map``) y envía cada waypoint, uno tras
otro, como objetivo de la acción ``nav2_msgs/action/NavigateToPose``:

- Mientras navega, informa del feedback cada ``feedback_period`` segundos:
  distancia que queda, tiempo navegando y recuperaciones ejecutadas.
- Al terminar cada objetivo informa del resultado (éxito, abortado o
  cancelado, con el código de error de Nav2) y pasa al siguiente.
- Al final escribe un resumen y el programa termina.

El nombre de la acción es un parámetro (``action_name``): con el puente
``easynav_nav2_bridge`` (módulo 3.5) el mismo nodo manda objetivos a EasyNav.

Conceptos de ROS 2 que demuestra
--------------------------------
- Cliente de acción (``rclpy.action.ActionClient``) con llamadas asíncronas:
  ``send_goal_async`` y ``get_result_async`` con callbacks encadenados, sin
  bloquear nunca dentro de un callback (módulos 1.6 y 2.5).
- La acción ``NavigateToPose`` de Nav2: objetivo, feedback y resultado.
- Terminar un nodo cuando acaba su trabajo con un ``Future`` y
  ``rclpy.spin_until_future_complete``.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_2_nav2_py
    source install/setup.bash
    ros2 launch curso_navigation nav2.launch.py          # en otra terminal
    ros2 run m3_2_nav2_py nav_goal_sender --ros-args -p use_sim_time:=true \
      -p waypoints:="[3.5, -0.5, 0.0, -3.0, 0.0, 3.14]"

Documentación oficial
---------------------
- Acciones: https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Py.html
- NavigateToPose: https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/
"""  # noqa: E501

import math

from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped
from lifecycle_msgs.msg import State
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
import rclpy
from rclpy.action import ActionClient
from rclpy.action.client import ClientGoalHandle
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.task import Future
from rclpy.type_support import FeedbackMessage, GetResultServiceResponse

# Tipo del «goal handle» de NavigateToPose (objetivo, resultado, feedback, interfaz).
NavGoalHandle = ClientGoalHandle[NavigateToPose.Goal, NavigateToPose.Result,
                                 NavigateToPose.Feedback, NavigateToPose.Impl]

# Nombres legibles de los estados finales de un objetivo (action_msgs/GoalStatus).
STATUS_NAMES = {
    GoalStatus.STATUS_SUCCEEDED: 'SUCCEEDED',
    GoalStatus.STATUS_ABORTED: 'ABORTED',
    GoalStatus.STATUS_CANCELED: 'CANCELED',
}


def parse_waypoints(flat: list[float]) -> list[tuple[float, float, float]]:
    """
    Convierte [x1, y1, yaw1, x2, ...] en [(x1, y1, yaw1), ...].

    Lanza ValueError si la longitud no es múltiplo de 3.
    """
    if len(flat) == 0 or len(flat) % 3 != 0:
        raise ValueError(
            f'«waypoints» debe tener 3 números por waypoint (x, y, yaw); tiene {len(flat)}')
    return [(flat[i], flat[i + 1], flat[i + 2]) for i in range(0, len(flat), 3)]


class NavGoalSender(Node):
    """Envía los waypoints uno a uno a /navigate_to_pose y resume el resultado."""

    def __init__(self) -> None:
        super().__init__('nav_goal_sender')

        # --- Parámetros ------------------------------------------------------
        # Por defecto: cruzar la puerta hasta la sala este y volver al inicio.
        self.declare_parameter('waypoints', [3.5, -0.5, 0.0, -3.0, 0.0, 3.14])
        self.declare_parameter('frame_id', 'map')
        self.declare_parameter('action_name', 'navigate_to_pose')
        self.declare_parameter('feedback_period', 2.0)
        # BT XML opcional (ruta absoluta); vacío = el BT por defecto de bt_navigator.
        self.declare_parameter('behavior_tree', '')
        # Nodo gestionado (lifecycle) que sirve la acción: se espera a que esté
        # «active». Vacío = no comprobarlo (p. ej. con el puente de EasyNav).
        self.declare_parameter('navigator_node', 'bt_navigator')
        self.waypoints = parse_waypoints(list(self.get_parameter('waypoints').value))
        self.frame_id: str = self.get_parameter('frame_id').value
        self.feedback_period: float = self.get_parameter('feedback_period').value
        self.behavior_tree: str = self.get_parameter('behavior_tree').value
        action_name: str = self.get_parameter('action_name').value

        # --- Cliente de acción -------------------------------------------------
        self.client = ActionClient(self, NavigateToPose, action_name)
        navigator_node: str = self.get_parameter('navigator_node').value
        self.state_client = (self.create_client(GetState, f'{navigator_node}/get_state')
                             if navigator_node else None)
        self.state_request_pending = False
        self.index = 0
        self.succeeded = 0
        self.last_feedback_log = self.get_clock().now()
        self.start_time = self.get_clock().now()
        self.goal_start = self.get_clock().now()
        # Future que se completa al terminar todos los waypoints: main() hace
        # spin hasta que esté listo y entonces el programa acaba.
        self.done: Future[bool] = Future()

        # Esperamos a Nav2 con un timer en lugar de wait_for_server() bloqueante:
        # el nodo sigue respondiendo (parámetros, /clock...).
        # ERROR TÍPICO: comprobar solo que el servidor de la acción existe.
        # bt_navigator lo crea al CONFIGURARSE, pero rechaza los objetivos hasta
        # que el lifecycle manager lo ACTIVA: hay que esperar al estado «active».
        self.wait_timer = self.create_timer(1.0, self.wait_for_server)
        self.get_logger().info(
            f'{len(self.waypoints)} waypoints en «{self.frame_id}»; esperando la acción '
            f'/{action_name}...')

    def wait_for_server(self) -> None:
        """Arranca el recorrido cuando la acción existe y el navegador está activo."""
        if not self.client.server_is_ready():
            return
        if self.state_client is None:
            self.start()
            return
        # Pregunta asíncrona al servicio <navigator_node>/get_state del nodo
        # gestionado; la respuesta llega a on_state.
        if self.state_request_pending or not self.state_client.service_is_ready():
            return
        self.state_request_pending = True
        self.state_client.call_async(GetState.Request()).add_done_callback(self.on_state)

    def on_state(self, future: Future[GetState.Response]) -> None:
        """Empieza solo si el navegador está en el estado «active»."""
        self.state_request_pending = False
        response = future.result()
        if response is not None and response.current_state.id == State.PRIMARY_STATE_ACTIVE:
            self.start()

    def start(self) -> None:
        """Detiene la espera y envía el primer waypoint."""
        self.wait_timer.cancel()
        self.get_logger().info('Nav2 activo: empieza el recorrido')
        self.start_time = self.get_clock().now()
        self.send_next()

    def send_next(self) -> None:
        """Envía el siguiente waypoint o termina si ya no quedan."""
        if self.index >= len(self.waypoints):
            self.finish()
            return
        x, y, yaw = self.waypoints[self.index]
        goal = NavigateToPose.Goal()
        goal.pose = PoseStamped()
        goal.pose.header.frame_id = self.frame_id
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x = x
        goal.pose.pose.position.y = y
        goal.pose.pose.orientation.z = math.sin(yaw / 2.0)
        goal.pose.pose.orientation.w = math.cos(yaw / 2.0)
        goal.behavior_tree = self.behavior_tree
        self.get_logger().info(
            f'Waypoint {self.index + 1}/{len(self.waypoints)}: enviando ({x:.2f}, {y:.2f}, '
            f'{yaw:.2f} rad)')
        self.goal_start = self.get_clock().now()
        # El primer informe de feedback llegará feedback_period s después.
        self.last_feedback_log = self.goal_start
        # Asíncrono: send_goal_async devuelve un Future al momento. Encadenamos
        # callbacks en vez de esperar, así el executor sigue procesando el
        # feedback y el resto de mensajes.
        send_future = self.client.send_goal_async(goal, feedback_callback=self.on_feedback)
        send_future.add_done_callback(self.on_goal_response)

    def on_goal_response(self, future: Future[NavGoalHandle]) -> None:
        """Comprueba si Nav2 aceptó el objetivo y pide el resultado."""
        handle = future.result()
        if handle is None or not handle.accepted:
            self.get_logger().error(f'Waypoint {self.index + 1}: objetivo RECHAZADO')
            self.index += 1
            self.send_next()
            return
        handle.get_result_async().add_done_callback(self.on_result)

    def on_feedback(self, feedback_msg: FeedbackMessage[NavigateToPose.Feedback]) -> None:
        """Informa del progreso como mucho una vez cada feedback_period segundos."""
        now = self.get_clock().now()
        if (now - self.last_feedback_log).nanoseconds < self.feedback_period * 1e9:
            return
        self.last_feedback_log = now
        fb = feedback_msg.feedback
        nav_time = fb.navigation_time.sec + fb.navigation_time.nanosec * 1e-9
        self.get_logger().info(
            f'  quedan {fb.distance_remaining:.2f} m | {nav_time:.1f} s navegando | '
            f'{fb.number_of_recoveries} recuperaciones')

    def on_result(
            self, future: Future[GetResultServiceResponse[NavigateToPose.Result]]) -> None:
        """Informa del resultado del waypoint y pasa al siguiente."""
        response = future.result()
        if response is None:
            return
        status_name = STATUS_NAMES.get(response.status, f'estado {response.status}')
        elapsed = (self.get_clock().now() - self.goal_start).nanoseconds * 1e-9
        if response.status == GoalStatus.STATUS_SUCCEEDED:
            self.succeeded += 1
            self.get_logger().info(
                f'Waypoint {self.index + 1}: {status_name} en {elapsed:.1f} s')
        else:
            # error_code y error_msg los rellena el servidor de Nav2 que falló
            # (planificador, controlador...): son la primera pista al depurar.
            result = response.result
            self.get_logger().warning(
                f'Waypoint {self.index + 1}: {status_name} en {elapsed:.1f} s '
                f'(error_code={result.error_code}, «{result.error_msg}»)')
        self.index += 1
        self.send_next()

    def finish(self) -> None:
        """Escribe el resumen y completa el Future para terminar el programa."""
        total = (self.get_clock().now() - self.start_time).nanoseconds * 1e-9
        self.get_logger().info(
            f'Recorrido terminado: {self.succeeded}/{len(self.waypoints)} waypoints '
            f'alcanzados en {total:.1f} s')
        self.done.set_result(True)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: hace spin hasta terminar todos los waypoints."""
    try:
        with rclpy.init(args=args):
            node = NavGoalSender()
            try:
                rclpy.spin_until_future_complete(node, node.done)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
