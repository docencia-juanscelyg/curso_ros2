"""
Suscriptor con QoS configurable que cuenta los mensajes perdidos (módulo 2.4, Python).

Qué hace
--------
Se suscribe a ``/qos_chatter`` (``std_msgs/msg/String`` numerados por
``qos_talker``) con el QoS indicado por parámetros. Cada 2 s escribe cuántos
mensajes ha recibido y cuántos se han perdido (huecos en la numeración).
``process_ms`` simula un procesado lento en el callback, para ver qué hace la
cola cuando el suscriptor no da abasto.

Conceptos de ROS 2 que demuestra
--------------------------------
- Compatibilidad de QoS entre publicador y suscriptor.
- Eventos de QoS del suscriptor (``SubscriptionEventCallbacks``): QoS
  incompatible y mensajes perdidos (``message_lost``).
- Profundidad de la cola (``depth``) frente a ``keep_all``.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m2_4_qos_py
    source install/setup.bash
    ros2 run m2_4_qos_py qos_talker                  # terminal 1
    ros2 run m2_4_qos_py qos_listener                # terminal 2

Documentación oficial
---------------------
- Calidad de servicio:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html
"""  # noqa: E501

import time

from m2_4_qos_py.qos_utils import describe, qos_from_parameters
import rclpy
from rclpy.event_handler import (
    QoSMessageLostInfo, QoSRequestedIncompatibleQoSInfo, SubscriptionEventCallbacks)
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_policy_name_from_kind
from std_msgs.msg import String


class QosListener(Node):
    """Recibe mensajes numerados y cuenta los que faltan."""

    def __init__(self) -> None:
        super().__init__('qos_listener')
        qos = qos_from_parameters(self)
        self.declare_parameter('process_ms', 0.0)
        self.process_s_: float = self.get_parameter('process_ms').value / 1000.0

        self.received_ = 0
        self.lost_ = 0
        self.last_seq_ = 0

        # incompatible_qos: alguien publica en el topic con un QoS que no
        # satisface lo que pedimos. message_lost: el middleware descartó muestras
        # antes de entregarlas (no todos los RMW lo implementan).
        events = SubscriptionEventCallbacks(
            incompatible_qos=self.on_incompatible_qos,
            message_lost=self.on_message_lost)
        self.subscription_ = self.create_subscription(
            String, '/qos_chatter', self.chatter_callback, qos, event_callbacks=events)
        self.report_timer_ = self.create_timer(2.0, self.report)
        self.get_logger().info(
            f'Escuchando /qos_chatter con {describe(qos)} '
            f'(procesado simulado: {self.process_s_ * 1000:.0f} ms)')

    def chatter_callback(self, msg: String) -> None:
        """Cuenta el mensaje y detecta huecos en la numeración."""
        seq = int(msg.data.split(':', 1)[0])
        if self.last_seq_ and seq > self.last_seq_ + 1:
            self.lost_ += seq - self.last_seq_ - 1
        self.last_seq_ = seq
        self.received_ += 1
        if self.process_s_ > 0.0:
            # ERROR TÍPICO: hacer trabajo lento dentro del callback. Mientras
            # dura, la cola se llena y, con KEEP_LAST, se descartan los mensajes
            # más antiguos (aunque la fiabilidad sea RELIABLE).
            time.sleep(self.process_s_)

    def report(self) -> None:
        """Resumen periódico."""
        self.get_logger().info(
            f'Recibidos {self.received_}, perdidos {self.lost_} '
            f'(último: {self.last_seq_})')

    def on_incompatible_qos(self, info: QoSRequestedIncompatibleQoSInfo) -> None:
        """Se llama cuando un publicador ofrece un QoS que no nos sirve."""
        policy = qos_policy_name_from_kind(info.last_policy_kind)
        self.get_logger().warning(
            f'QoS incompatible con un publicador: política {policy} '
            f'(total: {info.total_count})')

    def on_message_lost(self, info: QoSMessageLostInfo) -> None:
        """El middleware informa de muestras perdidas."""
        # El evento llega muchas veces seguidas: mostramos el total acumulado,
        # como mucho una vez cada 2 s.
        self.get_logger().warning(
            f'El middleware informa de mensajes perdidos (total: {info.total_count})',
            throttle_duration_sec=2.0)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = QosListener()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
