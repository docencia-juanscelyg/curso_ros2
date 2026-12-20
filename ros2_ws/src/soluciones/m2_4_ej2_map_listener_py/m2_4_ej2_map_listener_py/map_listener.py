"""
Suscriptor tardío al mapa con durabilidad configurable (ejercicio 2 del módulo 2.4, Python).

Qué hace
--------
Se suscribe a ``/map`` (``nav_msgs/msg/OccupancyGrid``) con la durabilidad que
indique el parámetro ``durability`` (``transient_local`` o ``volatile``). Si el
mapa llega, resume su contenido; si pasados ``timeout_s`` segundos no ha
llegado nada, avisa. Sirve para comprobar que un suscriptor que llega tarde solo
recibe el mapa ya publicado si pide ``TRANSIENT_LOCAL``.

Conceptos de ROS 2 que demuestra
--------------------------------
- Durabilidad ``TRANSIENT_LOCAL`` frente a ``VOLATILE`` en el lado del suscriptor.
- Timer de un solo disparo (se cancela a sí mismo).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m2_4_ej2_map_listener_py
    source install/setup.bash
    ros2 run m2_4_qos_py map_publisher                       # terminal 1
    ros2 run m2_4_ej2_map_listener_py map_listener           # terminal 2, después
    ros2 run m2_4_ej2_map_listener_py map_listener --ros-args -p durability:=volatile

Documentación oficial
---------------------
- Calidad de servicio:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html
"""  # noqa: E501

from nav_msgs.msg import OccupancyGrid
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy

DURABILITY = {
    'transient_local': DurabilityPolicy.TRANSIENT_LOCAL,
    'volatile': DurabilityPolicy.VOLATILE,
}


class MapListener(Node):
    """Recibe (o no) el mapa según la durabilidad pedida."""

    def __init__(self) -> None:
        super().__init__('map_listener')
        self.declare_parameter('durability', 'transient_local')
        self.declare_parameter('timeout_s', 3.0)
        durability: str = self.get_parameter('durability').value
        timeout_s: float = self.get_parameter('timeout_s').value
        if durability not in DURABILITY:
            raise ValueError(f'durability={durability!r} no es válido; usa {list(DURABILITY)}')
        self.received_ = False

        # Mismo perfil que el publicador salvo la durabilidad, que es lo que
        # queremos comparar. RELIABLE + depth 1: solo interesa el último mapa.
        qos = QoSProfile(
            depth=1, reliability=ReliabilityPolicy.RELIABLE,
            durability=DURABILITY[durability])
        self.subscription_ = self.create_subscription(
            OccupancyGrid, '/map', self.map_callback, qos)
        # Timer de un solo disparo: rclpy no tiene "one-shot", así que el
        # callback lo cancela la primera vez que se ejecuta.
        self.timeout_timer_ = self.create_timer(timeout_s, self.on_timeout)
        self.timeout_s_ = timeout_s
        self.get_logger().info(
            f'Esperando /map con durabilidad {DURABILITY[durability].name}')

    def map_callback(self, msg: OccupancyGrid) -> None:
        """Resume el mapa recibido."""
        self.received_ = True
        occupied = sum(1 for cell in msg.data if cell == 100)
        self.get_logger().info(
            f'Mapa recibido: {msg.info.width}x{msg.info.height} celdas de '
            f'{msg.info.resolution:.2f} m, {occupied} ocupadas '
            f"(frame '{msg.header.frame_id}')")

    def on_timeout(self) -> None:
        """Avisa si el mapa no ha llegado a tiempo."""
        self.timeout_timer_.cancel()
        if not self.received_:
            # ERROR TÍPICO: pensar que el publicador no funciona. Con VOLATILE,
            # solo llegan los mensajes publicados DESPUÉS de suscribirse; el mapa
            # se publicó antes, una sola vez.
            self.get_logger().warning(
                f'Sin mapa tras {self.timeout_s_:.1f} s: ¿llegaste tarde con VOLATILE?')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = MapListener()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
