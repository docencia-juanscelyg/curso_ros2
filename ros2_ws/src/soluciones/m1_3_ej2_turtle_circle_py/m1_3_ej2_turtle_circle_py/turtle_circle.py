"""
Tortuga que dibuja un círculo (solución del ejercicio 2 del módulo 1.3, Python).

Qué hace
--------
Publica ``geometry_msgs/msg/Twist`` en ``/turtle1/cmd_vel`` a 10 Hz con una
velocidad lineal y una angular constantes: la tortuga de turtlesim recorre un
círculo de radio v / w = 2.0 / 1.0 = 2 unidades.

Conceptos de ROS 2 que demuestra
--------------------------------
- Publicar en un topic que consume otro nodo (``turtlesim_node``).
- Mensaje estándar ``Twist`` (velocidad lineal + angular).
- Por qué hay que publicar periódicamente un comando de velocidad.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m1_3_ej2_turtle_circle_py
    source install/setup.bash
    ros2 run turtlesim turtlesim_node          # en otra terminal
    ros2 run m1_3_ej2_turtle_circle_py turtle_circle

Documentación oficial
---------------------
- Topics con turtlesim:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/Understanding-ROS2-Topics/Understanding-ROS2-Topics.html
"""  # noqa: E501

from geometry_msgs.msg import Twist
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

LINEAR_SPEED = 2.0    # [unidades/s] hacia delante (eje x del robot)
ANGULAR_SPEED = 1.0   # [rad/s] giro alrededor del eje z (positivo = izquierda)


class TurtleCircle(Node):
    """Publica una velocidad constante para que la tortuga gire en círculo."""

    def __init__(self) -> None:
        super().__init__('turtle_circle')
        # turtlesim_node se suscribe a /turtle1/cmd_vel con tipo Twist.
        # ERROR TÍPICO: publicar en /cmd_vel (sin /turtle1): la tortuga no se
        # mueve porque nadie escucha ese topic. Compruébalo con
        # `ros2 topic info /turtle1/cmd_vel`.
        self.publisher_ = self.create_publisher(Twist, '/turtle1/cmd_vel', 10)
        # Publicamos de forma periódica porque turtlesim (como muchos
        # controladores de robots reales) aplica cada comando solo durante un
        # tiempo breve (1 s en turtlesim): si dejamos de publicar, se detiene.
        # Es una medida de seguridad habitual.
        self.timer_ = self.create_timer(0.1, self.timer_callback)
        self.get_logger().info(
            f'Publicando en /turtle1/cmd_vel: v={LINEAR_SPEED} m/s, w={ANGULAR_SPEED} rad/s '
            f'(radio {LINEAR_SPEED / ANGULAR_SPEED:.1f})')

    def timer_callback(self) -> None:
        """Publica el mismo comando de velocidad cada 100 ms."""
        msg = Twist()
        # Twist tiene dos Vector3: linear (x, y, z) y angular (x, y, z).
        # Un robot diferencial como la tortuga solo usa linear.x y angular.z.
        msg.linear.x = LINEAR_SPEED
        msg.angular.z = ANGULAR_SPEED
        self.publisher_.publish(msg)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = TurtleCircle()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
