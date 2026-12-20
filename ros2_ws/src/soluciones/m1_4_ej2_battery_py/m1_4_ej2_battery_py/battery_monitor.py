"""
Monitor de batería con un mensaje propio (solución del ejercicio 2 del módulo 1.4, Python).

Qué hace
--------
Publica ``soluciones_interfaces/msg/BatteryStatus`` en ``/battery_status`` a
1 Hz. Simula una batería que se descarga un 2 % por segundo desde el 25 %;
al llegar a 0 % se conecta al cargador y se carga un 5 % por segundo hasta el
100 %, y vuelta a empezar. La salud (``health``) se calcula con las constantes
del mensaje: LOW por debajo del 20 % y CRITICAL por debajo del 5 %.

Conceptos de ROS 2 que demuestra
--------------------------------
- Usar un .msg propio con constantes, booleanos, floats y cabecera.
- ``ros2 interface show`` y ``ros2 topic echo`` con tipos propios.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-up-to m1_4_ej2_battery_py
    source install/setup.bash
    ros2 run m1_4_ej2_battery_py battery_monitor
    ros2 topic echo /battery_status          # en otra terminal

Documentación oficial
---------------------
- Interfaces propias:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Custom-ROS2-Interfaces.html
"""  # noqa: E501

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from soluciones_interfaces.msg import BatteryStatus

DISCHARGE_RATE = 2.0     # [%/s]
CHARGE_RATE = 5.0        # [%/s]
INITIAL_PERCENTAGE = 25.0
EMPTY_VOLTAGE = 10.5     # batería 3S de ion-litio vacía [V]
FULL_VOLTAGE = 12.6      # batería 3S de ion-litio llena [V]


def health_for(percentage: float) -> int:
    """Devuelve la constante HEALTH_* que corresponde a un porcentaje."""
    if percentage < 5.0:
        return BatteryStatus.HEALTH_CRITICAL
    if percentage < 20.0:
        return BatteryStatus.HEALTH_LOW
    return BatteryStatus.HEALTH_GOOD


HEALTH_NAMES = {
    BatteryStatus.HEALTH_GOOD: 'GOOD',
    BatteryStatus.HEALTH_LOW: 'LOW',
    BatteryStatus.HEALTH_CRITICAL: 'CRITICAL',
}


class BatteryMonitor(Node):
    """Simula una batería y publica su estado."""

    def __init__(self) -> None:
        super().__init__('battery_monitor')
        self.percentage_ = INITIAL_PERCENTAGE
        self.is_charging_ = False
        self.publisher_ = self.create_publisher(BatteryStatus, '/battery_status', 10)
        self.timer_ = self.create_timer(1.0, self.timer_callback)
        self.get_logger().info(
            'Publicando soluciones_interfaces/msg/BatteryStatus en /battery_status')

    def timer_callback(self) -> None:
        """Actualiza la simulación un segundo y publica el estado."""
        if self.is_charging_:
            self.percentage_ = min(100.0, self.percentage_ + CHARGE_RATE)
            if self.percentage_ >= 100.0:
                self.is_charging_ = False
        else:
            self.percentage_ = max(0.0, self.percentage_ - DISCHARGE_RATE)
            if self.percentage_ <= 0.0:
                self.is_charging_ = True

        msg = BatteryStatus()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'battery'
        msg.percentage = self.percentage_
        msg.voltage = EMPTY_VOLTAGE + (FULL_VOLTAGE - EMPTY_VOLTAGE) * self.percentage_ / 100.0
        msg.is_charging = self.is_charging_
        msg.health = health_for(self.percentage_)
        self.publisher_.publish(msg)
        self.get_logger().info(
            f'{msg.percentage:5.1f} % | {msg.voltage:.2f} V | '
            f'{"cargando" if msg.is_charging else "descargando"} | {HEALTH_NAMES[msg.health]}')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = BatteryMonitor()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
