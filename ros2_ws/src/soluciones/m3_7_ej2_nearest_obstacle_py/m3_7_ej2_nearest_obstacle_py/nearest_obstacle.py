"""
Obstáculo más cercano a partir de la nube filtrada (módulo 3.7, ejercicio 2, Python).

Qué hace
--------
Se suscribe a la nube que publica ``cloud_filter``
(``/depth_camera/points_filtered``, ya sin suelo ni puntos lejanos), busca el
punto con menor distancia horizontal a la cámara y publica:

- ``/nearest_obstacle`` (``geometry_msgs/msg/PointStamped``): ese punto, en el
  frame de la nube (``depth_camera_link``).
- Un log cada 2 s con la distancia y un aviso si baja de ``warning_distance``.

    /depth_camera/points_filtered --> nearest_obstacle --> /nearest_obstacle

Conceptos de ROS 2 que demuestra
--------------------------------
- Encadenar nodos de percepción: este nodo no sabe nada de la cámara, solo
  consume la salida de otro nodo (la nube filtrada).
- ``PointStamped``: un punto con ``header``; el frame dice en qué sistema de
  referencia están las coordenadas (TF2 puede pasarlo a ``base_link``).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_7_ej2_nearest_obstacle_py
    source install/setup.bash
    # Terminal 1: simulación con cámara RGB-D + image_processor + cloud_filter
    ros2 launch m3_7_perception_py perception_sim.launch.py
    # Terminal 2
    ros2 run m3_7_ej2_nearest_obstacle_py nearest_obstacle --ros-args -p use_sim_time:=true

Documentación oficial
---------------------
- sensor_msgs_py: https://docs.ros.org/en/rolling/p/sensor_msgs_py/
- geometry_msgs/PointStamped:
  https://docs.ros.org/en/rolling/p/geometry_msgs/msg/PointStamped.html
"""  # noqa: E501

from geometry_msgs.msg import PointStamped
import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2
from sensor_msgs_py import point_cloud2


def nearest_point(points: np.ndarray) -> tuple[int, float] | None:
    """
    Índice y distancia horizontal (en el plano XY) del punto más cercano.

    Devuelve None si la nube está vacía. Función pura: se prueba sin ROS.
    """
    if points.shape[0] == 0:
        return None
    # Distancia en el plano XY: la altura (z) no importa para chocar o no.
    dist = np.hypot(points[:, 0], points[:, 1])
    idx = int(np.argmin(dist))
    return idx, float(dist[idx])


class NearestObstacle(Node):
    """Publica el punto más cercano de la nube filtrada."""

    def __init__(self) -> None:
        super().__init__('nearest_obstacle')

        # --- Parámetros -------------------------------------------------------
        self.declare_parameter('warning_distance', 0.5)
        self.warning_distance_: float = self.get_parameter('warning_distance').value

        # --- Comunicación ----------------------------------------------------
        # La nube filtrada se publica con QoS de sensores (best effort): hay que
        # suscribirse con un perfil compatible.
        # ERROR TÍPICO: suscribirse con QoS por defecto (reliable) a un topic
        # best effort: no llega ningún mensaje y no hay ningún error (módulo 2.4).
        self.sub_ = self.create_subscription(
            PointCloud2, '/depth_camera/points_filtered', self.cloud_callback,
            qos_profile_sensor_data)
        # La salida es un único punto por nube: QoS por defecto (reliable, 10).
        self.pub_ = self.create_publisher(PointStamped, '/nearest_obstacle', 10)

        self.get_logger().info(
            f'nearest_obstacle listo: aviso por debajo de {self.warning_distance_:.2f} m')

    def cloud_callback(self, msg: PointCloud2) -> None:
        """Busca el punto más cercano de una nube y lo publica."""
        points = point_cloud2.read_points_numpy(msg, field_names=('x', 'y', 'z'))
        result = nearest_point(points)
        if result is None:
            self.get_logger().info('Nube vacía: sin obstáculos en el rango',
                                   throttle_duration_sec=2.0)
            return
        idx, dist = result
        x, y, z = (float(v) for v in points[idx])

        out = PointStamped()
        # Mismo header que la nube: mismo frame y mismo instante.
        out.header = msg.header
        out.point.x, out.point.y, out.point.z = x, y, z
        self.pub_.publish(out)

        text = f'Obstáculo más cercano a {dist:.2f} m en ({x:.2f}, {y:.2f}, {z:.2f})'
        if dist < self.warning_distance_:
            self.get_logger().warning(f'{text}: ¡demasiado cerca!', throttle_duration_sec=2.0)
        else:
            self.get_logger().info(text, throttle_duration_sec=2.0)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = NearestObstacle()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
