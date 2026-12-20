"""
Procesador de imágenes (módulo 2.7, Python).

Qué hace
    Se suscribe a image_raw, calcula el brillo medio de cada imagen y la
    latencia desde el sello de la cámara. Cada 30 imágenes escribe la latencia
    media y máxima y la dirección del objeto recibido: en Python SIEMPRE es
    distinta de la que publicó la cámara, porque el mensaje se deserializa en
    un objeto nuevo.

Conceptos de ROS 2 que demuestra
    - Suscripción a imágenes y medida de latencia con header.stamp.
    - Nodo reutilizable en un proceso compartido (sin init ni spin propios).

Cómo compilarlo y ejecutarlo
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m2_7_components_py
    source install/setup.bash
    ros2 run m2_7_components_py image_processor

Documentación oficial
    https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Composition.html
"""

import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import Image

REPORT_EVERY = 30


class ImageProcessor(Node):
    """Mide brillo medio y latencia de las imágenes recibidas."""

    def __init__(self) -> None:
        super().__init__('image_processor')
        self.count_ = 0
        self.latency_sum_ms_ = 0.0
        self.latency_max_ms_ = 0.0
        self.subscription_ = self.create_subscription(Image, 'image_raw', self.on_image, 5)
        self.get_logger().info(
            f'image_processor escuchando {self.subscription_.topic_name} '
            '(intra-proceso: no disponible en rclpy)')

    def on_image(self, msg: Image) -> None:
        """Procesa una imagen."""
        # La latencia se calcula lo primero, antes de procesar la imagen.
        now = self.get_clock().now()
        latency_ms = (now - Time.from_msg(msg.header.stamp)).nanoseconds / 1e6

        # np.frombuffer no copia: ve los bytes del array del mensaje como uint8.
        brightness = float(np.frombuffer(msg.data, dtype=np.uint8).mean()) if msg.data else 0.0

        self.count_ += 1
        self.latency_sum_ms_ += latency_ms
        self.latency_max_ms_ = max(self.latency_max_ms_, latency_ms)
        if self.count_ % REPORT_EVERY == 0:
            self.get_logger().info(
                f'Imagen #{self.count_} en {hex(id(msg))} | brillo {brightness:.1f} | '
                f'latencia media {self.latency_sum_ms_ / REPORT_EVERY:.3f} ms, '
                f'máx {self.latency_max_ms_:.3f} ms')
            self.latency_sum_ms_ = 0.0
            self.latency_max_ms_ = 0.0


def main(args: list[str] | None = None) -> None:
    """Ejecuta el procesador en su propio proceso."""
    try:
        with rclpy.init(args=args):
            node = ImageProcessor()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
