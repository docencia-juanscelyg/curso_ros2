"""
Servidor de la acción GoTo para turtlesim (proyecto P1, versión Python).

Qué hace
--------
Ofrece la acción ``goto`` (curso_interfaces/action/GoTo). Cuando recibe un objetivo
(x, y), lleva la tortuga hasta él con un controlador proporcional: lee la pose en
``turtle1/pose`` y publica velocidades en ``turtle1/cmd_vel``. Mientras tanto envía
como feedback la distancia restante y, si se cancela el objetivo, detiene la tortuga.

Conceptos de ROS 2 que demuestra
--------------------------------
- Servidor de acciones (``rclpy.action.ActionServer``): aceptar/rechazar objetivos,
  feedback, cancelación y resultado.
- Suscripción + publicación dentro del mismo nodo (bucle de control).
- ``MultiThreadedExecutor`` + ``ReentrantCallbackGroup``: el bucle de la acción y la
  suscripción a la pose se ejecutan a la vez sin bloquearse.
- Parámetros con valores por defecto (configurables desde YAML en el launch).
- Nombres relativos (``turtle1/pose``) para que el nodo funcione dentro de un namespace.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-up-to p1_turtle_patrol_py
    source install/setup.bash
    ros2 run turtlesim turtlesim_node            # terminal 1
    ros2 run p1_turtle_patrol_py goto_server     # terminal 2
    ros2 action send_goal --feedback /goto curso_interfaces/action/GoTo "{x: 8.0, y: 8.0}"

Documentación oficial
---------------------
- Acciones: https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Actions.html
- Servidor/cliente de acciones en Python:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Py.html
- Executors y callback groups:
  https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html
"""

import math
import threading
import time

from curso_interfaces.action import GoTo
from geometry_msgs.msg import Twist
import rclpy
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.action.server import ServerGoalHandle
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from turtlesim_msgs.msg import Pose


def normalize_angle(angle: float) -> float:
    """Lleva un ángulo al intervalo [-pi, pi] para girar siempre por el lado corto."""
    return math.atan2(math.sin(angle), math.cos(angle))


class GoToServer(Node):
    """Nodo que mueve la tortuga hasta un punto mediante la acción GoTo."""

    def __init__(self) -> None:
        super().__init__('goto_server')

        # --- Parámetros ------------------------------------------------------
        # Ganancias del controlador proporcional y tolerancia de llegada. Se
        # declaran como parámetros para poder ajustarlos desde el YAML sin
        # recompilar (módulo 1.7).
        self.declare_parameter('linear_gain', 1.5)
        self.declare_parameter('angular_gain', 6.0)
        self.declare_parameter('max_linear_speed', 2.0)
        self.declare_parameter('tolerance', 0.1)
        self.declare_parameter('control_rate_hz', 20.0)

        # --- Estado compartido entre hilos --------------------------------
        # La pose la escribe el callback de la suscripción y la lee el bucle de
        # la acción, que corre en OTRO hilo (MultiThreadedExecutor). Un Lock
        # evita leer una pose a medio escribir.
        self._pose: Pose | None = None
        self._pose_lock = threading.Lock()
        # Solo se ejecuta un objetivo a la vez: con este indicador rechazamos
        # los que lleguen mientras la tortuga ya se está moviendo.
        self._busy = False

        # --- Callback group reentrante ----------------------------------------
        # Por defecto, todos los callbacks de un nodo están en un grupo
        # "mutuamente excluyente": nunca se ejecutan dos a la vez. El
        # execute_callback de la acción dura varios segundos; si compartiera
        # grupo con la suscripción, la pose no se actualizaría mientras dura.
        # ERROR TÍPICO: usar el executor de un solo hilo con un execute_callback
        # que hace un bucle largo: la pose queda "congelada" y la tortuga gira
        # sin parar.
        group = ReentrantCallbackGroup()

        # --- Publicador y suscriptor -------------------------------------------
        # Nombres RELATIVOS (sin "/" inicial): si el nodo se lanza en el
        # namespace /robot1, usará /robot1/turtle1/pose automáticamente.
        self._cmd_pub = self.create_publisher(Twist, 'turtle1/cmd_vel', 10)
        self.create_subscription(Pose, 'turtle1/pose', self._pose_callback, 10,
                                 callback_group=group)

        # --- Servidor de la acción -------------------------------------------
        # goal_callback decide si se acepta un objetivo, cancel_callback si se
        # acepta una cancelación y execute_callback hace el trabajo.
        self._action_server = ActionServer(
            self, GoTo, 'goto',
            execute_callback=self._execute_callback,
            goal_callback=self._goal_callback,
            cancel_callback=self._cancel_callback,
            callback_group=group)

        self.get_logger().info('Servidor de la acción goto listo.')

    # ------------------------------------------------------------------------
    def _pose_callback(self, msg: Pose) -> None:
        """Guarda la última pose recibida de turtlesim."""
        with self._pose_lock:
            self._pose = msg

    def _goal_callback(self, goal_request: GoTo.Goal) -> GoalResponse:
        """Acepta el objetivo solo si está dentro del mundo y no hay otro en curso."""
        inside = 0.0 <= goal_request.x <= 11.1 and 0.0 <= goal_request.y <= 11.1
        if not inside:
            self.get_logger().warning(
                f'Objetivo rechazado: ({goal_request.x:.2f}, {goal_request.y:.2f}) '
                'está fuera del mundo de turtlesim.')
            return GoalResponse.REJECT
        if self._busy:
            self.get_logger().warning('Objetivo rechazado: ya hay uno en curso.')
            return GoalResponse.REJECT
        # Lo marcamos ocupado aquí (y no en execute) para que un segundo
        # objetivo que llegue justo después también se rechace.
        self._busy = True
        return GoalResponse.ACCEPT

    def _cancel_callback(self, goal_handle: ServerGoalHandle) -> CancelResponse:
        """Acepta siempre la cancelación: parar la tortuga es seguro."""
        self.get_logger().info('Cancelación solicitada.')
        return CancelResponse.ACCEPT

    def _stop(self) -> None:
        """Publica velocidad cero."""
        self._cmd_pub.publish(Twist())

    def _execute_callback(self, goal_handle: ServerGoalHandle) -> GoTo.Result:
        """Bucle de control: se ejecuta hasta llegar, o hasta que se cancele."""
        target_x = goal_handle.request.x
        target_y = goal_handle.request.y
        self.get_logger().info(f'Yendo a ({target_x:.2f}, {target_y:.2f})')

        k_lin = self.get_parameter('linear_gain').value
        k_ang = self.get_parameter('angular_gain').value
        v_max = self.get_parameter('max_linear_speed').value
        tolerance = self.get_parameter('tolerance').value
        period = 1.0 / self.get_parameter('control_rate_hz').value

        result = GoTo.Result()
        feedback = GoTo.Feedback()
        distance = float('inf')
        try:
            while rclpy.ok():
                # 1) ¿Nos han cancelado? Paramos y devolvemos el resultado.
                if goal_handle.is_cancel_requested:
                    self._stop()
                    goal_handle.canceled()
                    result.success = False
                    result.final_distance = distance
                    self.get_logger().info('Objetivo cancelado.')
                    return result

                with self._pose_lock:
                    pose = self._pose
                if pose is None:
                    # Aún no ha llegado ninguna pose: ¿está turtlesim en marcha?
                    time.sleep(period)
                    continue

                # 2) Error de posición y de orientación.
                dx = target_x - pose.x
                dy = target_y - pose.y
                distance = math.hypot(dx, dy)
                heading_error = normalize_angle(math.atan2(dy, dx) - pose.theta)

                # 3) ¿Hemos llegado?
                if distance < tolerance:
                    break

                # 4) Controlador proporcional. Si el error de orientación es
                # grande, primero gira en el sitio (velocidad lineal casi nula):
                # así la trayectoria es más limpia.
                cmd = Twist()
                cmd.angular.z = k_ang * heading_error
                if abs(heading_error) < 0.5:
                    cmd.linear.x = min(k_lin * distance, v_max)
                self._cmd_pub.publish(cmd)

                # 5) Feedback para el cliente.
                feedback.distance_remaining = distance
                goal_handle.publish_feedback(feedback)

                # time.sleep es aceptable aquí porque este callback corre en su
                # propio hilo del MultiThreadedExecutor.
                time.sleep(period)
        finally:
            self._busy = False

        self._stop()
        goal_handle.succeed()
        result.success = True
        result.final_distance = distance
        self.get_logger().info(f'Objetivo alcanzado (error {distance:.3f}).')
        return result


def main(args: list[str] | None = None) -> None:
    """Arranca el nodo con un executor multihilo."""
    try:
        with rclpy.init(args=args):
            node = GoToServer()
            # MultiThreadedExecutor: varios hilos procesan callbacks a la vez
            # (necesario para el callback group reentrante, ver más arriba).
            executor = MultiThreadedExecutor()
            executor.add_node(node)
            try:
                executor.spin()
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
