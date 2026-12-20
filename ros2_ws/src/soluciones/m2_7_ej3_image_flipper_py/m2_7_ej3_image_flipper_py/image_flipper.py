"""
Nodo que voltea imágenes verticalmente (solución 2.7, ejercicio 3, Python).

Qué hace
    Se suscribe a image_raw, voltea la imagen (la fila de arriba pasa abajo)
    y la publica en image_flipped conservando el sello de tiempo, para que el
    procesador mida la latencia de toda la cadena.

Conceptos de ROS 2 que demuestra
    - Una etapa intermedia de un pipeline de imágenes.
    - Diferencia con C++: en rclpy no hay intra-proceso; el mensaje que llega
      ya es una copia y el que se publica se vuelve a serializar. Por eso aquí
      se crea un mensaje nuevo en lugar de modificar el recibido.

Cómo compilarlo y ejecutarlo
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-up-to m2_7_ej3_image_flipper_py
    source install/setup.bash
    ros2 run m2_7_ej3_image_flipper_py image_flipper   (o flip_pipeline)

Documentación oficial
    https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Composition.html
"""

import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Image

REPORT_EVERY = 30


def flip_vertical(data: bytes, height: int, step: int) -> bytes:
    """Devuelve los bytes de la imagen con las filas en orden inverso."""
    # ERROR TÍPICO: no comprobar el tamaño; reshape fallaría con un mensaje
    # mal formado y el callback lanzaría una excepción en cada imagen.
    if len(data) < height * step:
        return bytes(data)
    rows = np.frombuffer(data, dtype=np.uint8, count=height * step).reshape(height, step)
    # rows[::-1] es una vista (no copia); tobytes() hace la única copia.
    return rows[::-1].tobytes()


class ImageFlipper(Node):
    """Voltea las imágenes de image_raw y las publica en image_flipped."""

    def __init__(self) -> None:
        super().__init__('image_flipper')
        self.count_ = 0
        self.publisher_ = self.create_publisher(Image, 'image_flipped', 5)
        self.subscription_ = self.create_subscription(Image, 'image_raw', self.on_image, 5)
        self.get_logger().info(
            f'image_flipper: {self.subscription_.topic_name} -> {self.publisher_.topic_name}')

    def on_image(self, msg: Image) -> None:
        """Voltea una imagen y la reenvía."""
        out = Image()
        out.header = msg.header            # mismo sello: latencia de toda la cadena
        out.height, out.width = msg.height, msg.width
        out.encoding, out.is_bigendian, out.step = msg.encoding, msg.is_bigendian, msg.step
        out.data = flip_vertical(msg.data, msg.height, msg.step)
        self.count_ += 1
        if self.count_ % REPORT_EVERY == 0:
            self.get_logger().info(
                f'Imagen #{self.count_} volteada: entra en {hex(id(msg))}, sale en {hex(id(out))}')
        self.publisher_.publish(out)


def main(args: list[str] | None = None) -> None:
    """Ejecuta el volteador en su propio proceso."""
    try:
        with rclpy.init(args=args):
            node = ImageFlipper()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
