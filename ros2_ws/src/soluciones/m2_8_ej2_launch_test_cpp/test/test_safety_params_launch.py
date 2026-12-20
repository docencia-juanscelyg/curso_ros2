"""
Test de integración del filtro de seguridad (solución 2.8, ejercicio 2).

Qué comprueba
    Lanza DOS instancias de safety_filter_node, cada una en su namespace:
    - /default: parámetros por defecto (stop 0.4 m, slow 1.0 m).
    - /strict: stop_distance 1.0 m y slow_distance 2.0 m.
    Y comprueba:
    1. Parada por falta de datos: si el lidar deja de publicar más de
       scan_timeout (0.5 s), la orden siguiente sale a 0.
    2. Con un obstáculo a 0.8 m, /strict para y /default solo reduce.
    3. Con un obstáculo a 1.5 m, /strict reduce a la mitad y /default no.
    Y, al terminar, que los dos nodos han salido limpiamente.

Conceptos que demuestra
    - launch_testing: generate_test_description(), ReadyToTest(), tests
      activos y tests post-shutdown.
    - Pasar parámetros y namespaces a los nodos que se prueban.
    - EnableRmwIsolation(): aislar el test de otros nodos del equipo.

Cómo ejecutarlo
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-up-to m2_8_ej2_launch_test_cpp
    colcon test --packages-select m2_8_ej2_launch_test_cpp
    colcon test-result --verbose
    (o solo este: launch_test src/soluciones/m2_8_ej2_launch_test_cpp/test/
    test_safety_params_launch.py)

Documentación oficial
    https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Integration.html
"""

import math
import time
from typing import Callable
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

# Paquete del nodo que se prueba. Este archivo es una copia del de la
# solución Python (m2_8_ej2_launch_test_py) cambiando solo esta línea.
PACKAGE = 'm2_8_testing_cpp'


@pytest.mark.launch_test
def generate_test_description() -> launch.LaunchDescription:
    """Lanza el nodo dos veces, con parámetros distintos."""
    return launch.LaunchDescription([
        # ERROR TÍPICO: olvidar EnableRmwIsolation(). colcon test ejecuta
        # los tests de varios paquetes a la vez; sin aislamiento, el nodo de
        # otro test publica en nuestro /default/cmd_vel y el resultado
        # cambia de una ejecución a otra. Debe ser la PRIMERA acción.
        EnableRmwIsolation(),
        launch_ros.actions.Node(
            package=PACKAGE, executable='safety_filter_node',
            namespace='default', output='screen'),
        launch_ros.actions.Node(
            package=PACKAGE, executable='safety_filter_node',
            namespace='strict', output='screen',
            parameters=[{'stop_distance': 1.0, 'slow_distance': 2.0}]),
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


class Robot:
    """Publicadores y suscriptor del tester para un namespace."""

    def __init__(self, node: Node, namespace: str) -> None:
        self.received: list[TwistStamped] = []
        self.scan_pub = node.create_publisher(LaserScan, f'/{namespace}/scan', 10)
        self.cmd_pub = node.create_publisher(TwistStamped, f'/{namespace}/cmd_vel_in', 10)
        self.cmd_topic = f'/{namespace}/cmd_vel'
        node.create_subscription(
            TwistStamped, self.cmd_topic, lambda msg: self.received.append(msg), 10)


class TestSafetyParams(unittest.TestCase):
    """Tests activos: se ejecutan mientras los nodos están en marcha."""

    @classmethod
    def setUpClass(cls) -> None:
        rclpy.init()

    @classmethod
    def tearDownClass(cls) -> None:
        rclpy.shutdown()

    def setUp(self) -> None:
        self.node = Node('safety_params_tester')
        self.robots = {ns: Robot(self.node, ns) for ns in ('default', 'strict')}
        # Esperar a que los dos nodos probados estén conectados.
        self.assertTrue(self.spin_until(lambda: all(
            r.cmd_pub.get_subscription_count() > 0 and
            self.node.count_publishers(r.cmd_topic) > 0 for r in self.robots.values())))

    def tearDown(self) -> None:
        self.node.destroy_node()

    def spin_until(self, condition: Callable[[], bool], timeout: float = 10.0) -> bool:
        """Atiende callbacks hasta que condition() sea cierta o venza el plazo."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if condition():
                return True
            rclpy.spin_once(self.node, timeout_sec=0.05)
        return condition()

    def send_scan(self, front: float) -> None:
        """Publica varias veces el scan (es best effort en el nodo probado)."""
        for _ in range(3):
            for robot in self.robots.values():
                robot.scan_pub.publish(make_scan(front))
            rclpy.spin_once(self.node, timeout_sec=0.05)

    def command(self, namespace: str, linear: float) -> float:
        """Publica una orden en un namespace y devuelve la velocidad filtrada."""
        robot = self.robots[namespace]
        robot.received.clear()
        cmd = TwistStamped()
        cmd.twist.linear.x = linear
        robot.cmd_pub.publish(cmd)
        self.assertTrue(self.spin_until(lambda: len(robot.received) > 0),
                        f'No llegó {robot.cmd_topic}')
        return robot.received[-1].twist.linear.x

    def test_1_fail_safe_when_scan_stops(self) -> None:
        self.send_scan(front=5.0)
        self.assertAlmostEqual(self.command('default', 0.5), 0.5)
        # Dejamos de publicar scans durante 1 s (> scan_timeout = 0.5 s).
        # ERROR TÍPICO: usar time.sleep(1.0) aquí. Funciona, pero bloquea los
        # callbacks del tester; mejor seguir atendiéndolos mientras esperamos.
        self.spin_until(lambda: False, timeout=1.0)
        self.assertEqual(self.command('default', 0.5), 0.0)

    def test_2_strict_stops_earlier(self) -> None:
        self.send_scan(front=0.8)
        self.assertEqual(self.command('strict', 0.5), 0.0)
        # default: 0.5 * (0.8 - 0.4) / (1.0 - 0.4) = 0.333...
        self.assertAlmostEqual(self.command('default', 0.5), 0.5 * 0.4 / 0.6, places=5)

    def test_3_strict_slows_down(self) -> None:
        self.send_scan(front=1.5)
        # strict: 0.5 * (1.5 - 1.0) / (2.0 - 1.0) = 0.25; default: libre.
        self.assertAlmostEqual(self.command('strict', 0.5), 0.25, places=5)
        self.assertAlmostEqual(self.command('default', 0.5), 0.5)


@launch_testing.post_shutdown_test()
class TestSafetyParamsShutdown(unittest.TestCase):
    """Tests posteriores: se ejecutan cuando los nodos ya han terminado."""

    def test_exit_code(self, proc_info) -> None:
        launch_testing.asserts.assertExitCodes(proc_info)
