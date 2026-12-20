"""
Devuelve cada ping recibido y mide la latencia de ida (módulo 3.10, Python).

Qué hace
--------
Se suscribe a ``/ping`` y republica el MISMO mensaje en ``/pong``, sin
modificarlo, para que ``latency_ping`` calcule el tiempo de ida y vuelta.
Además mide la latencia de ida (ahora - ``header.stamp``) y escribe un resumen
cada ``report_period`` s.

La latencia de ida solo tiene sentido si los dos nodos comparten reloj: en la
misma máquina, sí. Entre dos ordenadores habría que sincronizarlos (PTP, NTP)
y, aun así, el error del reloj puede ser mayor que la propia latencia; por eso
el RTT, que se mide con un solo reloj, es la referencia.

Conceptos de ROS 2 que demuestra
--------------------------------
- Eco: suscriptor y publicador en el mismo callback, sin trabajo extra.
- Mismo QoS en los dos extremos (parámetros ``reliability`` y ``depth``).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_10_performance_py
    source install/setup.bash
    ros2 run m3_10_performance_py latency_pong

Documentación oficial
---------------------
- Calidad de servicio:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html
"""  # noqa: E501

from m3_10_performance_py.latency_stats import format_summary, qos_from_parameters, summarize
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import Image


class LatencyPong(Node):
    """Eco de /ping en /pong."""

    def __init__(self) -> None:
        super().__init__('latency_pong')
        self.declare_parameter('report_period', 2.0)
        qos = qos_from_parameters(self)
        self.window_ms_: list[float] = []
        self.publisher_ = self.create_publisher(Image, '/pong', qos)
        self.subscription_ = self.create_subscription(Image, '/ping', self.on_ping, qos)
        self.report_timer_ = self.create_timer(
            self.get_parameter('report_period').value, self.report)
        self.get_logger().info(
            f"Pong listo: /ping -> /pong, QoS {self.get_parameter('reliability').value} "
            f'depth={qos.depth}')

    def on_ping(self, msg: Image) -> None:
        """Republica el mensaje tal cual y anota la latencia de ida."""
        # Primero el eco y luego las cuentas: así el cálculo no suma tiempo al RTT.
        self.publisher_.publish(msg)
        one_way_ms = (self.get_clock().now().nanoseconds
                      - Time.from_msg(msg.header.stamp).nanoseconds) / 1e6
        self.window_ms_.append(one_way_ms)

    def report(self) -> None:
        """Resumen de la latencia de ida desde el último informe."""
        if self.window_ms_:
            self.get_logger().info(f'Ida {format_summary(summarize(self.window_ms_))}')
            self.window_ms_ = []


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = LatencyPong()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
