"""
Distancia recorrida por la tortuga, calculada desde un bag (solución 1.8, ej. 3, Python).

Qué hace
--------
Lee de un bag las poses ``turtlesim_msgs/msg/Pose`` (topic ``/turtle1/pose`` por
defecto) y suma la distancia euclídea entre cada par de poses consecutivas.
Escribe también el desplazamiento en línea recta (del inicio al final), la
duración y la velocidad media.

Conceptos de ROS 2 que demuestra
--------------------------------
- Lectura de bags con ``rosbag2_py`` (``SequentialReader``, ``StorageFilter``).
- Deserialización con ``rclpy.serialization.deserialize_message``.
- Análisis offline reproducible: el mismo bag da siempre el mismo resultado.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m1_8_ej3_distance_py
    source install/setup.bash
    ros2 run m1_8_ej3_distance_py bag_distance turtle_bag

Documentación oficial
---------------------
- Leer un bag desde Python: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Reading-From-A-Bag-File-Python.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import argparse
import math
import sys

from rclpy.serialization import deserialize_message
import rosbag2_py
from turtlesim_msgs.msg import Pose

EXPECTED_TYPE = 'turtlesim_msgs/msg/Pose'


def main(args: list[str] | None = None) -> int:
    """Lee las poses del bag y escribe la distancia recorrida."""
    parser = argparse.ArgumentParser(description='Distancia recorrida desde un bag')
    parser.add_argument('bag', help='ruta del bag (carpeta con metadata.yaml)')
    parser.add_argument('--topic', default='/turtle1/pose', help='topic de poses')
    opts = parser.parse_args(args if args is not None else sys.argv[1:])

    reader = rosbag2_py.SequentialReader()
    # Si la ruta no existe, open() lanza RuntimeError: lo capturamos para dar
    # un mensaje claro en vez de una traza.
    try:
        reader.open(rosbag2_py.StorageOptions(uri=opts.bag, storage_id=''),
                    rosbag2_py.ConverterOptions('', ''))
    except RuntimeError as error:
        print(f"No se pudo abrir el bag '{opts.bag}': {error}")
        return 1

    types = {t.name: t.type for t in reader.get_all_topics_and_types()}
    if types.get(opts.topic) != EXPECTED_TYPE:
        print(f'{opts.topic} no está en el bag o no es {EXPECTED_TYPE}. '
              f'Topics: {sorted(types)}')
        return 1
    reader.set_filter(rosbag2_py.StorageFilter(topics=[opts.topic]))

    count = 0
    distance = 0.0
    first: Pose | None = None
    prev: Pose | None = None
    last: Pose | None = None
    first_ns = last_ns = 0
    while reader.has_next():
        _topic, data, recv_ns, _send_ns = reader.read_next_ext()
        pose = deserialize_message(data, Pose)
        if prev is not None:
            # Sumamos el tramo recorrido desde la pose anterior. turtlesim
            # publica la pose ~62 veces por segundo, así que los tramos son muy
            # cortos y la suma aproxima muy bien la longitud de la trayectoria.
            # ERROR TÍPICO: calcular solo la distancia entre la primera y la
            # última pose. Eso es el desplazamiento, no la distancia recorrida:
            # una vuelta completa daría casi 0.
            distance += math.hypot(pose.x - prev.x, pose.y - prev.y)
        else:
            first = pose
            first_ns = recv_ns
        prev = last = pose
        last_ns = recv_ns
        count += 1

    if first is None or last is None:
        print(f'El topic {opts.topic} no tiene mensajes')
        return 1
    duration = (last_ns - first_ns) * 1e-9
    print(f'Poses leídas: {count}')
    print(f'Duración: {duration:.2f} s')
    print(f'Distancia recorrida: {distance:.3f}')
    print(f'Desplazamiento en línea recta: {math.hypot(last.x - first.x, last.y - first.y):.3f}')
    if duration > 0.0:
        print(f'Velocidad media: {distance / duration:.3f} por segundo')
    return 0


if __name__ == '__main__':
    sys.exit(main())
