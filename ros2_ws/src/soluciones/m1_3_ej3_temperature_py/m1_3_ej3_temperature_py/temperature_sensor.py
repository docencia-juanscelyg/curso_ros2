"""
Sensor de temperatura simulado (solución del ejercicio 3 del módulo 1.3, Python).

Qué hace
--------
Publica ``sensor_msgs/msg/Temperature`` en ``/temperature`` a 2 Hz. La
temperatura sigue una sinusoide entre 16 °C y 34 °C con un periodo de 20 s, de
modo que cruza los umbrales de la alarma en cada ciclo.

Conceptos de ROS 2 que demuestra
--------------------------------
- Publicador de un mensaje estándar con cabecera (stamp + frame_id).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m1_3_ej3_temperature_py
    source install/setup.bash
    ros2 run m1_3_ej3_temperature_py temperature_sensor

Documentación oficial
---------------------
- Topics: https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html
"""

import math

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Temperature

CENTER_C = 25.0      # temperatura media [°C]
AMPLITUDE_C = 9.0    # oscilación [°C] -> rango 16..34 °C
PERIOD_S = 20.0      # periodo de la oscilación [s]


class TemperatureSensor(Node):
    """Simula un termómetro y publica sus lecturas."""

    def __init__(self) -> None:
        super().__init__('temperature_sensor')
        self.publisher_ = self.create_publisher(Temperature, '/temperature', 10)
        self.start_time_ = self.get_clock().now()
        self.timer_ = self.create_timer(0.5, self.timer_callback)
        self.get_logger().info('Publicando sensor_msgs/Temperature en /temperature a 2 Hz')

    def timer_callback(self) -> None:
        """Publica una lectura simulada."""
        now = self.get_clock().now()
        elapsed = (now - self.start_time_).nanoseconds * 1e-9
        msg = Temperature()
        msg.header.stamp = now.to_msg()
        msg.header.frame_id = 'temperature_link'
        msg.temperature = CENTER_C + AMPLITUDE_C * math.sin(2.0 * math.pi * elapsed / PERIOD_S)
        # variance = 0 significa "varianza desconocida" según el .msg.
        msg.variance = 0.0
        self.publisher_.publish(msg)
        self.get_logger().info(f'Temperatura: {msg.temperature:.1f} °C')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = TemperatureSensor()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
