#!/usr/bin/env python3
r"""
Genera el bag de regresión del filtro de seguridad (módulo 2.8).

Qué hace
    Escribe un bag MCAP pequeño y determinista con tres topics:
    - /scan (sensor_msgs/LaserScan, 120 haces de 3 grados): escenarios con un
      obstáculo que se acerca de frente, un obstáculo lateral muy cercano y
      lecturas no válidas (NaN, inf, por debajo de range_min).
    - /cmd_vel_in (geometry_msgs/TwistStamped): órdenes hacia delante, atrás
      y de giro.
    - /cmd_vel_expected (geometry_msgs/TwistStamped): la salida que daba la
      versión 0.1.0 de la lógica (la "referencia dorada").
    El test test_regression_bag.py vuelve a pasar las entradas por la lógica
    actual y compara con la referencia: si un cambio altera el
    comportamiento, el test falla.

Cómo usarlo (solo si se cambia el comportamiento A PROPÓSITO)
    cd curso_ros2/ros2_ws && source install/setup.bash
    python3 src/m2_8_testing_py/scripts/generate_regression_bag.py \\
        src/m2_8_testing_py/test/data/safety_regression
    cp -r src/m2_8_testing_py/test/data/safety_regression src/m2_8_testing_cpp/test/data/

Documentación:
    https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Recording-A-Bag-From-Your-Own-Node-Py.html
"""

import math
import pathlib
import shutil
import sys

from geometry_msgs.msg import TwistStamped
from m2_8_testing_py.safety_filter import (
    min_range_in_sector, safe_linear_velocity, SafetyConfig)
from rclpy.serialization import serialize_message
import rosbag2_py
from sensor_msgs.msg import LaserScan

BEAMS = 120
INCREMENT = math.radians(3.0)
PERIOD_NS = 100_000_000        # 10 Hz
CONFIG = SafetyConfig()        # valores por defecto del nodo


def make_scan(front: float, side: float = 4.0, lateral: float | None = None,
              invalid: bool = False) -> LaserScan:
    """Crea un scan con un obstáculo frontal (±9 grados) y opciones extra."""
    scan = LaserScan()
    scan.header.frame_id = 'laser_link'
    scan.angle_min = -math.pi
    scan.angle_increment = INCREMENT
    scan.angle_max = scan.angle_min + (BEAMS - 1) * INCREMENT
    scan.range_min = 0.12
    scan.range_max = 10.0
    ranges = [side] * BEAMS
    center = BEAMS // 2                       # haz de 0 grados
    for k in range(-3, 4):
        ranges[center + k] = front
    if lateral is not None:                   # obstáculo a +90 grados
        ranges[center + 30] = lateral
    if invalid:                               # lecturas que hay que ignorar
        ranges[center - 1] = math.nan
        ranges[center] = math.inf
        ranges[center + 1] = 0.05
    scan.ranges = ranges
    return scan


def scenarios() -> list[tuple[LaserScan, float, float]]:
    """Lista de (scan, velocidad lineal pedida, velocidad angular pedida)."""
    steps = []
    for i in range(40):                       # obstáculo que se acerca de 2.0 a 0.2 m
        steps.append((make_scan(front=2.0 - i * 0.045), 0.5, 0.0))
    for i in range(10):                       # marcha atrás frente al obstáculo
        steps.append((make_scan(front=0.25), -0.2, 0.0))
    for i in range(10):                       # giro en el sitio para escapar
        steps.append((make_scan(front=0.25), 0.0, 0.6))
    for i in range(10):                       # obstáculo lateral cercano: no frena
        steps.append((make_scan(front=3.0, lateral=0.2), 0.4, 0.0))
    for i in range(10):                       # lecturas no válidas delante
        steps.append((make_scan(front=0.9, invalid=True), 0.5, 0.1))
    return steps


def main() -> int:
    """Escribe el bag en la carpeta indicada (la reemplaza si existe)."""
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    out = pathlib.Path(sys.argv[1])
    if out.exists():
        shutil.rmtree(out)

    writer = rosbag2_py.SequentialWriter()
    writer.open(rosbag2_py.StorageOptions(uri=str(out), storage_id='mcap'),
                rosbag2_py.ConverterOptions('', ''))
    for topic_id, (name, msg_type) in enumerate([
            ('/scan', 'sensor_msgs/msg/LaserScan'),
            ('/cmd_vel_in', 'geometry_msgs/msg/TwistStamped'),
            ('/cmd_vel_expected', 'geometry_msgs/msg/TwistStamped')]):
        writer.create_topic(rosbag2_py.TopicMetadata(
            id=topic_id, name=name, type=msg_type, serialization_format='cdr'))

    t0 = 1_700_000_000_000_000_000           # instante fijo: el bag es reproducible
    for i, (scan, linear, angular) in enumerate(scenarios()):
        t = t0 + i * PERIOD_NS
        scan.header.stamp.sec, scan.header.stamp.nanosec = divmod(t, 1_000_000_000)
        cmd = TwistStamped()
        cmd.header.stamp = scan.header.stamp
        cmd.twist.linear.x = linear
        cmd.twist.angular.z = angular
        expected = TwistStamped()
        expected.header = cmd.header
        distance = min_range_in_sector(scan.ranges, scan.angle_min, scan.angle_increment,
                                       scan.range_min, scan.range_max,
                                       CONFIG.sector_half_angle)
        expected.twist.linear.x = safe_linear_velocity(linear, distance, CONFIG)
        expected.twist.angular.z = angular
        # serialize_message() devuelve bytes, que es lo que write() espera; el
        # stub de tipos de rosbag2_py declara str, de ahí el type: ignore.
        writer.write('/scan', serialize_message(scan), t)  # type: ignore[call-overload]
        writer.write('/cmd_vel_in', serialize_message(cmd),  # type: ignore[call-overload]
                     t + 1_000_000)
        writer.write('/cmd_vel_expected',  # type: ignore[call-overload]
                     serialize_message(expected), t + 2_000_000)
    del writer                                 # cierra el archivo y escribe metadata.yaml
    print(f'Bag escrito en {out} ({len(scenarios())} pasos)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
