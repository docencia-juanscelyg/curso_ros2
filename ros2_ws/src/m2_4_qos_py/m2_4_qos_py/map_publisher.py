"""
Publica un mapa una sola vez con durabilidad TRANSIENT_LOCAL (módulo 2.4, Python).

Qué hace
--------
Construye un ``nav_msgs/msg/OccupancyGrid`` pequeño (20 x 20 celdas de 0.1 m,
paredes en el borde y un obstáculo en el centro), lo publica **una vez** en
``/map`` y se queda vivo. Como el publicador es ``TRANSIENT_LOCAL``, el
middleware guarda el último mensaje y se lo entrega a cualquier suscriptor que
llegue después, siempre que también pida ``TRANSIENT_LOCAL``.

Conceptos de ROS 2 que demuestra
--------------------------------
- Durabilidad ``TRANSIENT_LOCAL`` (mensajes "con memoria", como los antiguos
  topics *latched* de ROS 1).
- Mensajes de mapa ``OccupancyGrid``.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m2_4_qos_py
    source install/setup.bash
    ros2 run m2_4_qos_py map_publisher
    # Un rato después, en otra terminal:
    ros2 topic echo --once --qos-durability transient_local /map nav_msgs/msg/OccupancyGrid

Documentación oficial
---------------------
- Calidad de servicio:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html
"""  # noqa: E501

from nav_msgs.msg import OccupancyGrid
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy

FREE = 0
OCCUPIED = 100


def build_map(width: int, height: int) -> list[int]:
    """Devuelve las celdas (fila a fila) con paredes en el borde y un bloque central."""
    cells = []
    for row in range(height):
        for col in range(width):
            border = row in (0, height - 1) or col in (0, width - 1)
            center = abs(row - height // 2) <= 1 and abs(col - width // 2) <= 1
            cells.append(OCCUPIED if border or center else FREE)
    return cells


class MapPublisher(Node):
    """Publica el mapa una vez y lo deja "guardado" en el middleware."""

    def __init__(self) -> None:
        super().__init__('map_publisher')
        self.declare_parameter('width', 20)
        self.declare_parameter('height', 20)
        self.declare_parameter('resolution', 0.1)
        width: int = self.get_parameter('width').value
        height: int = self.get_parameter('height').value
        resolution: float = self.get_parameter('resolution').value

        # --- QoS del mapa ------------------------------------------------------
        # Es el perfil que usa map_server de Nav2: RELIABLE (el mapa no puede
        # llegar a medias), TRANSIENT_LOCAL (quien llegue tarde lo recibe igual)
        # y profundidad 1 (solo interesa el último mapa).
        qos = QoSProfile(
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=1)
        self.publisher_ = self.create_publisher(OccupancyGrid, '/map', qos)

        msg = OccupancyGrid()
        msg.header.frame_id = 'map'
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.info.resolution = resolution
        msg.info.width = width
        msg.info.height = height
        # El origen es la esquina inferior izquierda de la celda (0, 0).
        msg.info.origin.position.x = -width * resolution / 2.0
        msg.info.origin.position.y = -height * resolution / 2.0
        msg.info.origin.orientation.w = 1.0
        msg.data = build_map(width, height)

        # Publicamos una sola vez, en el constructor: no hace falta timer.
        self.publisher_.publish(msg)
        occupied = sum(1 for c in msg.data if c == OCCUPIED)
        self.get_logger().info(
            f'Mapa publicado una vez en /map: {width}x{height} celdas de '
            f'{resolution:.2f} m ({occupied} ocupadas), TRANSIENT_LOCAL')
        # ERROR TÍPICO: terminar el programa justo después de publicar. El
        # mensaje "guardado" vive en el publicador: si el nodo muere, los
        # suscriptores que lleguen después ya no recibirán nada. Por eso
        # seguimos haciendo spin.


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = MapPublisher()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
