"""
Servidor de la acción /goto para turtlesim (reto del módulo 1.6, Python).

Qué hace
--------
Ofrece ``/goto`` (``curso_interfaces/action/GoTo``): lleva la tortuga
``turtle1`` hasta el punto (x, y) con un controlador proporcional.

- Lee la pose de ``/turtle1/pose`` (``turtlesim_msgs/msg/Pose``).
- Publica velocidades en ``/turtle1/cmd_vel`` (``geometry_msgs/msg/Twist``) a 10 Hz.
- Feedback: distancia restante. Resultado: éxito y distancia final.
- Rechaza objetivos fuera del área de turtlesim; aborta si no recibe la pose
  o si tarda más de 60 s; se puede cancelar (la tortuga se detiene).

Controlador proporcional
------------------------
error_angular = ángulo hacia el objetivo - orientación actual (normalizado a [-pi, pi])
w = K_ANG * error_angular            (gira hacia el objetivo)
v = K_LIN * distancia                (avanza solo si ya está más o menos orientada)

Conceptos de ROS 2 que demuestra
--------------------------------
- Acción que combina un suscriptor (pose) y un publicador (cmd_vel).
- MultiThreadedExecutor + ReentrantCallbackGroup: la pose debe seguir llegando
  mientras execute_callback está en su bucle.

Cómo compilarlo y ejecutarlo
----------------------------
    ros2 run turtlesim turtlesim_node                     # terminal 1
    ros2 run m1_6_ej3_goto_py goto_server                 # terminal 2
    ros2 action send_goal --feedback /goto curso_interfaces/action/GoTo "{x: 2.0, y: 8.0}"

Documentación oficial
---------------------
https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Py.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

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

# Ganancias y límites del controlador (mismos valores en C++).
K_LIN = 1.5            # ganancia lineal [1/s]
K_ANG = 6.0            # ganancia angular [1/s]
MAX_LIN = 2.0          # velocidad lineal máxima
MAX_ANG = 3.0          # velocidad angular máxima [rad/s]
ANGLE_GATE = 0.5       # solo avanza si el error angular es menor [rad]
TOLERANCE = 0.1        # distancia a la que se da por llegado
PERIOD = 0.1           # periodo del bucle de control [s] -> 10 Hz
TIMEOUT = 60.0         # tiempo máximo por objetivo [s]
AREA_MIN, AREA_MAX = 0.0, 11.08  # límites de la ventana de turtlesim


def clamp(value: float, limit: float) -> float:
    """Limita value al intervalo [-limit, limit]."""
    return max(-limit, min(limit, value))


class GoToServer(Node):
    """Nodo que ofrece la acción /goto sobre turtle1."""

    def __init__(self) -> None:
        super().__init__('goto_server')
        group = ReentrantCallbackGroup()
        self.pose_: Pose | None = None
        self.lock_ = threading.Lock()
        # QoS por defecto (profundidad 10): para la pose solo interesa la última.
        self.pose_sub_ = self.create_subscription(
            Pose, '/turtle1/pose', self.pose_callback, 10, callback_group=group)
        self.cmd_pub_ = self.create_publisher(Twist, '/turtle1/cmd_vel', 10)
        self.server_ = ActionServer(
            self, GoTo, '/goto',
            execute_callback=self.execute_callback,
            goal_callback=self.goal_callback,
            cancel_callback=lambda goal_handle: CancelResponse.ACCEPT,
            callback_group=group)
        self.get_logger().info('Acción /goto lista.')

    def pose_callback(self, msg: Pose) -> None:
        """Guarda la última pose recibida."""
        with self.lock_:
            self.pose_ = msg

    def goal_callback(self, goal: GoTo.Goal) -> GoalResponse:
        """Rechaza puntos fuera de la ventana de turtlesim."""
        if not (AREA_MIN <= goal.x <= AREA_MAX and AREA_MIN <= goal.y <= AREA_MAX):
            self.get_logger().warning(
                f'Objetivo ({goal.x:.2f}, {goal.y:.2f}) rechazado: fuera de [0, 11.08]')
            return GoalResponse.REJECT
        return GoalResponse.ACCEPT

    def stop(self) -> None:
        """Publica velocidad cero."""
        self.cmd_pub_.publish(Twist())

    def execute_callback(self, goal_handle: ServerGoalHandle) -> GoTo.Result:
        """Bucle de control hasta llegar, cancelar o agotar el tiempo."""
        gx, gy = goal_handle.request.x, goal_handle.request.y
        self.get_logger().info(f'Yendo a ({gx:.2f}, {gy:.2f})')
        result = GoTo.Result()
        feedback = GoTo.Feedback()
        start = time.monotonic()
        dist = float('inf')
        succeeded = False
        while True:
            with self.lock_:
                pose = self.pose_
            if pose is None:
                if time.monotonic() - start > 2.0:
                    self.get_logger().error(
                        'No llega la pose de /turtle1/pose: ¿turtlesim activo?')
                    goal_handle.abort()
                    break
                time.sleep(PERIOD)
                continue
            dx, dy = gx - pose.x, gy - pose.y
            dist = math.hypot(dx, dy)
            if goal_handle.is_cancel_requested:
                self.stop()
                goal_handle.canceled()
                self.get_logger().info(f'Cancelado a {dist:.2f} del objetivo')
                break
            if dist < TOLERANCE:
                self.stop()
                goal_handle.succeed()
                succeeded = True
                self.get_logger().info(f'Llegada a ({pose.x:.2f}, {pose.y:.2f})')
                break
            if time.monotonic() - start > TIMEOUT:
                self.stop()
                goal_handle.abort()
                self.get_logger().error('Tiempo agotado')
                break
            # --- Ley de control proporcional --------------------------------
            angle_error = math.atan2(dy, dx) - pose.theta
            # Normalizamos a [-pi, pi] para girar siempre por el lado corto.
            angle_error = math.atan2(math.sin(angle_error), math.cos(angle_error))
            cmd = Twist()
            cmd.angular.z = clamp(K_ANG * angle_error, MAX_ANG)
            if abs(angle_error) < ANGLE_GATE:
                cmd.linear.x = clamp(K_LIN * dist, MAX_LIN)
            self.cmd_pub_.publish(cmd)
            feedback.distance_remaining = dist
            goal_handle.publish_feedback(feedback)
            time.sleep(PERIOD)
        result.success = succeeded
        result.final_distance = dist if math.isfinite(dist) else -1.0
        return result


def main(args: list[str] | None = None) -> None:
    """Punto de entrada."""
    try:
        with rclpy.init(args=args):
            node = GoToServer()
            executor = MultiThreadedExecutor()
            executor.add_node(node)
            try:
                executor.spin()
            finally:
                executor.shutdown()
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
