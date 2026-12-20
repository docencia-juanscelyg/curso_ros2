"""
Suscriptor que calcula estadísticas de un sensor de distancia (módulo 1.3, Python).

Qué hace
--------
Se suscribe a ``/range`` y, cada 10 mensajes, escribe la media, el mínimo y el
máximo de esas 10 lecturas. Es el segundo suscriptor del mismo topic: el
publicador no sabe que existe.

Conceptos de ROS 2 que demuestra
--------------------------------
- Un topic con N suscriptores (1 publicador -> topic -> N suscriptores).
- Estado interno en el nodo entre callbacks.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m1_3_topics_py
    source install/setup.bash
    ros2 run m1_3_topics_py range_sensor        # en otra terminal
    ros2 run m1_3_topics_py range_stats

Documentación oficial
---------------------
- Topics: https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html
"""

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Range

# Número de lecturas por bloque de estadísticas.
WINDOW_SIZE = 10


class RangeStats(Node):
    """Nodo que acumula lecturas de /range y publica estadísticas en el log."""

    def __init__(self) -> None:
        super().__init__('range_stats')
        # Lista con las lecturas del bloque actual. Es estado del nodo: vive
        # entre una llamada al callback y la siguiente.
        self.readings_: list[float] = []
        self.subscription_ = self.create_subscription(
            Range, '/range', self.range_callback, 10)
        self.get_logger().info(f'Calculando estadísticas de /range cada {WINDOW_SIZE} mensajes')

    def range_callback(self, msg: Range) -> None:
        """Acumula la lectura y, al completar el bloque, escribe las estadísticas."""
        self.readings_.append(msg.range)
        if len(self.readings_) < WINDOW_SIZE:
            return
        mean = sum(self.readings_) / len(self.readings_)
        self.get_logger().info(
            f'Últimas {WINDOW_SIZE} lecturas: media={mean:.2f} m, '
            f'mín={min(self.readings_):.2f} m, máx={max(self.readings_):.2f} m')
        # Empezamos un bloque nuevo.
        self.readings_.clear()


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = RangeStats()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
