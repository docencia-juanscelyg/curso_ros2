"""
Construye un perfil de QoS a partir de parámetros (módulo 2.4, Python).

Lo usan ``qos_talker`` y ``qos_listener``: así los dos extremos se configuran
igual desde la línea de órdenes, por ejemplo::

    ros2 run m2_4_qos_py qos_talker --ros-args -p reliability:=best_effort

Parámetros que declara en el nodo:

- ``reliability``: ``reliable`` | ``best_effort``
- ``durability``: ``volatile`` | ``transient_local``
- ``history``: ``keep_last`` | ``keep_all``
- ``depth``: entero >= 1 (solo cuenta con ``keep_last``)
- ``deadline_ms``: plazo máximo entre mensajes en ms (0 = sin plazo)

Documentación oficial:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html
"""  # noqa: E501

from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy

RELIABILITY = {
    'reliable': ReliabilityPolicy.RELIABLE,
    'best_effort': ReliabilityPolicy.BEST_EFFORT,
}
DURABILITY = {
    'volatile': DurabilityPolicy.VOLATILE,
    'transient_local': DurabilityPolicy.TRANSIENT_LOCAL,
}
HISTORY = {
    'keep_last': HistoryPolicy.KEEP_LAST,
    'keep_all': HistoryPolicy.KEEP_ALL,
}


def qos_from_parameters(node: Node) -> QoSProfile:
    """Declara los parámetros de QoS en el nodo y devuelve el perfil."""
    node.declare_parameter('reliability', 'reliable')
    node.declare_parameter('durability', 'volatile')
    node.declare_parameter('history', 'keep_last')
    node.declare_parameter('depth', 10)
    node.declare_parameter('deadline_ms', 0)
    rel = node.get_parameter('reliability').value
    dur = node.get_parameter('durability').value
    hist = node.get_parameter('history').value
    depth = node.get_parameter('depth').value
    deadline_ms = node.get_parameter('deadline_ms').value
    # Validamos antes de usar: un error claro al arrancar es mejor que un
    # KeyError incomprensible en mitad de la ejecución.
    for name, value, options in (('reliability', rel, RELIABILITY),
                                 ('durability', dur, DURABILITY),
                                 ('history', hist, HISTORY)):
        if value not in options:
            raise ValueError(f'{name}={value!r} no es válido; usa {list(options)}')
    if depth < 1:
        raise ValueError('depth debe ser >= 1')
    qos = QoSProfile(
        reliability=RELIABILITY[rel], durability=DURABILITY[dur],
        history=HISTORY[hist], depth=depth)
    # Deadline: el publicador promete publicar al menos cada deadline_ms y el
    # suscriptor exige recibir al menos cada deadline_ms. 0 = "infinito".
    if deadline_ms > 0:
        qos.deadline = Duration(nanoseconds=deadline_ms * 1_000_000)
    return qos


def describe(qos: QoSProfile) -> str:
    """Texto corto con las políticas principales, p. ej. RELIABLE, VOLATILE, KEEP_LAST(10)."""
    history = f'{qos.history.name}({qos.depth})' \
        if qos.history == HistoryPolicy.KEEP_LAST else qos.history.name
    text = f'{qos.reliability.name}, {qos.durability.name}, {history}'
    # Un deadline de 0 significa "sin plazo" (es el valor por defecto).
    if qos.deadline.nanoseconds > 0:
        text += f', DEADLINE({qos.deadline.nanoseconds // 1_000_000} ms)'
    return text
