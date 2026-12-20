"""
IMU de un microcontrolador, simulada en el PC (módulo 3.9, ejercicio 3, Python).

Qué hace
--------
Hace lo mismo que haría el firmware micro-ROS de una placa con una IMU, pero
como nodo normal de ROS 2, para poder seguir el ejercicio sin hardware:

- Publica ``sensor_msgs/msg/Imu`` en ``/mcu/imu`` a ``rate`` Hz (20 por
  defecto), con QoS *best effort*, como suelen hacer los nodos de micro-ROS.
- Simula una placa que gira sobre su eje Z a ``yaw_rate`` rad/s: velocidad
  angular constante, orientación integrada (cuaternión) y la gravedad en Z.

    [placa simulada] --> /mcu/imu  (best effort, 20 Hz)

Con una placa de verdad, el nodo lo crea el firmware (rclc) y lo publica el
agente de micro-ROS en el grafo; el resto del sistema no nota la diferencia:
mismo topic, mismo tipo y mismo QoS.

Conceptos de ROS 2 que demuestra
--------------------------------
- QoS best effort para datos de sensor de alta frecuencia (micro-ROS lo usa
  porque los enlaces serie y UDP de una placa pierden paquetes).
- ``sensor_msgs/Imu``: orientación + velocidad angular + aceleración lineal,
  cada una con su covarianza.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_9_ej3_mcu_imu_py
    source install/setup.bash
    ros2 run m3_9_ej3_mcu_imu_py mcu_imu
    ros2 topic echo /mcu/imu --qos-reliability best_effort

Documentación oficial
---------------------
- sensor_msgs/Imu: https://docs.ros.org/en/rolling/p/sensor_msgs/msg/Imu.html
- micro-ROS: https://micro.ros.org/
"""

import math

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu

GRAVITY = 9.80665  # m/s²


class McuImu(Node):
    """Publica una IMU simulada como lo haría una placa con micro-ROS."""

    def __init__(self) -> None:
        super().__init__('mcu_imu')

        # --- Parámetros -------------------------------------------------------
        self.declare_parameter('rate', 20.0)
        self.declare_parameter('yaw_rate', 0.2)
        self.declare_parameter('frame_id', 'imu_link')
        self.rate_: float = self.get_parameter('rate').value
        self.yaw_rate_: float = self.get_parameter('yaw_rate').value
        self.frame_id_: str = self.get_parameter('frame_id').value
        self.yaw_ = 0.0
        self.count_ = 0

        # --- Comunicación ----------------------------------------------------
        # qos_profile_sensor_data = best effort + volatile + profundidad 5.
        # ERROR TÍPICO: ``ros2 topic echo /mcu/imu`` sin indicar QoS funciona
        # (echo se adapta), pero un suscriptor propio con QoS reliable no
        # recibe NADA de un publicador best effort (módulo 2.4).
        self.pub_ = self.create_publisher(Imu, '/mcu/imu', qos_profile_sensor_data)
        self.timer_ = self.create_timer(1.0 / self.rate_, self.publish_imu)

        self.get_logger().info(
            f'mcu_imu listo: /mcu/imu a {self.rate_:.0f} Hz (best effort), '
            f'giro de {self.yaw_rate_:.2f} rad/s')

    def publish_imu(self) -> None:
        """Integra el giro y publica una muestra de la IMU."""
        dt = 1.0 / self.rate_
        self.yaw_ = math.remainder(self.yaw_ + self.yaw_rate_ * dt, 2.0 * math.pi)

        msg = Imu()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.frame_id_
        # Cuaternión de un giro de yaw sobre Z: (0, 0, sin(yaw/2), cos(yaw/2)).
        msg.orientation.z = math.sin(self.yaw_ / 2.0)
        msg.orientation.w = math.cos(self.yaw_ / 2.0)
        msg.angular_velocity.z = self.yaw_rate_
        # Un acelerómetro en reposo mide +g hacia arriba (la reacción del suelo).
        msg.linear_acceleration.z = GRAVITY
        # Covarianzas: diagonal pequeña = «confío en esta medida». Un -1 en el
        # primer elemento significaría «este campo no se mide».
        for cov in (msg.orientation_covariance, msg.angular_velocity_covariance,
                    msg.linear_acceleration_covariance):
            cov[0] = cov[4] = cov[8] = 0.01
        self.pub_.publish(msg)

        self.count_ += 1
        if self.count_ % int(self.rate_ * 2) == 0:
            self.get_logger().info(
                f'{self.count_} muestras publicadas, yaw = {self.yaw_:.2f} rad')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = McuImu()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
