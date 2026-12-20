"""
Seguidor del obstáculo más cercano del proyecto P2 (versión Python).

Qué hace
    Busca en cada /scan la lectura válida más cercana (en todo el giro), la
    convierte en un punto del frame del láser (laser_link) y la transforma al
    frame fijo (odom por defecto) con TF2. Publica el punto en
    /nearest_obstacle (PointStamped) y una esfera en /nearest_obstacle_marker
    para verla en RViz. Así se ve la diferencia entre "dónde lo ve el robot" y
    "dónde está en el mundo".

Conceptos de ROS 2 que demuestra
    - TF2 (módulo 2.1): Buffer, TransformListener y tf2_geometry_msgs.
    - Transformar en el instante del dato (el sello del scan) y qué hacer si
      la transformación aún no ha llegado (ExtrapolationException).
    - visualization_msgs/Marker para depurar en RViz.

Cómo compilar y ejecutar
    colcon build --symlink-install --packages-select p2_diff_robot_py
    ros2 launch p2_diff_robot_py p2.launch.py
    ros2 topic echo /nearest_obstacle

Documentación:
    https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Listener-Py.html
"""

import math

from geometry_msgs.msg import PointStamped
import rclpy
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
import tf2_geometry_msgs  # noqa: F401  (registra PointStamped en tf2)
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker


class ObstacleTracker(Node):
    """Publica el obstáculo más cercano en el frame fijo."""

    def __init__(self) -> None:
        super().__init__('obstacle_tracker')
        self.target_frame_: str = self.declare_parameter('target_frame', 'odom').value

        # El Buffer guarda las transformaciones recibidas (10 s por defecto) y
        # el TransformListener lo rellena suscribiéndose a /tf y /tf_static.
        # El listener crea su suscripción a /tf en un callback group reentrante:
        # con un MultiThreadedExecutor (ver main) puede recibir /tf en otro hilo
        # mientras on_scan ESPERA una transformación (módulo 2.5).
        # ERROR TÍPICO: crear el Buffer dentro del callback; empieza vacío cada
        # vez y ninguna transformación está disponible nunca.
        self.tf_buffer_ = Buffer()
        self.tf_listener_ = TransformListener(self.tf_buffer_, self)
        self.tf_timeout_ = Duration(seconds=self.declare_parameter('tf_timeout', 0.1).value)

        self.point_pub_ = self.create_publisher(PointStamped, 'nearest_obstacle', 10)
        self.marker_pub_ = self.create_publisher(Marker, 'nearest_obstacle_marker', 10)
        self.scan_sub_ = self.create_subscription(
            LaserScan, 'scan', self.on_scan, qos_profile_sensor_data)
        self.fallbacks_ = 0
        self.get_logger().info(f'Siguiendo el obstáculo más cercano en {self.target_frame_}')

    def on_scan(self, scan: LaserScan) -> None:
        """Encuentra la lectura más cercana y la publica en el frame fijo."""
        best_i, best_r = -1, math.inf
        for i, r in enumerate(scan.ranges):
            if math.isfinite(r) and scan.range_min <= r <= scan.range_max and r < best_r:
                best_i, best_r = i, r
        if best_i < 0:
            return  # nada a la vista

        # Coordenadas polares -> cartesianas en el frame del láser.
        angle = scan.angle_min + best_i * scan.angle_increment
        local = PointStamped()
        local.header = scan.header
        local.point.x = best_r * math.cos(angle)
        local.point.y = best_r * math.sin(angle)

        # Transformar en el instante del scan es lo correcto: el robot se mueve
        # y la TF de "ahora" no es la del momento en que se midió el punto.
        # Pero cuando llega el scan, la TF odom -> base_footprint de ese
        # instante casi nunca ha llegado aún (se publica a 30 Hz): tf2 no
        # extrapola hacia el futuro y lanza ExtrapolationException. Por eso se
        # espera hasta tf_timeout. Si aun así no llega, se usa la más reciente
        # (Time() = "la última") y se cuenta como aproximación.
        # ERROR TÍPICO: esperar con timeout usando rclpy.spin (un solo hilo); el
        # callback de /tf no se ejecuta mientras on_scan espera, así que la
        # espera siempre agota el timeout. Hace falta un executor multihilo.
        try:
            world = self.tf_buffer_.transform(local, self.target_frame_, timeout=self.tf_timeout_)
        except TransformException:
            try:
                # Copia con cabecera NUEVA: los mensajes se pasan por referencia.
                # ERROR TÍPICO: reutilizar local.header (que es scan.header) y
                # cambiarle el sello; se machaca también el del scan original.
                local_latest = PointStamped()
                local_latest.header.frame_id = local.header.frame_id
                local_latest.header.stamp = Time().to_msg()
                local_latest.point = local.point
                world = self.tf_buffer_.transform(
                    local_latest, self.target_frame_, timeout=Duration(seconds=0.0))
                self.fallbacks_ += 1
            except TransformException as ex:
                self.get_logger().warning(
                    f'Sin TF {scan.header.frame_id} -> {self.target_frame_}: {ex}',
                    throttle_duration_sec=2.0)
                return
        world.header.stamp = scan.header.stamp
        self.point_pub_.publish(world)
        self.marker_pub_.publish(self.make_marker(world))
        self.get_logger().info(
            f'Obstáculo a {best_r:.2f} m ({math.degrees(angle):+.0f}°) -> '
            f'{self.target_frame_} ({world.point.x:.2f}, {world.point.y:.2f}); '
            f'aproximaciones con la TF más reciente: {self.fallbacks_}',
            throttle_duration_sec=2.0)

    def make_marker(self, point: PointStamped) -> Marker:
        """Esfera roja en la posición del obstáculo."""
        marker = Marker()
        marker.header = point.header
        marker.ns = 'nearest_obstacle'
        marker.id = 0
        marker.type = Marker.SPHERE
        marker.action = Marker.ADD
        marker.pose.position = point.point
        marker.pose.orientation.w = 1.0
        marker.scale.x = marker.scale.y = marker.scale.z = 0.15
        marker.color.r, marker.color.g, marker.color.b, marker.color.a = 0.9, 0.1, 0.1, 0.9
        return marker


def main(args: list[str] | None = None) -> None:
    """Crea el nodo y lo hace girar con varios hilos."""
    try:
        with rclpy.init(args=args):
            node = ObstacleTracker()
            # Varios hilos: uno puede estar esperando una TF en on_scan mientras
            # otro procesa los mensajes de /tf que la traen.
            executor = MultiThreadedExecutor()
            executor.add_node(node)
            try:
                executor.spin()
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
