"""
Deambulador reactivo: avanza y gira hacia el lado más despejado (reto del módulo 2.3, Python).

Qué hace
--------
Lee ``/scan`` y publica órdenes en ``/cmd_vel_in`` a 10 Hz con una máquina de dos
estados:

- ``FORWARD``: avanza a ``cruise_speed`` mientras el sector frontal esté libre.
- ``TURN``: si hay un obstáculo a menos de ``clear_distance``, gira en el sitio
  hacia el lado (izquierda o derecha) con más espacio, hasta que el frente quede
  libre con un margen (histéresis del 30 %).

Sus órdenes pasan por ``safety_stop`` (módulo 2.3), que actúa como segunda capa:
si el deambulador se equivoca, el filtro sigue impidiendo el choque frontal.

Conceptos de ROS 2 que demuestra
--------------------------------
- Control reactivo con un timer que publica a frecuencia fija.
- Separar «decidir» (este nodo) de «proteger» (safety_stop) en nodos distintos.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-up-to m2_3_ej4_wanderer_py
    source install/setup.bash
    ros2 launch m2_3_ej4_wanderer_py wander.launch.py

Documentación oficial
---------------------
- Escribir un publicador y un suscriptor en Python:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html
"""  # noqa: E501

import math

from geometry_msgs.msg import TwistStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan


def sector_min(msg: LaserScan, a_from: float, a_to: float) -> float:
    """Distancia mínima válida entre los ángulos a_from y a_to [rad]."""
    best = math.inf
    for i, r in enumerate(msg.ranges):
        angle = math.atan2(
            math.sin(msg.angle_min + i * msg.angle_increment),
            math.cos(msg.angle_min + i * msg.angle_increment))
        if a_from <= angle <= a_to and math.isfinite(r) \
                and msg.range_min <= r <= msg.range_max:
            best = min(best, r)
    return best


class Wanderer(Node):
    """Nodo que explora el mundo evitando obstáculos."""

    def __init__(self) -> None:
        super().__init__('wanderer')
        self.declare_parameter('cruise_speed', 0.3)
        self.declare_parameter('turn_speed', 0.8)
        self.declare_parameter('clear_distance', 0.9)
        self.declare_parameter('sector_half_angle', 0.5)
        self.cruise_: float = self.get_parameter('cruise_speed').value
        self.turn_: float = self.get_parameter('turn_speed').value
        self.clear_: float = self.get_parameter('clear_distance').value
        self.half_: float = self.get_parameter('sector_half_angle').value

        self.state_ = 'FORWARD'
        self.turn_sign_ = 1.0
        self.scan_: LaserScan | None = None

        self.scan_sub_ = self.create_subscription(
            LaserScan, '/scan', self.scan_callback, qos_profile_sensor_data)
        # Publicamos en /cmd_vel_in, NO en /cmd_vel: así pasamos por safety_stop.
        # ERROR TÍPICO: publicar directamente en /cmd_vel y saltarse el filtro.
        self.cmd_pub_ = self.create_publisher(TwistStamped, '/cmd_vel_in', 10)
        # Publicar a frecuencia fija (y no solo al cambiar de estado) hace que el
        # robot se pare si este nodo muere: el último comando no se queda «pegado»
        # en quien lo reciba más tarde, y los filtros reciben órdenes frescas.
        self.timer_ = self.create_timer(0.1, self.control_step)
        self.get_logger().info(
            f'wanderer listo: avanzo a {self.cruise_:.2f} m/s y giro si hay algo '
            f'a menos de {self.clear_:.2f} m')

    def scan_callback(self, msg: LaserScan) -> None:
        """Guarda el último scan; la decisión se toma en el timer."""
        self.scan_ = msg

    def control_step(self) -> None:
        """Un paso de la máquina de estados (10 Hz)."""
        cmd = TwistStamped()
        cmd.header.stamp = self.get_clock().now().to_msg()
        if self.scan_ is not None:
            front = sector_min(self.scan_, -self.half_, self.half_)
            if self.state_ == 'FORWARD' and front < self.clear_:
                left = sector_min(self.scan_, self.half_, math.pi / 2)
                right = sector_min(self.scan_, -math.pi / 2, -self.half_)
                self.turn_sign_ = 1.0 if left >= right else -1.0
                self.state_ = 'TURN'
                side = 'izquierda' if self.turn_sign_ > 0 else 'derecha'
                self.get_logger().info(f'Obstáculo a {front:.2f} m: giro a la {side}')
            elif self.state_ == 'TURN' and front > 1.3 * self.clear_:
                # Histéresis: volvemos a avanzar con un margen del 30 %; sin él,
                # el robot oscilaría entre girar y avanzar junto al umbral.
                self.state_ = 'FORWARD'
                self.get_logger().info(f'Camino libre ({front:.2f} m): avanzo')
            if self.state_ == 'FORWARD':
                cmd.twist.linear.x = self.cruise_
            else:
                cmd.twist.angular.z = self.turn_sign_ * self.turn_
        self.cmd_pub_.publish(cmd)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = Wanderer()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
