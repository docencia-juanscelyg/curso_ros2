"""
Cliente de la acción /countdown (solución del ejercicio 1 del módulo 1.6, Python).

Qué hace
--------
``countdown_client <desde> [periodo]``: envía el objetivo, escribe cada feedback
y el resultado final.

Conceptos de ROS 2 que demuestra
--------------------------------
- ActionClient: send_goal_async con feedback y get_result_async.

Cómo compilarlo y ejecutarlo
----------------------------
    ros2 run m1_6_ej1_countdown_py countdown_server        # terminal 1
    ros2 run m1_6_ej1_countdown_py countdown_client 5 0.5  # terminal 2

Documentación oficial
---------------------
https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Py.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import sys

import rclpy
from rclpy.action import ActionClient
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.type_support import FeedbackMessage
from rclpy.utilities import remove_ros_args
from soluciones_interfaces.action import Countdown


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: countdown_client <desde> [periodo]."""
    user_args = remove_ros_args(args if args is not None else sys.argv)
    try:
        start = int(user_args[1]) if len(user_args) > 1 else 5
        period = float(user_args[2]) if len(user_args) > 2 else 1.0
    except ValueError:
        print('Uso: countdown_client <desde> [periodo]')
        return
    try:
        with rclpy.init(args=args):
            node = Node('countdown_client')
            try:
                client = ActionClient(node, Countdown, '/countdown')
                if not client.wait_for_server(timeout_sec=5.0):
                    node.get_logger().error('El servidor /countdown no está disponible')
                    return
                goal = Countdown.Goal()
                goal.start_from = start
                goal.period = period

                def on_feedback(msg: FeedbackMessage[Countdown.Feedback]) -> None:
                    node.get_logger().info(f'Feedback: {msg.feedback.current_value}')

                send_future = client.send_goal_async(goal, feedback_callback=on_feedback)
                rclpy.spin_until_future_complete(node, send_future)
                goal_handle = send_future.result()
                if goal_handle is None or not goal_handle.accepted:
                    node.get_logger().warning('Objetivo RECHAZADO')
                    return
                result_future = goal_handle.get_result_async()
                rclpy.spin_until_future_complete(node, result_future)
                wrapped = result_future.result()
                if wrapped is not None:
                    node.get_logger().info(
                        f'Resultado: completed={wrapped.result.completed}, '
                        f'last_value={wrapped.result.last_value}')
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
