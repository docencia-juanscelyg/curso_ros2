"""
Nodo filtro de seguridad (módulo 2.8, Python).

Qué hace
    Recibe órdenes de velocidad en cmd_vel_in (TwistStamped) y el lidar en
    scan, y publica en cmd_vel una versión segura: frena si hay un obstáculo
    delante. Si no llegan datos del lidar recientes, publica velocidad cero
    (parada de seguridad). La velocidad angular no se modifica, para que el
    robot pueda girar y alejarse del obstáculo.

Conceptos de ROS 2 que demuestra
    - Nodo fino que delega en una lógica pura (safety_filter.py) probada por
      separado.
    - QoS de sensores (qos_profile_sensor_data) para el lidar.
    - Comportamiento seguro por defecto ante la falta de datos.

Cómo compilarlo y ejecutarlo
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m2_8_testing_py
    source install/setup.bash
    ros2 run m2_8_testing_py safety_filter_node
    # Con el robot simulado del curso:
    ros2 launch m2_8_testing_py safety_sim.launch.py

Documentación oficial
    https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Testing.html
"""

import math

from geometry_msgs.msg import TwistStamped
from m2_8_testing_py.safety_filter import (
    min_range_in_sector, safe_linear_velocity, SafetyConfig)
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan


class SafetyFilterNode(Node):
    """Filtra cmd_vel_in con los datos del lidar y publica cmd_vel."""

    def __init__(self) -> None:
        super().__init__('safety_filter_node')
        self.config_ = SafetyConfig(
            stop_distance=self.declare_parameter('stop_distance', 0.4).value,
            slow_distance=self.declare_parameter('slow_distance', 1.0).value,
            sector_half_angle=math.radians(
                self.declare_parameter('sector_half_angle_deg', 30.0).value),
        )
        self.scan_timeout_: float = self.declare_parameter('scan_timeout', 0.5).value

        # Último dato del lidar: distancia mínima en el sector y cuándo llegó.
        self.obstacle_distance_ = math.inf
        self.last_scan_time_: Time | None = None

        # qos_profile_sensor_data = best effort + profundidad 5: para un sensor
        # interesa el dato más reciente, no reenviar los perdidos. Un
        # suscriptor best effort es compatible con publicadores reliable.
        self.scan_sub_ = self.create_subscription(
            LaserScan, 'scan', self.on_scan, qos_profile_sensor_data)
        self.cmd_sub_ = self.create_subscription(
            TwistStamped, 'cmd_vel_in', self.on_cmd, 10)
        self.cmd_pub_ = self.create_publisher(TwistStamped, 'cmd_vel', 10)
        self.get_logger().info(
            f'safety_filter_node: parada a {self.config_.stop_distance:.2f} m, '
            f'frenado desde {self.config_.slow_distance:.2f} m')

    def on_scan(self, msg: LaserScan) -> None:
        """Guarda la distancia mínima del sector frontal."""
        self.obstacle_distance_ = min_range_in_sector(
            msg.ranges, msg.angle_min, msg.angle_increment,
            msg.range_min, msg.range_max, self.config_.sector_half_angle)
        self.last_scan_time_ = self.get_clock().now()

    def on_cmd(self, msg: TwistStamped) -> None:
        """Publica la versión segura de la orden recibida."""
        out = TwistStamped()
        out.header = msg.header
        now = self.get_clock().now()
        # ERROR TÍPICO: dejar pasar la orden si no hay datos del lidar. Ante la
        # duda, un filtro de seguridad debe parar el robot.
        if (self.last_scan_time_ is None or
                (now - self.last_scan_time_).nanoseconds / 1e9 > self.scan_timeout_):
            self.get_logger().warning(
                'Sin datos recientes de scan: parada de seguridad', throttle_duration_sec=2.0)
            self.cmd_pub_.publish(out)
            return

        requested = msg.twist.linear.x
        allowed = safe_linear_velocity(requested, self.obstacle_distance_, self.config_)
        if allowed < requested:
            self.get_logger().info(
                f'Obstáculo a {self.obstacle_distance_:.2f} m: velocidad lineal '
                f'{requested:.2f} -> {allowed:.2f} m/s', throttle_duration_sec=1.0)
        out.twist = msg.twist
        out.twist.linear.x = allowed
        self.cmd_pub_.publish(out)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada de ros2 run."""
    try:
        with rclpy.init(args=args):
            node = SafetyFilterNode()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
