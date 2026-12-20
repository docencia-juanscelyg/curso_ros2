"""
Publicador con QoS configurable (módulo 2.4, Python).

Qué hace
--------
Publica ``std_msgs/msg/String`` en ``/qos_chatter`` a ``rate_hz``. Cada mensaje
empieza por su número de secuencia (``"17:"``) seguido de ``payload_size`` bytes
de relleno: así el suscriptor puede contar los mensajes perdidos y podemos hacer
los mensajes tan grandes como queramos.
Avisa si algún suscriptor pide un QoS incompatible con el que ofrece.

Conceptos de ROS 2 que demuestra
--------------------------------
- ``QoSProfile`` con fiabilidad, durabilidad e historial configurables.
- Eventos de QoS del publicador (``PublisherEventCallbacks``): QoS incompatible.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m2_4_qos_py
    source install/setup.bash
    ros2 run m2_4_qos_py qos_talker
    ros2 run m2_4_qos_py qos_talker --ros-args -p reliability:=best_effort -p rate_hz:=100.0

Documentación oficial
---------------------
- Calidad de servicio:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html
"""  # noqa: E501

from m2_4_qos_py.qos_utils import describe, qos_from_parameters
import rclpy
from rclpy.event_handler import PublisherEventCallbacks, QoSOfferedIncompatibleQoSInfo
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_policy_name_from_kind
from std_msgs.msg import String


class QosTalker(Node):
    """Publica mensajes numerados con el QoS indicado por parámetros."""

    def __init__(self) -> None:
        super().__init__('qos_talker')
        qos = qos_from_parameters(self)
        self.declare_parameter('rate_hz', 10.0)
        self.declare_parameter('payload_size', 0)
        rate_hz: float = self.get_parameter('rate_hz').value
        self.padding_ = 'x' * self.get_parameter('payload_size').value
        self.seq_ = 0

        # --- Eventos de QoS ---------------------------------------------------
        # El middleware avisa cuando un suscriptor del mismo topic pide algo que
        # este publicador no ofrece (p. ej. RELIABLE frente a BEST_EFFORT). Sin
        # este callback, la incompatibilidad es silenciosa: simplemente no hay
        # comunicación (rclpy y rclcpp solo escriben un aviso genérico).
        events = PublisherEventCallbacks(incompatible_qos=self.on_incompatible_qos)
        self.publisher_ = self.create_publisher(
            String, '/qos_chatter', qos, event_callbacks=events)
        self.timer_ = self.create_timer(1.0 / rate_hz, self.timer_callback)
        self.get_logger().info(
            f'Publicando en /qos_chatter con {describe(qos)} a {rate_hz:.1f} Hz '
            f'(relleno: {len(self.padding_)} bytes)')

    def timer_callback(self) -> None:
        """Publica el siguiente mensaje numerado."""
        self.seq_ += 1
        msg = String()
        msg.data = f'{self.seq_}:{self.padding_}'
        self.publisher_.publish(msg)
        # Un log por mensaje inundaría la terminal a 1000 Hz: resumimos cada 2 s.
        self.get_logger().info(
            f'Mensajes publicados: {self.seq_}', throttle_duration_sec=2.0)

    def on_incompatible_qos(self, info: QoSOfferedIncompatibleQoSInfo) -> None:
        """Se llama cuando un suscriptor pide un QoS que no ofrecemos."""
        policy = qos_policy_name_from_kind(info.last_policy_kind)
        self.get_logger().warning(
            f'QoS incompatible con un suscriptor: política {policy} '
            f'(total: {info.total_count})')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = QosTalker()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
