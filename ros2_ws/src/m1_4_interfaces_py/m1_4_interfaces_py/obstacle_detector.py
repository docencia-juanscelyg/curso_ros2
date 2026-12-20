"""
Detector de obstáculos que publica un mensaje PROPIO (módulo 1.4, Python).

Qué hace
--------
Se suscribe a ``/range`` (``sensor_msgs/msg/Range``, publicado por
``range_sensor`` del módulo 1.3) y, por cada lectura, publica un
``curso_interfaces/msg/Obstacle`` en ``/obstacles`` con un nivel de gravedad:
DANGER por debajo de 0.3 m, WARNING por debajo de 0.8 m e INFO en otro caso.

Conceptos de ROS 2 que demuestra
--------------------------------
- Importar y usar un mensaje definido en un paquete de interfaces propio.
- Constantes de un .msg (``Obstacle.LEVEL_DANGER``).
- Campos anidados (``header``) y reutilización de la cabecera de otro mensaje.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-up-to m1_4_interfaces_py m1_3_topics_py
    source install/setup.bash
    ros2 run m1_3_topics_py range_sensor          # en otra terminal
    ros2 run m1_4_interfaces_py obstacle_detector

Documentación oficial
---------------------
- Interfaces propias:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Custom-ROS2-Interfaces.html
"""  # noqa: E501

# Las interfaces generadas se importan como cualquier módulo de Python:
# <paquete>.msg, <paquete>.srv o <paquete>.action.
# ERROR TÍPICO: "ModuleNotFoundError: No module named 'curso_interfaces'".
# Falta compilar curso_interfaces o hacer `source install/setup.bash`.
from curso_interfaces.msg import Obstacle
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Range

DANGER_DISTANCE = 0.3    # [m]
WARNING_DISTANCE = 0.8   # [m]


def classify(distance: float) -> int:
    """Devuelve la constante de nivel correspondiente a una distancia."""
    # Usamos las constantes del mensaje en lugar de 0/1/2: si alguien cambia
    # los valores en el .msg, este código sigue siendo correcto.
    if distance < DANGER_DISTANCE:
        return Obstacle.LEVEL_DANGER
    if distance < WARNING_DISTANCE:
        return Obstacle.LEVEL_WARNING
    return Obstacle.LEVEL_INFO


class ObstacleDetector(Node):
    """Traduce lecturas de distancia en mensajes Obstacle."""

    def __init__(self) -> None:
        super().__init__('obstacle_detector')
        self.publisher_ = self.create_publisher(Obstacle, '/obstacles', 10)
        self.subscription_ = self.create_subscription(
            Range, '/range', self.range_callback, 10)
        # Último nivel publicado: solo escribimos en el log los cambios.
        self.last_level_: int | None = None
        self.get_logger().info(
            'Convirtiendo /range en curso_interfaces/msg/Obstacle en /obstacles')

    def range_callback(self, msg: Range) -> None:
        """Construye y publica un Obstacle a partir de una lectura."""
        obstacle = Obstacle()
        # Reutilizamos la cabecera de la medida original: conserva el instante
        # y el frame en que se midió, que es lo que interesa a quien lo recibe.
        obstacle.header = msg.header
        obstacle.sensor_id = msg.header.frame_id
        obstacle.distance = msg.range
        obstacle.angle = 0.0          # el sensor mira de frente
        obstacle.level = classify(msg.range)
        # ERROR TÍPICO: asignar un tipo incorrecto, p. ej. obstacle.level = 2.0
        # (float en un campo uint8). En Rolling, la asignación NO falla (la
        # comprobación de campos está desactivada por defecto), pero al publicar
        # el proceso aborta con "Assertion `PyLong_Check(field)' failed".
        # Para detectarlo en la propia asignación, ejecuta el nodo con la
        # variable de entorno ROS_PYTHON_CHECK_FIELDS=1.
        self.publisher_.publish(obstacle)

        if obstacle.level != self.last_level_:
            self.get_logger().info(
                f'Nivel {obstacle.level} a {obstacle.distance:.2f} m')
            self.last_level_ = obstacle.level


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = ObstacleDetector()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
