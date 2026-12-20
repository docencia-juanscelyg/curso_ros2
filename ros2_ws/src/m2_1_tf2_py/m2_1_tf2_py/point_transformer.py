"""
Transforma un punto del frame del láser al frame odom (módulo 2.1, Python).

Qué hace
--------
Crea el nodo ``point_transformer``. Simula que el láser detecta un obstáculo
justo delante, a ``obstacle_distance`` metros: ese punto está expresado en
``laser_link``. Cada ``1/rate_hz`` segundos pregunta a tf2 por la
transformación ``laser_link -> odom``, la aplica al punto y publica el
resultado como ``geometry_msgs/msg/PointStamped`` en ``/obstacle_in_odom``.
Si la transformación aún no existe (el broadcaster no ha arrancado), avisa y
lo vuelve a intentar en el siguiente ciclo.

Parámetros
----------
- ``obstacle_distance`` (double, 1.0): distancia del obstáculo al láser [m].
- ``source_frame`` (string, laser_link): frame en el que se mide el punto.
- ``target_frame`` (string, odom): frame al que se transforma.
- ``rate_hz`` (double, 2.0): frecuencia de cálculo.

Conceptos de ROS 2 que demuestra
--------------------------------
- ``tf2_ros.Buffer`` (almacén de transformaciones con historial) y
  ``TransformListener`` (lo rellena suscribiéndose a /tf y /tf_static).
- ``lookup_transform(destino, origen, tiempo)`` y su excepción
  ``TransformException``.
- ``tf2_geometry_msgs.do_transform_point`` para aplicar una transformación.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m2_1_tf2_py
    source install/setup.bash
    ros2 launch m2_1_tf2_py tf2_demo.launch.py
    ros2 topic echo /obstacle_in_odom                  # en otra terminal

Documentación oficial
---------------------
- Listener:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Listener-Py.html
- tf2 y el tiempo:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Learning-About-Tf2-And-Time-Cpp.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

from geometry_msgs.msg import PointStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
# do_transform_point aplica un TransformStamped a un PointStamped.
from tf2_geometry_msgs import do_transform_point
from tf2_ros import TransformException
from tf2_ros.buffer import Buffer
from tf2_ros.transform_listener import TransformListener


class PointTransformer(Node):
    """Expresa en odom un obstáculo detectado en el frame del láser."""

    def __init__(self) -> None:
        super().__init__('point_transformer')

        self.distance_: float = self.declare_parameter('obstacle_distance', 1.0).value
        self.source_frame_: str = self.declare_parameter('source_frame', 'laser_link').value
        self.target_frame_: str = self.declare_parameter('target_frame', 'odom').value
        rate_hz: float = self.declare_parameter('rate_hz', 2.0).value

        # --- Buffer + listener ------------------------------------------------------
        # El Buffer guarda las transformaciones recibidas de los últimos 10 s
        # (por defecto) para poder responder a "¿dónde estaba el láser en el
        # instante t?". El TransformListener se suscribe a /tf y /tf_static y
        # va llenando el Buffer; basta con crearlo y mantenerlo vivo.
        # ERROR TÍPICO: crear el TransformListener en una variable local. Se
        # destruye al salir del constructor, el Buffer se queda vacío y todas
        # las consultas fallan con "frame does not exist".
        self.tf_buffer_ = Buffer()
        self.tf_listener_ = TransformListener(self.tf_buffer_, self)

        # QoS 10 (reliable, volátil): un consumidor normal de datos de proceso.
        self.publisher_ = self.create_publisher(PointStamped, 'obstacle_in_odom', 10)
        self.timer_ = self.create_timer(1.0 / rate_hz, self.timer_callback)
        self.get_logger().info(
            f'point_transformer: obstáculo a {self.distance_:.2f} m en '
            f'{self.source_frame_}, publicado en {self.target_frame_}')

    def timer_callback(self) -> None:
        """Transforma el obstáculo simulado y publica el resultado."""
        # --- El dato, en su frame de origen -------------------------------------------
        point = PointStamped()
        point.header.frame_id = self.source_frame_
        point.point.x = self.distance_      # delante del láser (X adelante, REP 103)

        # --- Consultar la transformación ----------------------------------------------
        # lookup_transform(DESTINO, ORIGEN, tiempo): devuelve la transformación
        # que lleva datos de ORIGEN a DESTINO. Time() (tiempo cero) significa
        # "la más reciente disponible", la opción más robusta para empezar.
        # ERROR TÍPICO: invertir el orden de los frames. No da error: devuelve
        # la transformación inversa y el punto aparece en un sitio absurdo.
        try:
            transform = self.tf_buffer_.lookup_transform(
                self.target_frame_, self.source_frame_, Time())
        except TransformException as ex:
            # Ocurre siempre al arrancar (el listener aún no ha recibido nada) y
            # cuando falta algún eslabón de la cadena laser_link -> ... -> odom.
            # No es fatal: avisamos (como mucho cada 2 s) y reintentamos.
            self.get_logger().warning(
                f'No se puede transformar {self.source_frame_} -> '
                f'{self.target_frame_} todavía: {ex}', throttle_duration_sec=2.0)
            return

        # --- Aplicar la transformación ------------------------------------------------
        result = do_transform_point(point, transform)
        self.publisher_.publish(result)
        self.get_logger().info(
            f'Obstáculo ({point.point.x:.2f}, {point.point.y:.2f}) en {self.source_frame_}'
            f' -> ({result.point.x:.2f}, {result.point.y:.2f}) en {self.target_frame_}')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada declarado en setup.py."""
    try:
        with rclpy.init(args=args):
            node = PointTransformer()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
