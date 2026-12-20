"""
Guardián de colisiones del proyecto P2 (nodo gestionado, versión Python).

Qué hace
    Se interpone entre la teleoperación y el robot: recibe las órdenes en
    /cmd_vel_in, mira el láser (/scan) y publica en /cmd_vel una velocidad
    segura (frena al acercarse a un obstáculo y se detiene a stop_distance).
    Si deja de recibir órdenes durante cmd_timeout segundos, publica velocidad
    cero (hombre muerto): un teclado que se cuelga no deja el robot en marcha.

Conceptos de ROS 2 que demuestra
    - Nodo gestionado (lifecycle, módulo 2.6): no mueve el robot hasta que
      alguien lo activa; al desactivarlo publica una parada.
    - QoS de sensores para /scan (módulo 2.4) y TwistStamped en /cmd_vel.
    - Parámetros con descriptor y tiempo simulado (use_sim_time, módulo 2.3).
    - Lógica pura separada del nodo para probarla con tests (módulo 2.8).

Cómo compilar y ejecutar
    colcon build --symlink-install --packages-select p2_diff_robot_py
    ros2 launch p2_diff_robot_py p2.launch.py        # lo configura y activa solo
    ros2 lifecycle get /collision_guard              # estado actual

Documentación:
    https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html
"""

import math

from geometry_msgs.msg import TwistStamped
from p2_diff_robot_py.guard_logic import GuardLimits, limit_command, min_range_in_sector
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.lifecycle import LifecycleNode, LifecyclePublisher, LifecycleState
from rclpy.lifecycle import TransitionCallbackReturn
from rclpy.qos import qos_profile_sensor_data
from rclpy.subscription import Subscription
from rclpy.timer import Timer
from sensor_msgs.msg import LaserScan


class CollisionGuard(LifecycleNode):
    """Filtra /cmd_vel_in con el láser y publica /cmd_vel."""

    def __init__(self) -> None:
        super().__init__('collision_guard')
        # Los parámetros se declaran en el constructor (estado unconfigured)
        # para que se puedan consultar y fijar desde el launch; se LEEN en
        # on_configure, que es cuando el nodo se prepara para trabajar.
        self.declare_parameter('stop_distance', 0.45)
        self.declare_parameter('slow_distance', 1.0)
        self.declare_parameter('sector_half_angle_deg', 30.0)
        self.declare_parameter('max_linear', 0.5)
        self.declare_parameter('max_angular', 1.5)
        self.declare_parameter('cmd_timeout', 0.5)
        self.declare_parameter('rate_hz', 20.0)

        self.limits_ = GuardLimits()
        self.front_distance_ = math.inf
        self.last_cmd_: TwistStamped | None = None
        self.last_cmd_time_ = self.get_clock().now()
        self.cmd_timeout_ = 0.5
        self.rate_hz_ = 20.0
        self.was_limiting_ = False
        # Se crean en on_configure/on_activate: hasta entonces valen None.
        self.publisher_: LifecyclePublisher[TwistStamped] | None = None
        self.timer_: Timer | None = None
        self.scan_sub_: Subscription[LaserScan] | None = None
        self.cmd_sub_: Subscription[TwistStamped] | None = None

    # ------------------------------------------------------------------
    # Transiciones del ciclo de vida
    # ------------------------------------------------------------------
    def on_configure(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Lee los parámetros y crea publicador y suscripciones."""
        p = self.get_parameter
        self.limits_ = GuardLimits(
            stop_distance=p('stop_distance').value,
            slow_distance=p('slow_distance').value,
            sector_half_angle=math.radians(p('sector_half_angle_deg').value),
            max_linear=p('max_linear').value,
            max_angular=p('max_angular').value,
        )
        # Validar en on_configure permite rechazar la transición (FAILURE): el
        # nodo vuelve a unconfigured en lugar de arrancar mal configurado.
        if self.limits_.slow_distance <= self.limits_.stop_distance:
            self.get_logger().error('slow_distance debe ser mayor que stop_distance')
            return TransitionCallbackReturn.FAILURE
        self.cmd_timeout_ = p('cmd_timeout').value
        self.rate_hz_ = p('rate_hz').value

        # Publicador gestionado: solo publica de verdad cuando el nodo está activo.
        self.publisher_ = self.create_lifecycle_publisher(TwistStamped, 'cmd_vel', 10)
        # El láser llega con QoS de sensores (best effort): un suscriptor
        # reliable no sería compatible con un publicador best effort.
        self.scan_sub_ = self.create_subscription(
            LaserScan, 'scan', self.on_scan, qos_profile_sensor_data)
        self.cmd_sub_ = self.create_subscription(
            TwistStamped, 'cmd_vel_in', self.on_cmd, 10)
        self.get_logger().info(
            f'Configurado: parada a {self.limits_.stop_distance:.2f} m, frenado desde '
            f'{self.limits_.slow_distance:.2f} m, sector ±'
            f'{math.degrees(self.limits_.sector_half_angle):.0f}°')
        return TransitionCallbackReturn.SUCCESS

    def on_activate(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Empieza a publicar a rate_hz."""
        # La clase base activa los publicadores gestionados: hay que llamarla.
        # ERROR TÍPICO: olvidar super().on_activate(); el publicador sigue
        # inactivo y todo lo que se publica se descarta sin ningún aviso.
        super().on_activate(state)
        self.timer_ = self.create_timer(1.0 / self.rate_hz_, self.on_timer)
        self.get_logger().info('Activo: filtrando /cmd_vel_in -> /cmd_vel')
        return TransitionCallbackReturn.SUCCESS

    def on_deactivate(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Detiene el robot y deja de publicar."""
        self.publish_stop()
        if self.timer_ is not None:
            self.destroy_timer(self.timer_)
            self.timer_ = None
        super().on_deactivate(state)
        self.get_logger().info('Inactivo: robot detenido')
        return TransitionCallbackReturn.SUCCESS

    def on_cleanup(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Libera publicador y suscripciones (vuelta a unconfigured)."""
        self.release()
        return TransitionCallbackReturn.SUCCESS

    def on_shutdown(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Libera todo antes de terminar."""
        self.release()
        return TransitionCallbackReturn.SUCCESS

    def release(self) -> None:
        """Destruye las entidades creadas en on_configure."""
        if self.timer_ is not None:
            self.destroy_timer(self.timer_)
            self.timer_ = None
        if self.scan_sub_ is not None:
            self.destroy_subscription(self.scan_sub_)
            self.scan_sub_ = None
        if self.cmd_sub_ is not None:
            self.destroy_subscription(self.cmd_sub_)
            self.cmd_sub_ = None
        if self.publisher_ is not None:
            self.destroy_lifecycle_publisher(self.publisher_)
            self.publisher_ = None

    # ------------------------------------------------------------------
    # Callbacks
    # ------------------------------------------------------------------
    def on_scan(self, msg: LaserScan) -> None:
        """Guarda la distancia mínima del sector frontal."""
        self.front_distance_ = min_range_in_sector(
            msg.ranges, msg.angle_min, msg.angle_increment, msg.range_min, msg.range_max,
            self.limits_.sector_half_angle)

    def on_cmd(self, msg: TwistStamped) -> None:
        """Guarda la última orden y cuándo llegó."""
        self.last_cmd_ = msg
        self.last_cmd_time_ = self.get_clock().now()

    def on_timer(self) -> None:
        """Publica la velocidad segura (o cero si la orden es demasiado vieja)."""
        age = (self.get_clock().now() - self.last_cmd_time_).nanoseconds * 1e-9
        if self.last_cmd_ is None or age > self.cmd_timeout_:
            self.publish_stop()
            return
        wanted_v = self.last_cmd_.twist.linear.x
        v, w = limit_command(wanted_v, self.last_cmd_.twist.angular.z,
                             self.front_distance_, self.limits_)
        limiting = wanted_v > 0.0 and v < min(wanted_v, self.limits_.max_linear)
        if limiting and not self.was_limiting_:
            self.get_logger().warning(
                f'Obstáculo a {self.front_distance_:.2f} m: velocidad limitada a {v:.2f} m/s')
        elif not limiting and self.was_limiting_:
            self.get_logger().info('Camino libre: velocidad sin limitar')
        self.was_limiting_ = limiting
        self.publish(v, w)

    def publish(self, linear: float, angular: float) -> None:
        """Publica un TwistStamped con el reloj del nodo (simulado o real)."""
        if self.publisher_ is None:
            return
        out = TwistStamped()
        out.header.stamp = self.get_clock().now().to_msg()
        out.header.frame_id = 'base_footprint'
        out.twist.linear.x = linear
        out.twist.angular.z = angular
        self.publisher_.publish(out)

    def publish_stop(self) -> None:
        """Publica velocidad cero."""
        self.publish(0.0, 0.0)


def main(args: list[str] | None = None) -> None:
    """Crea el nodo gestionado y lo hace girar."""
    try:
        with rclpy.init(args=args):
            node = CollisionGuard()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
