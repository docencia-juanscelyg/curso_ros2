"""
Nodo con un timer a 2 Hz (solución 1.2, ejercicio 1, versión Python).

Qué hace
--------
El nodo ``heartbeat`` escribe dos veces por segundo «latido N» junto con el tiempo
transcurrido desde que arrancó, medido con el reloj del nodo.

Conceptos de ROS 2 que demuestra
--------------------------------
- Timers: ``create_timer(periodo, callback)``.
- Reloj del nodo: ``get_clock().now()`` y diferencia de instantes (``Duration``).

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m1_2_ej1_heartbeat_py
    source install/setup.bash
    ros2 run m1_2_ej1_heartbeat_py heartbeat

Documentación oficial
---------------------
- Nodos: https://docs.ros.org/en/rolling/ROS-Framework/About-Nodes.html
"""

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


class Heartbeat(Node):
    """Nodo que emite un «latido» periódico."""

    # Frecuencia pedida por el enunciado. Como constante con nombre se lee mejor
    # que un 0.5 suelto en create_timer.
    RATE_HZ = 2.0

    def __init__(self) -> None:
        super().__init__('heartbeat')
        self.beats_: int = 0
        # Guardamos el instante de arranque con el reloj del nodo. Usar el reloj
        # de ROS (y no time.time()) hace que el nodo funcione igual con tiempo
        # simulado (use_sim_time), algo que verás en la fase 2.
        self.start_time_ = self.get_clock().now()
        # Periodo = 1 / frecuencia. 2 Hz -> 0.5 s.
        self.timer_ = self.create_timer(1.0 / self.RATE_HZ, self.on_timer)

    def on_timer(self) -> None:
        """Cuenta un latido y calcula el tiempo transcurrido (callback del timer)."""
        self.beats_ += 1
        # Restar dos Time da un Duration; nanoseconds es un entero exacto.
        elapsed = (self.get_clock().now() - self.start_time_).nanoseconds / 1e9
        self.get_logger().info(f'latido {self.beats_} (t = {elapsed:.2f} s)')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada declarado en setup.py."""
    try:
        with rclpy.init(args=args):
            node = Heartbeat()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
