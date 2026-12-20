"""
Estadísticas de un topic sensor_msgs/Range leído de un bag (módulo 1.8, Python).

Qué hace
--------
Abre un bag de rosbag2, lee SOLO los mensajes del topic indicado (``/range`` por
defecto), los deserializa como ``sensor_msgs/msg/Range`` y escribe: número de
mensajes, duración (del primero al último) y rango mínimo, máximo y medio.

Es un programa de análisis *offline*: no crea ningún nodo ni necesita que haya
nada en marcha. Lee el archivo directamente con la API ``rosbag2_py``.

Conceptos de ROS 2 que demuestra
--------------------------------
- Lectura secuencial de bags con ``rosbag2_py.SequentialReader``.
- Filtros de lectura (``StorageFilter``) y metadatos (``get_all_topics_and_types``).
- Deserialización de mensajes CDR con ``rclpy.serialization.deserialize_message``.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m1_8_tools_py
    source install/setup.bash
    # Graba antes un bag, p. ej.:  ros2 bag record -o range_bag --topics /range
    ros2 run m1_8_tools_py bag_stats range_bag
    ros2 run m1_8_tools_py bag_stats range_bag --topic /robot1/front_range

Documentación oficial
---------------------
- Leer un bag desde Python: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Reading-From-A-Bag-File-Python.html
- Grabar y reproducir: https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import argparse
import sys

from rclpy.serialization import deserialize_message
import rosbag2_py
from sensor_msgs.msg import Range

EXPECTED_TYPE = 'sensor_msgs/msg/Range'


def main(args: list[str] | None = None) -> int:
    """Lee el bag y escribe las estadísticas. Devuelve el código de salida."""
    # --- Argumentos -----------------------------------------------------------------
    # argparse en vez de parámetros de ROS: este programa no es un nodo, es una
    # herramienta de línea de comandos que se ejecuta y termina.
    parser = argparse.ArgumentParser(description='Estadísticas de un topic Range de un bag')
    parser.add_argument('bag', help='ruta del bag (carpeta con metadata.yaml)')
    parser.add_argument('--topic', default='/range', help='topic a analizar (por defecto /range)')
    opts = parser.parse_args(args if args is not None else sys.argv[1:])

    # --- Abrir el bag -------------------------------------------------------------
    # storage_id='' -> rosbag2 deduce el formato (mcap o sqlite3) de metadata.yaml.
    # ConverterOptions('', ''): leemos en el mismo formato en que se grabó (CDR).
    reader = rosbag2_py.SequentialReader()
    # Si la ruta no existe, open() lanza RuntimeError: lo capturamos para dar
    # un mensaje claro en vez de una traza.
    try:
        reader.open(rosbag2_py.StorageOptions(uri=opts.bag, storage_id=''),
                    rosbag2_py.ConverterOptions('', ''))
    except RuntimeError as error:
        print(f"No se pudo abrir el bag '{opts.bag}': {error}")
        return 1

    # --- Comprobar que el topic existe y es del tipo esperado --------------------
    # ERROR TÍPICO: deserializar con un tipo distinto del grabado. No siempre
    # falla: puede devolver basura sin avisar. Por eso miramos los metadatos.
    types = {t.name: t.type for t in reader.get_all_topics_and_types()}
    if opts.topic not in types:
        print(f'El topic {opts.topic} no está en el bag. Topics: {sorted(types)}')
        return 1
    if types[opts.topic] != EXPECTED_TYPE:
        print(f'{opts.topic} es de tipo {types[opts.topic]}, no {EXPECTED_TYPE}')
        return 1

    # --- Leer solo nuestro topic ------------------------------------------------------
    # El filtro hace que el lector salte los demás topics sin deserializarlos.
    reader.set_filter(rosbag2_py.StorageFilter(topics=[opts.topic]))

    ranges: list[float] = []
    first_ns = last_ns = 0
    while reader.has_next():
        # read_next_ext() -> (topic, datos_serializados, t_recepción, t_publicación),
        # con los tiempos en nanosegundos.
        # ERROR TÍPICO: usar read_next(), de tutoriales antiguos. En Rolling
        # está obsoleto y avisa con un DeprecationWarning.
        _topic, data, recv_ns, _send_ns = reader.read_next_ext()
        msg = deserialize_message(data, Range)
        ranges.append(msg.range)
        if not first_ns:
            first_ns = recv_ns
        last_ns = recv_ns

    # --- Resultado --------------------------------------------------------------------
    if not ranges:
        print(f'El topic {opts.topic} no tiene mensajes')
        return 1
    print(f'Bag: {opts.bag}')
    print(f'Topic: {opts.topic} ({EXPECTED_TYPE})')
    print(f'Mensajes: {len(ranges)}')
    print(f'Duración: {(last_ns - first_ns) * 1e-9:.2f} s')
    print(f'Rango mínimo: {min(ranges):.3f} m')
    print(f'Rango máximo: {max(ranges):.3f} m')
    print(f'Rango medio: {sum(ranges) / len(ranges):.3f} m')
    return 0


if __name__ == '__main__':
    sys.exit(main())
