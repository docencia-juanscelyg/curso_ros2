"""
Filtro de seguridad: frena el avance si el lidar ve un obstáculo delante (módulo 2.3, Python).

Qué hace
--------
Se coloca entre quien da las órdenes de velocidad (teleoperación, un planificador)
y el robot:

    teleop --> /cmd_vel_in --> safety_stop --> /cmd_vel --> robot (Gazebo)
                                    ^
                                  /scan

Reenvía cada orden de ``/cmd_vel_in`` a ``/cmd_vel`` (``geometry_msgs/msg/TwistStamped``),
pero anula la velocidad lineal hacia delante si hay un obstáculo a menos de
``stop_distance`` en un sector frontal de ±``sector_half_angle`` o si el lidar lleva
más de ``scan_timeout`` sin publicar. Girar y retroceder siempre está permitido, para
que el robot pueda salir de la situación.

Conceptos de ROS 2 que demuestra
--------------------------------
- Un nodo que es a la vez suscriptor (dos topics) y publicador: un *filtro*.
- QoS de sensores (``qos_profile_sensor_data``, best effort) para el lidar.
- ``use_sim_time``: con Gazebo, el reloj del nodo es el ``/clock`` de la simulación.
- Logs con limitación de frecuencia (``throttle_duration_sec``).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m2_3_gazebo_py
    source install/setup.bash
    ros2 launch m2_3_gazebo_py safety_sim.launch.py           # Gazebo + safety_stop
    # En otra terminal:
    ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -p stamped:=true -r cmd_vel:=cmd_vel_in

Documentación oficial
---------------------
- Gazebo y ROS 2 (ros_gz_bridge):
  https://gazebosim.org/docs/latest/ros2_integration/
- Calidad de servicio (QoS):
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html
"""  # noqa: E501

import math
from typing import Sequence

from geometry_msgs.msg import TwistStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan


def front_min_distance(
        ranges: Sequence[float], angle_min: float, angle_increment: float,
        range_min: float, range_max: float, half_angle: float) -> float:
    """
    Devuelve la distancia mínima válida dentro del sector ±half_angle.

    Es una función pura (no usa ROS): así se puede probar con tests unitarios
    (módulo 2.8). Devuelve ``math.inf`` si no hay ninguna lectura válida.
    """
    best = math.inf
    for i, r in enumerate(ranges):
        # Ángulo del haz i. En laser_link, 0 rad es hacia delante (REP 103).
        angle = angle_min + i * angle_increment
        # Normalizamos a [-pi, pi] por si el escaneo no empieza en -pi.
        angle = math.atan2(math.sin(angle), math.cos(angle))
        if abs(angle) > half_angle:
            continue
        # ERROR TÍPICO: no filtrar las lecturas inválidas. Un lidar marca «sin
        # eco» con inf (o con un valor fuera de [range_min, range_max]) y algunos
        # drivers con NaN; si se toma el mínimo sin filtrar, NaN lo contamina todo.
        if not math.isfinite(r) or r < range_min or r > range_max:
            continue
        best = min(best, r)
    return best


class SafetyStop(Node):
    """Reenvía /cmd_vel_in a /cmd_vel y bloquea el avance ante obstáculos."""

    def __init__(self) -> None:
        super().__init__('safety_stop')

        # --- Parámetros ----------------------------------------------------
        # Distancia de frenado [m], semiancho del sector frontal [rad] y tiempo
        # máximo sin datos del lidar [s]. Todo en unidades SI (REP 103).
        self.declare_parameter('stop_distance', 0.5)
        self.declare_parameter('sector_half_angle', 0.35)
        self.declare_parameter('scan_timeout', 0.5)
        self.stop_distance_: float = self.get_parameter('stop_distance').value
        self.half_angle_: float = self.get_parameter('sector_half_angle').value
        self.scan_timeout_: float = self.get_parameter('scan_timeout').value

        # --- Estado ----------------------------------------------------------
        self.front_distance_: float = math.inf
        self.last_scan_time_: Time | None = None
        self.last_cmd_: TwistStamped | None = None
        self.forwarded_linear_: float = 0.0

        # --- Comunicación ---------------------------------------------------
        # Lidar: perfil de sensores (best effort, profundidad 5). Si un mensaje se
        # pierde, no tiene sentido reenviarlo: llegará otro más reciente en 0.1 s.
        # Un suscriptor best effort es compatible con un publicador reliable (el
        # puente de Gazebo publica reliable), pero no al revés (módulo 2.4).
        self.scan_sub_ = self.create_subscription(
            LaserScan, '/scan', self.scan_callback, qos_profile_sensor_data)
        # Órdenes de velocidad: QoS por defecto (reliable, profundidad 10). Una
        # orden perdida sí importa, por eso no usamos best effort aquí.
        self.cmd_sub_ = self.create_subscription(
            TwistStamped, '/cmd_vel_in', self.cmd_callback, 10)
        self.cmd_pub_ = self.create_publisher(TwistStamped, '/cmd_vel', 10)

        self.get_logger().info(
            f'safety_stop listo: frenará si hay un obstáculo a menos de '
            f'{self.stop_distance_:.2f} m en ±{math.degrees(self.half_angle_):.0f}° '
            f'(/cmd_vel_in -> /cmd_vel)')

    # ------------------------------------------------------------------------
    def scan_callback(self, msg: LaserScan) -> None:
        """Actualiza la distancia frontal y, si hace falta, frena al momento."""
        self.front_distance_ = front_min_distance(
            msg.ranges, msg.angle_min, msg.angle_increment,
            msg.range_min, msg.range_max, self.half_angle_)
        # Guardamos CUÁNDO llegó (reloj del nodo: con use_sim_time, el de Gazebo).
        self.last_scan_time_ = self.get_clock().now()

        # ERROR TÍPICO: filtrar solo cuando llega una orden nueva. teleop_twist_keyboard
        # publica una orden por pulsación y el DiffDrive de Gazebo mantiene la última
        # recibida: si el obstáculo aparece después, nadie volvería a filtrar y el
        # robot chocaría. Por eso también reaccionamos a cada scan.
        if self.forwarded_linear_ > 0.0 and self.last_cmd_ is not None \
                and self.blocking_reason() is not None:
            self.filter_and_publish(self.last_cmd_)

    def cmd_callback(self, msg: TwistStamped) -> None:
        """Recibe una orden, la filtra y la reenvía."""
        self.last_cmd_ = msg
        self.filter_and_publish(msg)

    # ------------------------------------------------------------------------
    def blocking_reason(self) -> str | None:
        """Devuelve por qué hay que bloquear el avance, o None si es seguro."""
        if self.last_scan_time_ is None:
            return 'todavía no ha llegado ningún scan'
        age = (self.get_clock().now() - self.last_scan_time_).nanoseconds * 1e-9
        if age > self.scan_timeout_:
            return f'el último scan tiene {age:.1f} s'
        if self.front_distance_ < self.stop_distance_:
            return f'obstáculo a {self.front_distance_:.2f} m'
        return None

    def filter_and_publish(self, cmd: TwistStamped) -> None:
        """Copia la orden, anula el avance si no es seguro y la publica."""
        out = TwistStamped()
        out.header = cmd.header
        if out.header.stamp.sec == 0 and out.header.stamp.nanosec == 0:
            # teleop_twist_keyboard deja el stamp a 0: ponemos el nuestro.
            out.header.stamp = self.get_clock().now().to_msg()
        out.twist = cmd.twist

        reason = self.blocking_reason()
        if reason is not None and out.twist.linear.x > 0.0:
            out.twist.linear.x = 0.0
            # throttle_duration_sec: como mucho un aviso cada 2 s, aunque
            # lleguen 10 scans por segundo. Sin él, la terminal se inunda.
            self.get_logger().warning(
                f'Avance bloqueado: {reason}', throttle_duration_sec=2.0)

        self.cmd_pub_.publish(out)
        self.forwarded_linear_ = out.twist.linear.x


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = SafetyStop()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
