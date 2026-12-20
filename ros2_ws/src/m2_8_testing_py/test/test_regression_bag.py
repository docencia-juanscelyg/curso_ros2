"""
Test de regresión con un bag (pytest + rosbag2_py).

Qué comprueba
    Lee test/data/safety_regression (generado con
    scripts/generate_regression_bag.py), pasa cada par (/scan, /cmd_vel_in)
    por la lógica actual y compara el resultado con /cmd_vel_expected, la
    salida que daba la versión de referencia. No arranca ningún nodo: es
    rápido y determinista, pero usa datos con la forma real de los mensajes.

Documentación:
    https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Recording-A-Bag-From-Your-Own-Node-Py.html
"""

import math
import pathlib

from geometry_msgs.msg import TwistStamped
from m2_8_testing_py.safety_filter import (
    min_range_in_sector, safe_linear_velocity, SafetyConfig)
import pytest
from rclpy.serialization import deserialize_message
import rosbag2_py
from sensor_msgs.msg import LaserScan

BAG = pathlib.Path(__file__).parent / 'data' / 'safety_regression'


def test_logic_matches_recorded_reference() -> None:
    reader = rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=str(BAG), storage_id='mcap'),
                rosbag2_py.ConverterOptions('', ''))
    config = SafetyConfig()
    distance = math.inf
    computed: TwistStamped | None = None
    compared = 0
    while reader.has_next():
        # read_next_ext() devuelve también el tiempo de envío; read_next() está
        # obsoleto en Rolling.
        topic, data, _recv_ns, _send_ns = reader.read_next_ext()
        if topic == '/scan':
            scan = deserialize_message(data, LaserScan)
            distance = min_range_in_sector(scan.ranges, scan.angle_min, scan.angle_increment,
                                           scan.range_min, scan.range_max,
                                           config.sector_half_angle)
        elif topic == '/cmd_vel_in':
            cmd = deserialize_message(data, TwistStamped)
            computed = TwistStamped()
            computed.twist.linear.x = safe_linear_velocity(cmd.twist.linear.x, distance, config)
            computed.twist.angular.z = cmd.twist.angular.z
        elif topic == '/cmd_vel_expected':
            expected = deserialize_message(data, TwistStamped)
            assert computed is not None, 'El bag tiene una salida sin entrada previa'
            # ERROR TÍPICO: comparar floats con ==; usa una tolerancia.
            assert computed.twist.linear.x == pytest.approx(expected.twist.linear.x, abs=1e-9)
            assert computed.twist.angular.z == pytest.approx(expected.twist.angular.z, abs=1e-9)
            compared += 1
    assert compared == 80, f'Se esperaban 80 comparaciones y hubo {compared}'
