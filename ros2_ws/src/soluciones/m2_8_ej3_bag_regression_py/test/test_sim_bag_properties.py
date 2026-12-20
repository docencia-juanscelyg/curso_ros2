"""
Regresión con un bag real de simulación (solución 2.8, ejercicio 3).

Qué hace
    Lee test/data/sim_braking: 8 s de /scan y /cmd_vel grabados mientras el
    robot simulado avanzaba a 0.5 m/s hacia una pared con safety_filter_node
    en marcha. No hay "salida esperada" grabada; en su lugar se comprueban
    PROPIEDADES que deben cumplirse siempre:
    1. La velocidad filtrada está en [0, 0.5] (nunca más de lo pedido).
    2. Si el último scan ve un obstáculo a <= stop_distance, la velocidad es 0.
    3. El robot nunca se acerca a menos de 0.35 m de la pared.
    4. El robot frena: al final del bag va a menos de 0.05 m/s.

Conceptos que demuestra
    - Tests de propiedades frente a tests con referencia exacta: con datos
      reales (con ruido) no hay un valor exacto que comparar, pero sí reglas.
    - Leer un bag con rosbag2_py (read_next_ext) y deserializar mensajes.

Cómo ejecutarlo
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-up-to m2_8_ej3_bag_regression_py
    colcon test --packages-select m2_8_ej3_bag_regression_py
    colcon test-result --verbose

Documentación oficial
    https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Recording-A-Bag-From-Your-Own-Node-Py.html
"""

import math
from pathlib import Path

from geometry_msgs.msg import TwistStamped
from m2_8_testing_py.safety_filter import min_range_in_sector, SafetyConfig
import pytest
from rclpy.serialization import deserialize_message
import rosbag2_py
from sensor_msgs.msg import LaserScan

# El bag está junto al test, en el código fuente (no se instala).
BAG_DIR = Path(__file__).parent / 'data' / 'sim_braking'
REQUESTED = 0.5         # velocidad que se pidió durante la grabación [m/s]
MIN_CLEARANCE = 0.35    # distancia mínima aceptable a la pared [m]


@pytest.fixture(scope='module')
def samples() -> list[tuple[float, float]]:
    """Pares (distancia frontal del último scan, velocidad filtrada) del bag."""
    reader = rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=str(BAG_DIR), storage_id='mcap'),
                rosbag2_py.ConverterOptions('', ''))
    config = SafetyConfig()
    distance = math.inf
    pairs: list[tuple[float, float]] = []
    while reader.has_next():
        topic, data, _, _ = reader.read_next_ext()
        if topic == '/scan':
            scan = deserialize_message(data, LaserScan)
            distance = min_range_in_sector(
                scan.ranges, scan.angle_min, scan.angle_increment,
                scan.range_min, scan.range_max, config.sector_half_angle)
        elif topic == '/cmd_vel':
            # ERROR TÍPICO: emparejar cada orden con un scan "cualquiera".
            # El orden del bag es el de llegada: usamos el último scan
            # recibido antes de la orden, que es el que tenía el nodo.
            twist = deserialize_message(data, TwistStamped)
            pairs.append((distance, twist.twist.linear.x))
    assert len(pairs) == 80, 'El bag no tiene los 80 mensajes de /cmd_vel esperados'
    return pairs


def test_speed_within_limits(samples: list[tuple[float, float]]) -> None:
    for distance, speed in samples:
        assert 0.0 <= speed <= REQUESTED + 1e-9, f'{speed} m/s a {distance:.3f} m'


def test_stops_inside_stop_distance(samples: list[tuple[float, float]]) -> None:
    stop = SafetyConfig().stop_distance
    inside = [(d, v) for d, v in samples if d <= stop]
    # El bag debe contener el caso que queremos comprobar; si no, el test no
    # demostraría nada (ERROR TÍPICO: un test que pasa porque no comprueba).
    assert inside, 'El bag no llega a la distancia de parada'
    for distance, speed in inside:
        assert speed == 0.0, f'{speed} m/s con un obstáculo a {distance:.3f} m'


def test_keeps_minimum_clearance(samples: list[tuple[float, float]]) -> None:
    closest = min(distance for distance, _ in samples)
    assert closest >= MIN_CLEARANCE, f'Se acercó a {closest:.3f} m'


def test_robot_brakes(samples: list[tuple[float, float]]) -> None:
    assert samples[0][1] == pytest.approx(REQUESTED)    # empieza sin frenar
    assert samples[-1][1] < 0.05                        # termina casi parado
