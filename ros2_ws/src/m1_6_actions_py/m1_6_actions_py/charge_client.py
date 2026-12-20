"""
Cliente de la acción /charge_battery (módulo 1.6, versión Python).

Qué hace
--------
Envía un objetivo de carga (primer argumento, 80 por defecto), escribe el
feedback a medida que llega y, al final, el resultado. Si se pasa un segundo
argumento N, CANCELA el objetivo al cabo de N segundos.

    ros2 run m1_6_actions_py charge_client          # carga hasta el 80 %
    ros2 run m1_6_actions_py charge_client 60       # carga hasta el 60 %
    ros2 run m1_6_actions_py charge_client 90 3     # cancela a los 3 s

Conceptos de ROS 2 que demuestra
--------------------------------
- ``ActionClient``: ``wait_for_server``, ``send_goal_async`` con callback de
  feedback, ``get_result_async`` y ``cancel_goal_async``.
- Las tres fases de una acción vistas desde el cliente: aceptación del
  objetivo, feedback y resultado (con su estado final).

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-up-to m1_6_actions_py
    source install/setup.bash
    ros2 run m1_6_actions_py battery_charger        # terminal 1
    ros2 run m1_6_actions_py charge_client 60       # terminal 2

Documentación oficial
---------------------
https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Py.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import sys

from action_msgs.msg import GoalStatus
from curso_interfaces.action import ChargeBattery
import rclpy
from rclpy.action import ActionClient
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
# FeedbackMessage es el tipo genérico con el que rclpy anota el callback de feedback.
from rclpy.type_support import FeedbackMessage
from rclpy.utilities import remove_ros_args

# Traducción de los códigos de estado finales (action_msgs/msg/GoalStatus).
STATUS_NAMES = {
    GoalStatus.STATUS_SUCCEEDED: 'SUCCEEDED',
    GoalStatus.STATUS_CANCELED: 'CANCELED',
    GoalStatus.STATUS_ABORTED: 'ABORTED',
}


class ChargeClient(Node):
    """Nodo cliente de la acción /charge_battery."""

    def __init__(self) -> None:
        super().__init__('charge_client')
        # El tipo y el nombre deben coincidir con los del servidor.
        self.client_ = ActionClient(self, ChargeBattery, '/charge_battery')

    def feedback_callback(self, feedback_msg: FeedbackMessage[ChargeBattery.Feedback]) -> None:
        """Se ejecuta cada vez que llega un feedback."""
        # Lo que llega es un FeedbackMessage: el feedback está en .feedback
        # (además lleva el goal_id, para distinguir entre varios objetivos).
        pct = feedback_msg.feedback.current_percentage
        self.get_logger().info(f'Feedback: {pct:.1f} %')

    def run(self, target: float, cancel_after: float | None) -> None:
        """Envía el objetivo, procesa feedback y espera el resultado."""
        if not self.client_.wait_for_server(timeout_sec=5.0):
            self.get_logger().error('El servidor /charge_battery no está disponible')
            return

        goal = ChargeBattery.Goal()
        goal.target_percentage = target
        self.get_logger().info(f'Enviando objetivo: {target:.1f} %')
        # --- Fase 1: enviar el objetivo y esperar si se acepta ---------------
        send_future = self.client_.send_goal_async(goal, feedback_callback=self.feedback_callback)
        rclpy.spin_until_future_complete(self, send_future)
        goal_handle = send_future.result()
        if goal_handle is None or not goal_handle.accepted:
            self.get_logger().warning('Objetivo RECHAZADO por el servidor')
            return
        self.get_logger().info('Objetivo aceptado')

        # --- Fase 2: esperar el resultado (mientras llega el feedback) ------
        result_future = goal_handle.get_result_async()
        if cancel_after is not None:
            # Esperamos como mucho cancel_after segundos...
            rclpy.spin_until_future_complete(self, result_future, timeout_sec=cancel_after)
            if not result_future.done():
                # ... y si no ha terminado, pedimos la cancelación.
                self.get_logger().info(f'Cancelando tras {cancel_after:.1f} s...')
                cancel_future = goal_handle.cancel_goal_async()
                rclpy.spin_until_future_complete(self, cancel_future)
        # El resultado llega también tras una cancelación (con estado CANCELED).
        rclpy.spin_until_future_complete(self, result_future)

        # --- Fase 3: resultado ------------------------------------------------
        wrapped = result_future.result()
        if wrapped is None:
            return
        status = STATUS_NAMES.get(wrapped.status, str(wrapped.status))
        self.get_logger().info(
            f'Resultado [{status}]: {wrapped.result.final_percentage:.1f} % '
            f'en {wrapped.result.elapsed_seconds:.1f} s')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: charge_client [objetivo] [cancelar_tras_s]."""
    user_args = remove_ros_args(args if args is not None else sys.argv)
    try:
        target = float(user_args[1]) if len(user_args) > 1 else 80.0
        cancel_after = float(user_args[2]) if len(user_args) > 2 else None
    except ValueError:
        print('Uso: charge_client [objetivo_%] [cancelar_tras_segundos]')
        return
    try:
        with rclpy.init(args=args):
            node = ChargeClient()
            try:
                node.run(target, cancel_after)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
