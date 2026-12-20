"""
Vigila el mapa y la calidad de la localización (módulo 3.1, Python).

Qué hace
--------
- Se suscribe a ``/map`` (``nav_msgs/msg/OccupancyGrid``) y calcula qué
  porcentaje del mapa es conocido (libre u ocupado) y cuánto es desconocido.
  Sirve tanto con slam_toolbox (el mapa crece mientras el robot explora) como
  con map_server (mapa fijo).
- Se suscribe a ``/amcl_pose`` (``geometry_msgs/msg/PoseWithCovarianceStamped``),
  extrae las desviaciones típicas σx, σy y σyaw de la matriz de covarianza y
  decide si el robot está «localizado» (todas por debajo de sus umbrales).
- Cada ``report_period`` segundos escribe un informe en el log y publica
  ``/localized`` (``std_msgs/msg/Bool``) para que otros nodos lo usen.
- Opcional (``publish_initial_pose:=true``): publica una vez la pose inicial
  en ``/initialpose``, como hace el botón «2D Pose Estimate» de RViz.

Conceptos de ROS 2 que demuestra
--------------------------------
- Mapas de ocupación (``OccupancyGrid``): -1 desconocido, 0 libre, 100 ocupado.
- QoS TRANSIENT_LOCAL para recibir el último mapa y la última pose aunque el
  nodo arranque después de que se publicaran (módulo 2.4).
- Covarianza de una pose estimada (filtro de partículas de AMCL).
- Comprobar que hay suscriptores antes de publicar un mensaje único.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_1_slam_py
    source install/setup.bash
    ros2 launch curso_navigation localization.launch.py   # en otra terminal
    ros2 run m3_1_slam_py localization_monitor --ros-args -p use_sim_time:=true

Documentación oficial
---------------------
- AMCL: https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/others/configuring_amcl/
- slam_toolbox: https://github.com/SteveMacenski/slam_toolbox
- QoS:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html
"""  # noqa: E501

from collections.abc import Sequence
import math

from geometry_msgs.msg import PoseWithCovarianceStamped
from nav_msgs.msg import OccupancyGrid
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool

UNKNOWN = -1
# Por debajo de 1 mm, una σ de AMCL significa «sin estimar» (ver report()).
MIN_SIGMA = 1e-3


def map_stats(cells: Sequence[int]) -> tuple[float, float, float]:
    """
    Devuelve (% conocido, % libre, % ocupado) de las celdas de un OccupancyGrid.

    Una celda es «ocupada» si su valor es >= 65 (el umbral occupied_thresh
    del mapa), libre si está entre 0 y 64 y desconocida si vale -1.
    """
    total = len(cells)
    if total == 0:
        return 0.0, 0.0, 0.0
    unknown = sum(1 for c in cells if c == UNKNOWN)
    occupied = sum(1 for c in cells if c >= 65)
    free = total - unknown - occupied
    return (100.0 * (total - unknown) / total, 100.0 * free / total,
            100.0 * occupied / total)


def sigmas_from_covariance(cov: Sequence[float]) -> tuple[float, float, float]:
    """
    Extrae (σx, σy, σyaw) de la covarianza 6x6 de un PoseWithCovariance.

    La matriz se guarda por filas en 36 números (x, y, z, rot x, rot y, rot z):
    la varianza de x está en [0], la de y en [7] y la de yaw en [35].
    """
    return (math.sqrt(max(cov[0], 0.0)), math.sqrt(max(cov[7], 0.0)),
            math.sqrt(max(cov[35], 0.0)))


def yaw_to_quaternion(yaw: float) -> tuple[float, float]:
    """Devuelve (z, w) del cuaternión de un giro yaw alrededor de Z."""
    return math.sin(yaw / 2.0), math.cos(yaw / 2.0)


class LocalizationMonitor(Node):
    """Informa del % de mapa conocido y de la incertidumbre de AMCL."""

    def __init__(self) -> None:
        super().__init__('localization_monitor')

        # --- Parámetros ------------------------------------------------------
        # Umbrales de «localizado». Medido en curso_world con amcl.yaml (alphas
        # 0.2, los de Nav2): tras converger, σ oscila entre 0.1 y 0.3 m y
        # entre 0.1 y 0.3 rad mientras el robot navega. Son orientativos: mide
        # σ en tu robot antes de fijarlos.
        self.declare_parameter('sigma_xy_threshold', 0.3)
        self.declare_parameter('sigma_yaw_threshold', 0.3)
        self.declare_parameter('report_period', 2.0)
        self.declare_parameter('publish_initial_pose', False)
        self.declare_parameter('initial_x', -3.0)
        self.declare_parameter('initial_y', 0.0)
        self.declare_parameter('initial_yaw', 0.0)
        self.sigma_xy_threshold: float = self.get_parameter('sigma_xy_threshold').value
        self.sigma_yaw_threshold: float = self.get_parameter('sigma_yaw_threshold').value
        report_period: float = self.get_parameter('report_period').value

        # --- Estado --------------------------------------------------------
        self.map_percentages: tuple[float, float, float] | None = None
        self.map_size = ''
        self.sigmas: tuple[float, float, float] | None = None
        self.pose_xy = (0.0, 0.0)

        # --- QoS ----------------------------------------------------------
        # /map (map_server y slam_toolbox) y /amcl_pose (AMCL) se publican con
        # RELIABLE + TRANSIENT_LOCAL: el último mensaje queda «guardado».
        # Pidiendo lo mismo recibimos el mapa y la última pose aunque este nodo
        # arranque más tarde, o aunque el robot esté quieto (AMCL solo publica
        # cuando el robot se mueve: update_min_d / update_min_a).
        # ERROR TÍPICO: suscribirse a /map con la QoS por defecto (VOLATILE):
        # el mapa ya publicado no llega nunca y el nodo parece «colgado».
        latched = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                             durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(OccupancyGrid, '/map', self.on_map, latched)
        self.create_subscription(
            PoseWithCovarianceStamped, '/amcl_pose', self.on_amcl_pose, latched)

        # /localized: resumen para otros nodos (QoS por defecto, profundidad 10).
        self.localized_pub = self.create_publisher(Bool, '/localized', 10)
        self.create_timer(report_period, self.report)

        # --- Pose inicial opcional --------------------------------------------
        # AMCL se suscribe a /initialpose con QoS VOLATILE: si publicamos antes
        # de que exista esa suscripción, el mensaje se pierde. Por eso
        # comprobamos periódicamente que haya alguien escuchando.
        self.initial_pose_pub = self.create_publisher(
            PoseWithCovarianceStamped, '/initialpose', 10)
        self.initial_pose_timer = None
        if self.get_parameter('publish_initial_pose').value:
            self.initial_pose_timer = self.create_timer(0.5, self.try_publish_initial_pose)

        self.get_logger().info(
            f'Vigilando /map y /amcl_pose (umbrales: σxy < {self.sigma_xy_threshold:.2f} m, '
            f'σyaw < {self.sigma_yaw_threshold:.2f} rad)')

    # --- Callbacks ---------------------------------------------------------
    def on_map(self, msg: OccupancyGrid) -> None:
        """Recalcula las estadísticas cada vez que llega un mapa nuevo."""
        self.map_percentages = map_stats(msg.data)
        info = msg.info
        self.map_size = (f'{info.width}x{info.height} celdas de {info.resolution:.2f} m '
                         f'({info.width * info.resolution:.1f} x '
                         f'{info.height * info.resolution:.1f} m)')

    def on_amcl_pose(self, msg: PoseWithCovarianceStamped) -> None:
        """Guarda la pose estimada y sus desviaciones típicas."""
        self.sigmas = sigmas_from_covariance(msg.pose.covariance)
        self.pose_xy = (msg.pose.pose.position.x, msg.pose.pose.position.y)

    def report(self) -> None:
        """Escribe el informe periódico y publica /localized."""
        if self.map_percentages is None:
            map_text = 'Mapa: esperando /map'
        else:
            known, free, occupied = self.map_percentages
            map_text = (f'Mapa {self.map_size}: {known:.1f} % conocido '
                        f'(libre {free:.1f} %, ocupado {occupied:.1f} %)')
        localized = False
        if self.sigmas is None:
            pose_text = 'AMCL: esperando /amcl_pose'
        else:
            sx, sy, syaw = self.sigmas
            # ERROR TÍPICO: dar por buena una covarianza nula. AMCL publica la
            # pose inicial con covarianza 0 (o casi: valores del orden de 1e-9)
            # antes de procesar el primer escaneo: σ ≈ 0 significa «sin
            # estimar», no «localización perfecta». Por eso se compara con
            # MIN_SIGMA (1 mm) y no con 0: ningún filtro real baja de ese valor.
            estimated = max(sx, sy, syaw) > MIN_SIGMA
            localized = (estimated and max(sx, sy) < self.sigma_xy_threshold
                         and syaw < self.sigma_yaw_threshold)
            state = ('LOCALIZADO' if localized else
                     'NO localizado' if estimated else 'sin estimar (covarianza nula)')
            pose_text = (f'AMCL en ({self.pose_xy[0]:.2f}, {self.pose_xy[1]:.2f}): '
                         f'σx={sx:.3f} m σy={sy:.3f} m σyaw={syaw:.3f} rad -> {state}')
        self.get_logger().info(f'{map_text} | {pose_text}')
        self.localized_pub.publish(Bool(data=localized))

    def try_publish_initial_pose(self) -> None:
        """Publica la pose inicial en cuanto AMCL está suscrito a /initialpose."""
        if self.initial_pose_pub.get_subscription_count() == 0:
            return
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = 'map'
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.pose.pose.position.x = float(self.get_parameter('initial_x').value)
        msg.pose.pose.position.y = float(self.get_parameter('initial_y').value)
        yaw = float(self.get_parameter('initial_yaw').value)
        msg.pose.pose.orientation.z, msg.pose.pose.orientation.w = yaw_to_quaternion(yaw)
        # Incertidumbre inicial: σ = 0.5 m en x e y, σ = 0.25 rad en yaw
        # (los mismos valores por defecto que usa RViz).
        covariance = [0.0] * 36
        covariance[0] = covariance[7] = 0.25
        covariance[35] = 0.0685
        msg.pose.covariance = covariance
        self.initial_pose_pub.publish(msg)
        self.get_logger().info(
            f'Pose inicial publicada en /initialpose: ({msg.pose.pose.position.x:.2f}, '
            f'{msg.pose.pose.position.y:.2f}, {yaw:.2f} rad)')
        # Solo una vez: cancelamos el timer.
        if self.initial_pose_timer is not None:
            self.initial_pose_timer.cancel()


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = LocalizationMonitor()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
