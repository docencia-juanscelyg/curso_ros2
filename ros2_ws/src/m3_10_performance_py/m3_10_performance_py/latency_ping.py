"""
Mide la latencia de ida y vuelta (RTT) de un topic con un eco (módulo 3.10, Python).

Qué hace
--------
Publica en ``/ping`` mensajes ``sensor_msgs/msg/Image`` con una carga útil de
``payload_bytes`` a ``rate_hz``. Cada mensaje lleva en ``header.stamp`` la hora
de envío y en ``header.frame_id`` su número de secuencia. ``latency_pong`` los
devuelve por ``/pong`` y este nodo calcula el RTT = ahora - stamp.

Descarta las ``warmup`` primeras muestras (el descubrimiento DDS y la primera
reserva de memoria las inflan), recoge ``samples`` muestras, escribe cada
``report_period`` s un resumen (media, p50, p95, p99 y máximo) y, al terminar,
el resultado final y las muestras perdidas. Si ``csv_path`` no está vacío,
guarda todas las muestras en un CSV para analizarlas después.

Por qué ``Image``: queremos medir el coste de mover datos reales (una cámara
publica imágenes de cientos de KB). Con un ``String`` de pocos bytes solo
mediríamos la sobrecarga fija.

Conceptos de ROS 2 que demuestra
--------------------------------
- Medida de latencia extremo a extremo con marcas de tiempo en la cabecera.
- Efecto del QoS (fiabilidad, profundidad) y del tamaño del mensaje.
- Terminar un nodo de forma limpia con un ``Future`` y
  ``rclpy.spin_until_future_complete``.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_10_performance_py
    source install/setup.bash
    ros2 run m3_10_performance_py latency_pong                         # terminal 1
    ros2 run m3_10_performance_py latency_ping --ros-args -p samples:=500  # terminal 2
    # o las dos cosas a la vez:
    ros2 launch m3_10_performance_py latency.launch.py payload_bytes:=1048576

Documentación oficial
---------------------
- Escribir un publicador y un suscriptor en Python:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html
- Calidad de servicio:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html
"""  # noqa: E501

import csv

from m3_10_performance_py.latency_stats import format_summary, qos_from_parameters, summarize
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.task import Future
from rclpy.time import Time
from rclpy.timer import Timer
from sensor_msgs.msg import Image


class LatencyPing(Node):
    """Envía pings numerados y mide el tiempo hasta que vuelve su eco."""

    def __init__(self) -> None:
        super().__init__('latency_ping')
        # --- Parámetros: todo el experimento se describe con ellos, así se
        # puede repetir exactamente (y guardar en un YAML junto a los datos).
        self.declare_parameter('rate_hz', 100.0)
        self.declare_parameter('payload_bytes', 1024)
        self.declare_parameter('samples', 1000)
        self.declare_parameter('warmup', 50)
        self.declare_parameter('report_period', 2.0)
        self.declare_parameter('csv_path', '')
        rate_hz: float = self.get_parameter('rate_hz').value
        payload: int = self.get_parameter('payload_bytes').value
        self.samples_: int = self.get_parameter('samples').value
        self.warmup_: int = self.get_parameter('warmup').value
        self.csv_path_: str = self.get_parameter('csv_path').value
        qos = qos_from_parameters(self)

        # Mensaje preparado UNA vez: en cada envío solo cambian stamp y
        # frame_id. ERROR TÍPICO: construir la carga útil (p. ej. 1 MB) dentro
        # del timer; entonces medimos lo que tarda Python en crear bytes, no
        # lo que tarda ROS 2 en moverlos.
        self.msg_ = Image()
        self.msg_.height = 1
        self.msg_.width = payload
        self.msg_.encoding = 'mono8'
        self.msg_.step = payload
        self.msg_.data = bytes(payload)

        self.sent_ = 0
        self.rtts_ms_: list[tuple[int, float]] = []   # (seq, rtt) tras el warmup
        self.window_ms_: list[float] = []              # muestras desde el último informe
        self.done: Future = Future()

        self.publisher_ = self.create_publisher(Image, '/ping', qos)
        self.subscription_ = self.create_subscription(Image, '/pong', self.on_pong, qos)
        self.timer_ = self.create_timer(1.0 / rate_hz, self.send_ping)
        self.report_timer_ = self.create_timer(
            self.get_parameter('report_period').value, self.report)
        self.finish_timer_: Timer | None = None
        self.get_logger().info(
            f'Ping a {rate_hz:.0f} Hz, carga {payload} B, '
            f'{self.samples_} muestras (+{self.warmup_} de calentamiento), '
            f"QoS {self.get_parameter('reliability').value} depth={qos.depth}")

    def send_ping(self) -> None:
        """Publica el siguiente ping con la hora actual."""
        if self.samples_ > 0 and self.sent_ >= self.warmup_ + self.samples_:
            # Ya está todo enviado: dejamos 1 s para que lleguen los últimos
            # ecos y terminamos. Un timer de un solo uso (se cancela al saltar).
            self.timer_.cancel()
            self.finish_timer_ = self.create_timer(1.0, self.finish)
            return
        self.sent_ += 1
        self.msg_.header.frame_id = str(self.sent_)
        # Marcamos la hora JUSTO antes de publicar: todo lo que pase a partir
        # de aquí (serialización, DDS, el eco, la vuelta) entra en el RTT.
        self.msg_.header.stamp = self.get_clock().now().to_msg()
        self.publisher_.publish(self.msg_)

    def on_pong(self, msg: Image) -> None:
        """Calcula el RTT del eco recibido."""
        now_ns = self.get_clock().now().nanoseconds
        rtt_ms = (now_ns - Time.from_msg(msg.header.stamp).nanoseconds) / 1e6
        seq = int(msg.header.frame_id)
        if seq <= self.warmup_:
            return
        self.rtts_ms_.append((seq, rtt_ms))
        self.window_ms_.append(rtt_ms)

    def report(self) -> None:
        """Resumen de las muestras recibidas desde el último informe."""
        if self.window_ms_:
            self.get_logger().info(f'RTT {format_summary(summarize(self.window_ms_))}')
            self.window_ms_ = []

    def finish(self) -> None:
        """Resultado final, CSV opcional y fin del nodo."""
        if self.finish_timer_ is not None:
            self.finish_timer_.cancel()
        total = summarize([rtt for _, rtt in self.rtts_ms_])
        lost = self.samples_ - total.n
        self.get_logger().info(f'RESULTADO RTT {format_summary(total)} perdidos={lost}')
        if self.csv_path_:
            with open(self.csv_path_, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['seq', 'rtt_ms'])
                writer.writerows((seq, f'{rtt:.6f}') for seq, rtt in self.rtts_ms_)
            self.get_logger().info(f'Muestras guardadas en {self.csv_path_}')
        # Completar el Future hace que spin_until_future_complete vuelva en main().
        self.done.set_result(True)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: hace spin hasta que el experimento termina."""
    try:
        with rclpy.init(args=args):
            node = LatencyPing()
            try:
                # spin_until_future_complete en vez de spin: el nodo termina
                # solo cuando ha recogido todas las muestras.
                rclpy.spin_until_future_complete(node, node.done)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
