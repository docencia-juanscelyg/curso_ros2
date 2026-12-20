"""
Difunde el árbol TF de un robot simulado (módulo 2.1, versión Python).

Qué hace
--------
Crea el nodo ``frame_broadcaster``, que publica dos transformaciones:

- **Estática** ``base_link -> laser_link``: dónde está montado el láser en el
  robot. No cambia nunca, así que se publica una sola vez en ``/tf_static``.
- **Dinámica** ``odom -> base_link``: dónde está el robot respecto al punto
  de partida. Aquí el robot recorre un círculo, así que se publica en ``/tf``
  periódicamente (``rate_hz`` veces por segundo).

Parámetros
----------
- ``radius`` (double, 1.0): radio del círculo [m].
- ``angular_speed`` (double, 0.5): velocidad angular sobre el círculo [rad/s].
- ``rate_hz`` (double, 20.0): frecuencia de publicación de odom -> base_link.
- ``publish_laser_tf`` (bool, true): publicar la TF estática del láser.
  El ejercicio 1 la desactiva para publicarla con ``static_transform_publisher``.
- ``laser_x``, ``laser_z`` (double, 0.12 y 0.115): posición del láser en base_link [m].

Conceptos de ROS 2 que demuestra
--------------------------------
- ``StaticTransformBroadcaster`` frente a ``TransformBroadcaster``.
- Mensaje ``geometry_msgs/msg/TransformStamped``: header (stamp + frame padre),
  ``child_frame_id``, traslación y rotación (cuaternión).
- Convenciones de frames de REP 105 (``odom``, ``base_link``) y de REP 103
  (X adelante, Y izquierda, Z arriba; ángulos en radianes).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m2_1_tf2_py
    source install/setup.bash
    ros2 run m2_1_tf2_py frame_broadcaster
    ros2 run tf2_ros tf2_echo odom laser_link          # en otra terminal

Documentación oficial
---------------------
- Broadcaster estático:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Static-Broadcaster-Py.html
- Broadcaster dinámico:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Broadcaster-Py.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import math

from geometry_msgs.msg import TransformStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
# Los broadcasters se encargan de crear el publicador con el QoS correcto:
# /tf es volátil y /tf_static es "transient local" (el último mensaje queda
# guardado para los nodos que lleguen tarde).
from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster


def yaw_to_quaternion(yaw: float) -> tuple[float, float, float, float]:
    """Convierte un giro alrededor de Z (yaw, en radianes) en cuaternión (x, y, z, w)."""
    # Un cuaternión que gira un ángulo a alrededor del eje Z es
    # (0, 0, sin(a/2), cos(a/2)). Para giros en los tres ejes usa
    # tf_transformations o, en C++, tf2::Quaternion::setRPY.
    # ERROR TÍPICO: escribir el ángulo directamente en orientation.z. Un
    # cuaternión no es un ángulo: el resultado es una rotación sin sentido.
    return (0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0))


class FrameBroadcaster(Node):
    """Publica odom -> base_link (dinámica) y base_link -> laser_link (estática)."""

    def __init__(self) -> None:
        super().__init__('frame_broadcaster')

        # --- Parámetros ----------------------------------------------------------
        self.radius_: float = self.declare_parameter('radius', 1.0).value
        self.angular_speed_: float = self.declare_parameter('angular_speed', 0.5).value
        rate_hz: float = self.declare_parameter('rate_hz', 20.0).value
        publish_laser_tf: bool = self.declare_parameter('publish_laser_tf', True).value
        laser_x: float = self.declare_parameter('laser_x', 0.12).value
        laser_z: float = self.declare_parameter('laser_z', 0.115).value

        # --- TF estática: base_link -> laser_link ---------------------------------
        # Se envía UNA vez: el StaticTransformBroadcaster publica en /tf_static
        # con durabilidad transient local, así que un nodo que arranque dentro de
        # una hora también la recibirá.
        # ERROR TÍPICO: publicar una TF estática con TransformBroadcaster en un
        # timer. Funciona, pero llena /tf de mensajes repetidos y, si el nodo se
        # para, la TF caduca y los demás nodos dejan de poder transformar.
        self.static_broadcaster_ = StaticTransformBroadcaster(self)
        if publish_laser_tf:
            laser = TransformStamped()
            laser.header.stamp = self.get_clock().now().to_msg()
            laser.header.frame_id = 'base_link'      # frame padre
            laser.child_frame_id = 'laser_link'      # frame hijo
            laser.transform.translation.x = laser_x
            laser.transform.translation.z = laser_z
            laser.transform.rotation.w = 1.0         # sin giro (cuaternión unidad)
            self.static_broadcaster_.sendTransform(laser)
            self.get_logger().info(
                f'TF estática base_link -> laser_link publicada '
                f'(x={laser_x:.3f}, z={laser_z:.3f})')

        # --- TF dinámica: odom -> base_link ---------------------------------------
        self.broadcaster_ = TransformBroadcaster(self)
        self.start_time_: Time = self.get_clock().now()
        self.timer_ = self.create_timer(1.0 / rate_hz, self.timer_callback)
        self.get_logger().info(
            f'Publicando odom -> base_link: círculo de radio {self.radius_:.2f} m '
            f'a {self.angular_speed_:.2f} rad/s ({rate_hz:.1f} Hz)')

    def timer_callback(self) -> None:
        """Calcula la pose actual del robot sobre el círculo y la difunde."""
        now = self.get_clock().now()
        elapsed = (now - self.start_time_).nanoseconds * 1e-9
        theta = self.angular_speed_ * elapsed

        t = TransformStamped()
        # El stamp dice EN QUÉ INSTANTE es válida esta transformación. Los
        # listeners interpolan entre las TF recibidas usando este tiempo.
        # ERROR TÍPICO: dejar el stamp a cero. tf2 interpreta "tiempo 0" como
        # "la más reciente" solo al CONSULTAR; al publicar, un stamp 0 hace que
        # la TF parezca antiquísima y los listeners la descartan.
        t.header.stamp = now.to_msg()
        t.header.frame_id = 'odom'
        t.child_frame_id = 'base_link'
        t.transform.translation.x = self.radius_ * math.cos(theta)
        t.transform.translation.y = self.radius_ * math.sin(theta)
        # El robot mira en la dirección del movimiento: tangente al círculo.
        qx, qy, qz, qw = yaw_to_quaternion(theta + math.pi / 2.0)
        t.transform.rotation.x = qx
        t.transform.rotation.y = qy
        t.transform.rotation.z = qz
        t.transform.rotation.w = qw
        self.broadcaster_.sendTransform(t)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada declarado en setup.py."""
    try:
        with rclpy.init(args=args):
            node = FrameBroadcaster()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
