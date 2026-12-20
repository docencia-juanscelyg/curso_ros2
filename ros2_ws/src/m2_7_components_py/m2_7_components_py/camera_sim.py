"""
Cámara simulada (módulo 2.7, Python).

Qué hace
    Publica imágenes sensor_msgs/msg/Image de 640x480 (rgb8) a 30 Hz en el
    topic relativo image_raw. Cada imagen es de un gris uniforme que cambia con
    el número de imagen. Cada 30 imágenes escribe la dirección del objeto
    mensaje publicado (id() en CPython).

Conceptos de ROS 2 que demuestra
    - Un nodo pensado para poder compartir proceso con otros: la clase no
      llama a rclpy.init() ni a spin(); eso lo hace quien la usa (main() de
      este archivo o camera_pipeline.py).
    - Sello de tiempo en el header para medir la latencia.
    - Limitación de rclpy: no hay comunicación intra-proceso; el mensaje se
      serializa aunque el suscriptor esté en el mismo proceso.

Cómo compilarlo y ejecutarlo
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m2_7_components_py
    source install/setup.bash
    ros2 run m2_7_components_py camera_sim

Documentación oficial
    https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Composition.html
"""

import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Image

REPORT_EVERY = 30


class CameraSim(Node):
    """Publica imágenes grises de tamaño configurable."""

    def __init__(self) -> None:
        super().__init__('camera_sim')
        self.width_: int = self.declare_parameter('width', 640).value
        self.height_: int = self.declare_parameter('height', 480).value
        rate_hz: float = self.declare_parameter('rate_hz', 30.0).value
        self.count_ = 0
        # Guardamos la última imagen publicada solo para que su dirección de
        # memoria no se libere y se reutilice (ver publish_frame).
        self.last_msg_: Image | None = None

        # Profundidad 5: con imágenes de ~0,9 MB es mejor descartar las viejas
        # que acumularlas si el procesador se retrasa.
        self.publisher_ = self.create_publisher(Image, 'image_raw', 5)
        self.timer_ = self.create_timer(1.0 / rate_hz, self.publish_frame)
        self.get_logger().info(
            f'camera_sim: {self.width_}x{self.height_} a {rate_hz:.1f} Hz en '
            f'{self.publisher_.topic_name} (intra-proceso: no disponible en rclpy)')

    def publish_frame(self) -> None:
        """Construye una imagen y la publica."""
        msg = Image()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'camera_link'
        msg.width = self.width_
        msg.height = self.height_
        msg.encoding = 'rgb8'
        msg.step = self.width_ * 3
        # numpy crea los 921 600 bytes en C; un bucle Python tardaría decenas
        # de milisegundos por imagen y no llegaríamos a 30 Hz.
        # ERROR TÍPICO: asignar una lista de Python ([gray] * n); funciona, pero
        # es muchísimo más lento que pasar bytes.
        gray = self.count_ % 256
        msg.data = np.full(msg.step * msg.height, gray, dtype=np.uint8).tobytes()

        self.count_ += 1
        if self.count_ % REPORT_EVERY == 0:
            self.get_logger().info(
                f'Imagen #{self.count_} publicada desde la dirección {hex(id(msg))}')
        self.publisher_.publish(msg)
        # ERROR TÍPICO (al comparar direcciones en Python): si nadie conserva
        # el mensaje publicado, CPython libera su memoria y puede reutilizarla
        # para el objeto que deserializa el suscriptor; las direcciones
        # "coinciden" sin que haya cero-copia. Conservar una referencia lo evita.
        self.last_msg_ = msg


def main(args: list[str] | None = None) -> None:
    """Ejecuta la cámara en su propio proceso."""
    try:
        with rclpy.init(args=args):
            node = CameraSim()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
