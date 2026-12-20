"""
Servidor de la acción /countdown (solución del ejercicio 1 del módulo 1.6, Python).

Qué hace
--------
Ofrece ``/countdown`` (``soluciones_interfaces/action/Countdown``): cuenta hacia
atrás desde ``start_from`` hasta 0, enviando un feedback cada ``period`` segundos.
Rechaza ``start_from <= 0``; si ``period <= 0``, usa 1 s. Se puede cancelar.

Conceptos de ROS 2 que demuestra
--------------------------------
- Servidor de acción con validación del objetivo, feedback y cancelación.
- MultiThreadedExecutor + ReentrantCallbackGroup para atender la cancelación
  mientras se ejecuta el objetivo.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-up-to m1_6_ej1_countdown_py
    source install/setup.bash
    ros2 run m1_6_ej1_countdown_py countdown_server

Documentación oficial
---------------------
https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Py.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import time

import rclpy
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.action.server import ServerGoalHandle
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from soluciones_interfaces.action import Countdown


class CountdownServer(Node):
    """Nodo que ofrece la acción /countdown."""

    def __init__(self) -> None:
        super().__init__('countdown_server')
        self.server_ = ActionServer(
            self, Countdown, '/countdown',
            execute_callback=self.execute_callback,
            goal_callback=self.goal_callback,
            cancel_callback=self.cancel_callback,
            callback_group=ReentrantCallbackGroup())
        self.get_logger().info('Acción /countdown lista.')

    def goal_callback(self, goal: Countdown.Goal) -> GoalResponse:
        """Acepta solo cuentas atrás desde un número positivo."""
        if goal.start_from <= 0:
            self.get_logger().warning(f'Objetivo rechazado: start_from={goal.start_from} <= 0')
            return GoalResponse.REJECT
        return GoalResponse.ACCEPT

    def cancel_callback(self, goal_handle: ServerGoalHandle) -> CancelResponse:
        """Acepta siempre la cancelación."""
        return CancelResponse.ACCEPT

    def execute_callback(self, goal_handle: ServerGoalHandle) -> Countdown.Result:
        """Cuenta hacia atrás publicando feedback."""
        start = goal_handle.request.start_from
        period = goal_handle.request.period if goal_handle.request.period > 0 else 1.0
        self.get_logger().info(f'Cuenta atrás desde {start} (cada {period:.1f} s)')
        feedback = Countdown.Feedback()
        result = Countdown.Result()
        value = start
        while True:
            if goal_handle.is_cancel_requested:
                goal_handle.canceled()
                self.get_logger().info(f'Cuenta atrás cancelada en {value}')
                result.completed = False
                break
            feedback.current_value = value
            goal_handle.publish_feedback(feedback)
            self.get_logger().info(f'{value}...')
            if value == 0:
                goal_handle.succeed()
                result.completed = True
                break
            time.sleep(period)
            value -= 1
        result.last_value = value
        return result


def main(args: list[str] | None = None) -> None:
    """Punto de entrada."""
    try:
        with rclpy.init(args=args):
            node = CountdownServer()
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
