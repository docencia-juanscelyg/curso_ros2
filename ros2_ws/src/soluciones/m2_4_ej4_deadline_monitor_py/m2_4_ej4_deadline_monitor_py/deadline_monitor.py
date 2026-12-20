"""
Vigilante de un topic con la política deadline (reto del módulo 2.4, Python).

Qué hace
--------
Se suscribe a ``/qos_chatter`` exigiendo un *deadline* de ``deadline_ms``: el
middleware avisa cada vez que pasa ese tiempo sin recibir un mensaje. El nodo
escribe un aviso cuando el publicador se calla y otro cuando vuelve.
Para que haya comunicación, el publicador debe **ofrecer** un deadline igual o
menor (``qos_talker --ros-args -p deadline_ms:=200``).

Conceptos de ROS 2 que demuestra
--------------------------------
- Política ``deadline`` y su evento (``SubscriptionEventCallbacks.deadline``).
- Compatibilidad: deadline ofrecido <= deadline pedido.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m2_4_ej4_deadline_monitor_py
    source install/setup.bash
    ros2 run m2_4_qos_py qos_talker --ros-args -p deadline_ms:=200          # terminal 1
    ros2 run m2_4_ej4_deadline_monitor_py deadline_monitor                  # terminal 2
    # En la terminal 1: Ctrl+Z congela el talker; fg lo reanuda.

Documentación oficial
---------------------
- Calidad de servicio:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html
"""  # noqa: E501

import rclpy
from rclpy.duration import Duration
from rclpy.event_handler import (
    QoSRequestedDeadlineMissedInfo, QoSRequestedIncompatibleQoSInfo,
    SubscriptionEventCallbacks)
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_policy_name_from_kind, QoSProfile, ReliabilityPolicy
from std_msgs.msg import String


class DeadlineMonitor(Node):
    """Avisa cuando un topic deja de recibir mensajes a tiempo."""

    def __init__(self) -> None:
        super().__init__('deadline_monitor')
        self.declare_parameter('deadline_ms', 500)
        self.deadline_ms_: int = self.get_parameter('deadline_ms').value
        self.silent_ = False

        qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
        qos.deadline = Duration(nanoseconds=self.deadline_ms_ * 1_000_000)
        events = SubscriptionEventCallbacks(
            deadline=self.on_deadline_missed,
            incompatible_qos=self.on_incompatible_qos)
        self.subscription_ = self.create_subscription(
            String, '/qos_chatter', self.chatter_callback, qos, event_callbacks=events)
        self.get_logger().info(
            f'Vigilando /qos_chatter: aviso si pasan más de {self.deadline_ms_} ms sin mensajes')

    def chatter_callback(self, msg: String) -> None:
        """Si veníamos de un silencio, avisa de que el publicador ha vuelto."""
        if self.silent_:
            self.silent_ = False
            seq = msg.data.split(':', 1)[0]
            self.get_logger().info(f'Vuelven a llegar mensajes (secuencia {seq})')

    def on_deadline_missed(self, info: QoSRequestedDeadlineMissedInfo) -> None:
        """El middleware avisa: se ha cumplido el plazo sin mensajes."""
        # El evento se repite en cada periodo de silencio; solo lo escribimos
        # al empezar el silencio para no inundar la terminal.
        if not self.silent_:
            self.silent_ = True
            self.get_logger().warning(
                f'Plazo incumplido: más de {self.deadline_ms_} ms sin mensajes '
                f'(plazos incumplidos en total: {info.total_count})')

    def on_incompatible_qos(self, info: QoSRequestedIncompatibleQoSInfo) -> None:
        """El publicador no promete un deadline suficiente (o ninguno)."""
        policy = qos_policy_name_from_kind(info.last_policy_kind)
        self.get_logger().warning(
            f'QoS incompatible con un publicador: política {policy}. '
            f'El publicador debe ofrecer deadline_ms <= {self.deadline_ms_}')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = DeadlineMonitor()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
