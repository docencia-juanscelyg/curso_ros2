"""
Suscriptor de un mensaje propio (módulo 1.4, Python).

Qué hace
--------
Se suscribe a ``/obstacles`` (``curso_interfaces/msg/Obstacle``) y escribe cada
obstáculo en el log con el nivel de severidad adecuado: DANGER como error,
WARNING como aviso e INFO como información.

Conceptos de ROS 2 que demuestra
--------------------------------
- Suscribirse a un mensaje propio y leer sus campos y constantes.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-up-to m1_4_interfaces_py m1_3_topics_py
    source install/setup.bash
    ros2 run m1_3_topics_py range_sensor            # terminal 1
    ros2 run m1_4_interfaces_py obstacle_detector   # terminal 2
    ros2 run m1_4_interfaces_py obstacle_logger     # terminal 3

Documentación oficial
---------------------
- Interfaces propias:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Custom-ROS2-Interfaces.html
"""  # noqa: E501

from curso_interfaces.msg import Obstacle
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

# Nombres legibles de las constantes de nivel.
LEVEL_NAMES = {
    Obstacle.LEVEL_INFO: 'INFO',
    Obstacle.LEVEL_WARNING: 'WARNING',
    Obstacle.LEVEL_DANGER: 'DANGER',
}


class ObstacleLogger(Node):
    """Escribe en el log los obstáculos recibidos."""

    def __init__(self) -> None:
        super().__init__('obstacle_logger')
        self.subscription_ = self.create_subscription(
            Obstacle, '/obstacles', self.obstacle_callback, 10)
        self.get_logger().info('Escuchando /obstacles')

    def obstacle_callback(self, msg: Obstacle) -> None:
        """Escribe el obstáculo con la severidad que corresponde a su nivel."""
        text = (f'[{LEVEL_NAMES.get(msg.level, "?")}] {msg.sensor_id}: '
                f'{msg.distance:.2f} m a {msg.angle:.2f} rad')
        if msg.level == Obstacle.LEVEL_DANGER:
            self.get_logger().error(text)
        elif msg.level == Obstacle.LEVEL_WARNING:
            self.get_logger().warning(text)
        else:
            self.get_logger().info(text)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = ObstacleLogger()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
