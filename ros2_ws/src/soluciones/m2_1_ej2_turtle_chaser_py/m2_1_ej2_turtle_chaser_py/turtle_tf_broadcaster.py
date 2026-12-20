"""
Difunde la pose de una tortuga de turtlesim como TF (solución 2.1, ejercicio 2).

Qué hace
--------
Crea el nodo ``turtle_tf_broadcaster``. Se suscribe a ``/<turtlename>/pose``
(``turtlesim_msgs/msg/Pose``) y, por cada pose recibida, publica en /tf la
transformación ``world -> <turtlename>``. Se lanza una instancia por tortuga,
cada una con su parámetro ``turtlename`` y un nombre de nodo distinto.

Parámetros
----------
- ``turtlename`` (string, turtle1): tortuga cuya pose se difunde.

Conceptos de ROS 2 que demuestra
--------------------------------
- Convertir datos de un sensor/simulador (una pose 2D) en una TF dinámica.
- Usar el stamp del instante actual para una TF que llega por topic.

Cómo ejecutarlo
---------------
    ros2 launch m2_1_ej2_turtle_chaser_py turtle_chase.launch.py

Documentación oficial
---------------------
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Broadcaster-Py.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import math

from geometry_msgs.msg import TransformStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from tf2_ros import TransformBroadcaster
from turtlesim_msgs.msg import Pose


class TurtleTfBroadcaster(Node):
    """Publica world -> <turtlename> a partir de la pose de turtlesim."""

    def __init__(self) -> None:
        super().__init__('turtle_tf_broadcaster')
        self.turtlename_: str = self.declare_parameter('turtlename', 'turtle1').value
        self.broadcaster_ = TransformBroadcaster(self)
        # Nombre relativo construido con la tortuga: /turtle1/pose, /turtle2/pose...
        self.subscription_ = self.create_subscription(
            Pose, f'/{self.turtlename_}/pose', self.pose_callback, 10)
        self.get_logger().info(f'Difundiendo world -> {self.turtlename_}')

    def pose_callback(self, msg: Pose) -> None:
        """Convierte la pose 2D de turtlesim en una TF world -> tortuga."""
        t = TransformStamped()
        t.header.stamp = self.get_clock().now().to_msg()
        t.header.frame_id = 'world'
        t.child_frame_id = self.turtlename_
        t.transform.translation.x = float(msg.x)
        t.transform.translation.y = float(msg.y)
        # Giro solo en Z (el mundo de turtlesim es plano).
        t.transform.rotation.z = math.sin(msg.theta / 2.0)
        t.transform.rotation.w = math.cos(msg.theta / 2.0)
        self.broadcaster_.sendTransform(t)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada declarado en setup.py."""
    try:
        with rclpy.init(args=args):
            node = TurtleTfBroadcaster()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
