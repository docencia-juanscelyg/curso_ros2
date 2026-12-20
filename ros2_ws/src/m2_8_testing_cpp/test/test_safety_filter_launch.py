"""
Test de integración del nodo safety_filter_node con launch_testing.

Qué comprueba
    1. Sin datos del lidar, el nodo para el robot (publica velocidad 0).
    2. Con un obstáculo a 0.3 m delante, la orden de 0.5 m/s sale a 0.
    3. Sin obstáculos, la orden sale intacta.
    Y, al terminar, que el nodo ha salido limpiamente.

Cómo funciona
    generate_test_description() lanza el nodo (como un launch normal) y
    ReadyToTest() da la salida a los tests. EnableRmwIsolation() aísla la
    comunicación ROS del test, para que no la contaminen otros nodos que haya
    en marcha en el equipo. Los tests crean su propio nodo rclpy, publican
    entradas y esperan la salida.

Cómo ejecutarlo
    colcon test --packages-select m2_8_testing_cpp
    (o solo este: launch_test test/test_safety_filter_launch.py)

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Integration.html
"""

import math
import time
import unittest

from geometry_msgs.msg import TwistStamped
import launch
import launch_ros.actions
import launch_testing
import launch_testing.actions
import launch_testing.asserts
from launch_testing_ros.actions import EnableRmwIsolation
import pytest
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan


@pytest.mark.launch_test
def generate_test_description() -> launch.LaunchDescription:
    """Lanza el nodo que se va a probar."""
    return launch.LaunchDescription([
        EnableRmwIsolation(),
        launch_ros.actions.Node(
            package='m2_8_testing_cpp', executable='safety_filter_node', output='screen'),
        launch_testing.actions.ReadyToTest(),
    ])


def make_scan(front: float) -> LaserScan:
    """Lidar de 360 haces con un obstáculo de ±10 grados a la distancia front."""
    scan = LaserScan()
    scan.header.frame_id = 'laser_link'
    scan.angle_min = -math.pi
    scan.angle_increment = math.radians(1.0)
    scan.angle_max = scan.angle_min + 359 * scan.angle_increment
    scan.range_min = 0.12
    scan.range_max = 10.0
    ranges = [5.0] * 360
    for deg in range(-10, 11):
        ranges[deg + 180] = front
    scan.ranges = ranges
    return scan


class TestSafetyFilterNode(unittest.TestCase):
    """Tests activos: se ejecutan mientras el nodo está en marcha."""

    @classmethod
    def setUpClass(cls) -> None:
        rclpy.init()

    @classmethod
    def tearDownClass(cls) -> None:
        rclpy.shutdown()

    def setUp(self) -> None:
        self.node = Node('safety_filter_tester')
        self.received: list[TwistStamped] = []
        self.scan_pub = self.node.create_publisher(LaserScan, 'scan', 10)
        self.cmd_pub = self.node.create_publisher(TwistStamped, 'cmd_vel_in', 10)
        self.node.create_subscription(
            TwistStamped, 'cmd_vel', lambda msg: self.received.append(msg), 10)
        # Esperamos a que el nodo probado esté conectado a nuestros topics.
        # ERROR TÍPICO: publicar nada más crear el publicador; el
        # descubrimiento tarda y los primeros mensajes se pierden.
        self.wait_for(lambda: self.cmd_pub.get_subscription_count() > 0 and
                      self.node.count_publishers('cmd_vel') > 0)

    def tearDown(self) -> None:
        self.node.destroy_node()

    def wait_for(self, condition, timeout: float = 10.0) -> bool:
        """Atiende callbacks hasta que condition() sea cierta o venza el plazo."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if condition():
                return True
            rclpy.spin_once(self.node, timeout_sec=0.1)
        return condition()

    def command(self, linear: float, scan: LaserScan | None) -> float:
        """Publica (opcionalmente) un scan y una orden; devuelve la velocidad filtrada."""
        if scan is not None:
            # Varias veces: así seguro que llega aunque el scan sea best effort.
            for _ in range(3):
                self.scan_pub.publish(scan)
                rclpy.spin_once(self.node, timeout_sec=0.05)
        self.received.clear()
        cmd = TwistStamped()
        cmd.twist.linear.x = linear
        self.cmd_pub.publish(cmd)
        self.assertTrue(self.wait_for(lambda: len(self.received) > 0), 'No llegó cmd_vel')
        return self.received[-1].twist.linear.x

    def test_1_stops_without_scan(self) -> None:
        self.assertEqual(self.command(0.5, scan=None), 0.0)

    def test_2_stops_with_close_obstacle(self) -> None:
        self.assertEqual(self.command(0.5, make_scan(front=0.3)), 0.0)

    def test_3_passes_without_obstacle(self) -> None:
        self.assertAlmostEqual(self.command(0.5, make_scan(front=5.0)), 0.5)


@launch_testing.post_shutdown_test()
class TestSafetyFilterShutdown(unittest.TestCase):
    """Tests posteriores: se ejecutan cuando el nodo ya ha terminado."""

    def test_exit_code(self, proc_info) -> None:
        # 0 = salida normal; -2 (SIGINT) también se acepta como salida limpia.
        launch_testing.asserts.assertExitCodes(proc_info)
