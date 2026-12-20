"""
Test de integración del guardián con launch_testing.

Arranca collision_guard como nodo gestionado (autostart), le envía scans y
órdenes, y comprueba la velocidad que publica. No necesita Gazebo.
Se ejecuta con ``colcon test --packages-select p2_diff_robot_cpp`` (add_launch_test).
"""

import math
import time
import unittest

from geometry_msgs.msg import TwistStamped
import launch
import launch_ros.actions
import launch_testing.actions
from launch_testing_ros.actions import EnableRmwIsolation
import pytest
import rclpy
from rclpy.node import Node
from rclpy.publisher import Publisher
from sensor_msgs.msg import LaserScan


@pytest.mark.launch_test
def generate_test_description() -> launch.LaunchDescription:
    """Lanza el nodo bajo prueba y avisa de que la prueba puede empezar."""
    guard = launch_ros.actions.LifecycleNode(
        package='p2_diff_robot_cpp', executable='collision_guard',
        name='collision_guard', namespace='', autostart=True,
        parameters=[{'stop_distance': 0.45, 'slow_distance': 1.0}])
    # EnableRmwIsolation da a este test un ROS_DOMAIN_ID libre. Sin ella, si
    # colcon ejecuta a la vez los tests de dos paquetes con los mismos topics
    # (p2_diff_robot_py y p2_diff_robot_cpp), se mezclan sus mensajes.
    # ERROR TÍPICO: tests de integración que pasan uno a uno y fallan al azar
    # con `colcon test`, que ejecuta los paquetes en paralelo.
    return launch.LaunchDescription([
        EnableRmwIsolation(), guard, launch_testing.actions.ReadyToTest()])


class TestCollisionGuard(unittest.TestCase):
    """Comportamiento del guardián visto desde fuera (sus topics)."""

    node: Node
    received: list[TwistStamped]
    scan_pub: Publisher[LaserScan]
    cmd_pub: Publisher[TwistStamped]

    @classmethod
    def setUpClass(cls) -> None:
        rclpy.init()
        cls.node = rclpy.create_node('guard_tester')
        cls.received = []
        cls.node.create_subscription(
            TwistStamped, 'cmd_vel', lambda msg: cls.received.append(msg), 10)
        cls.scan_pub = cls.node.create_publisher(LaserScan, 'scan', 10)
        cls.cmd_pub = cls.node.create_publisher(TwistStamped, 'cmd_vel_in', 10)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.node.destroy_node()
        rclpy.shutdown()

    def drive_towards(self, front_distance: float, seconds: float = 1.5) -> float:
        """Publica scans y órdenes de 0.4 m/s; devuelve la última velocidad publicada."""
        scan = LaserScan()
        scan.header.frame_id = 'laser_link'
        scan.angle_min = -math.pi
        scan.angle_increment = math.tau / 360
        scan.angle_max = scan.angle_min + 359 * scan.angle_increment
        scan.range_min, scan.range_max = 0.12, 10.0
        # Obstáculo en ±10° alrededor de 0 rad (índices 170-190), nada en el resto.
        scan.ranges = [front_distance if 170 <= i <= 190 else math.inf for i in range(360)]
        cmd = TwistStamped()
        cmd.twist.linear.x = 0.4
        self.received.clear()
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.scan_pub.publish(scan)
            self.cmd_pub.publish(cmd)
            rclpy.spin_once(self.node, timeout_sec=0.05)
        self.assertTrue(self.received, 'collision_guard no publica en /cmd_vel')
        return self.received[-1].twist.linear.x

    def test_1_becomes_active(self) -> None:
        """Con autostart, el nodo acaba publicando (está en active)."""
        end = time.monotonic() + 10.0
        while not self.received and time.monotonic() < end:
            rclpy.spin_once(self.node, timeout_sec=0.1)
        self.assertTrue(self.received)

    def test_2_free_path(self) -> None:
        """Sin obstáculos deja pasar la velocidad pedida."""
        self.assertAlmostEqual(self.drive_towards(math.inf), 0.4, places=3)

    def test_3_slows_down(self) -> None:
        """A 0.725 m (mitad de la zona de frenado) va a la mitad de velocidad."""
        self.assertAlmostEqual(self.drive_towards(0.725), 0.2, places=3)

    def test_4_stops(self) -> None:
        """A 0.3 m se detiene."""
        self.assertAlmostEqual(self.drive_towards(0.3), 0.0, places=3)

    def test_5_deadman(self) -> None:
        """Ejercicio 3: si dejan de llegar órdenes, publica 0 tras cmd_timeout."""
        self.assertAlmostEqual(self.drive_towards(math.inf), 0.4, places=3)
        self.received.clear()
        end = time.monotonic() + 1.0  # el doble de cmd_timeout (0.5 s)
        while time.monotonic() < end:
            rclpy.spin_once(self.node, timeout_sec=0.05)
        self.assertTrue(self.received)
        self.assertAlmostEqual(self.received[-1].twist.linear.x, 0.0, places=3)
