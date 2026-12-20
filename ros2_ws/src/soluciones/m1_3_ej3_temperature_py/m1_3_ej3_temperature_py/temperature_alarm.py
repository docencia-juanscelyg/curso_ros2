"""
Alarma de temperatura con histéresis (solución del ejercicio 3 del módulo 1.3, Python).

Qué hace
--------
Se suscribe a ``/temperature`` y publica ``std_msgs/msg/Bool`` en
``/temperature_alarm``. La alarma se ACTIVA al superar 30 °C y solo se
DESACTIVA cuando la temperatura baja de 28 °C. Esa banda de 2 °C (histéresis)
evita que la alarma parpadee cuando la lectura oscila alrededor de un único
umbral.

Conceptos de ROS 2 que demuestra
--------------------------------
- Un nodo que es a la vez suscriptor y publicador (patrón "filtro").
- Estado interno del nodo entre callbacks.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m1_3_ej3_temperature_py
    source install/setup.bash
    ros2 run m1_3_ej3_temperature_py temperature_sensor   # en otra terminal
    ros2 run m1_3_ej3_temperature_py temperature_alarm
    ros2 topic echo /temperature_alarm                    # en otra terminal

Documentación oficial
---------------------
- Topics: https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html
"""

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Temperature
from std_msgs.msg import Bool

ALARM_ON_C = 30.0    # por encima: se activa la alarma
ALARM_OFF_C = 28.0   # por debajo: se desactiva


class TemperatureAlarm(Node):
    """Convierte lecturas de temperatura en un estado de alarma con histéresis."""

    def __init__(self) -> None:
        super().__init__('temperature_alarm')
        self.alarm_active_ = False
        self.publisher_ = self.create_publisher(Bool, '/temperature_alarm', 10)
        self.subscription_ = self.create_subscription(
            Temperature, '/temperature', self.temperature_callback, 10)
        self.get_logger().info(
            f'Alarma: se activa por encima de {ALARM_ON_C} °C y se desactiva por '
            f'debajo de {ALARM_OFF_C} °C')

    def temperature_callback(self, msg: Temperature) -> None:
        """Actualiza el estado de la alarma y lo publica."""
        previous = self.alarm_active_
        # Histéresis: el umbral depende del estado actual.
        if not self.alarm_active_ and msg.temperature > ALARM_ON_C:
            self.alarm_active_ = True
        elif self.alarm_active_ and msg.temperature < ALARM_OFF_C:
            self.alarm_active_ = False

        # Publicamos el estado en cada lectura (no solo en los cambios): así un
        # suscriptor que arranque tarde conoce el estado en, como mucho, 0.5 s.
        out = Bool()
        out.data = self.alarm_active_
        self.publisher_.publish(out)

        # Solo escribimos en el log los cambios, para no saturarlo.
        if self.alarm_active_ != previous:
            if self.alarm_active_:
                self.get_logger().warning(f'ALARMA ACTIVADA: {msg.temperature:.1f} °C')
            else:
                self.get_logger().info(f'Alarma desactivada: {msg.temperature:.1f} °C')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = TemperatureAlarm()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
