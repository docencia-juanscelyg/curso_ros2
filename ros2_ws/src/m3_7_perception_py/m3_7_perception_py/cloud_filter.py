"""
Filtro de nubes de puntos: recorte por distancia y altura + rejilla de vóxeles (módulo 3.7, Python).

Qué hace
--------
Recibe la nube de la cámara RGB-D (``/depth_camera/points``, unos 77 000
puntos por imagen de 320x240) y publica en ``/depth_camera/points_filtered``
una nube mucho más pequeña:

1. Quita los puntos no válidos (NaN: píxeles sin profundidad).
2. Recorte por distancia: se queda con los puntos entre ``min_range`` y
   ``max_range`` metros de la cámara.
3. Recorte por altura: quita los puntos con ``z < min_z`` (el suelo). La nube
   está en ``depth_camera_link`` (Z hacia arriba) y la cámara está a 0.165 m
   del suelo, así que el suelo queda en z ≈ -0.165 m.
4. Rejilla de vóxeles (*voxel grid*): divide el espacio en cubos de
   ``voxel_size`` metros y sustituye los puntos de cada cubo por su centroide.

    /depth_camera/points --> cloud_filter --> /depth_camera/points_filtered

Conceptos de ROS 2 que demuestra
--------------------------------
- ``sensor_msgs/PointCloud2``: un mensaje binario con campos (x, y, z, rgb...).
- ``sensor_msgs_py.point_cloud2``: de PointCloud2 a numpy y vuelta.
- Procesar nubes con numpy sin bucles de Python (vectorizado).

La versión C++ hace lo mismo con PCL (Point Cloud Library).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_7_perception_py
    source install/setup.bash
    ros2 launch m3_7_perception_py perception_sim.launch.py

Documentación oficial
---------------------
- sensor_msgs/PointCloud2:
  https://docs.ros.org/en/rolling/p/sensor_msgs/msg/PointCloud2.html
- sensor_msgs_py:
  https://docs.ros.org/en/rolling/p/sensor_msgs_py/
"""  # noqa: E501

import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2
from sensor_msgs_py import point_cloud2


def filter_points(
        points: np.ndarray, min_range: float, max_range: float,
        min_z: float, voxel_size: float) -> np.ndarray:
    """
    Recorta y reduce una nube Nx3 (x, y, z). Devuelve otra nube Mx3 (M <= N).

    Función pura, sin ROS: se puede probar con una nube sintética (módulo 2.8).
    """
    # 1. Puntos válidos: los píxeles sin profundidad llegan como NaN o inf.
    points = points[np.isfinite(points).all(axis=1)]
    # 2 y 3. Máscara booleana: un único recorrido vectorizado de numpy, en vez
    # de un bucle de Python por cada uno de los ~77 000 puntos.
    dist = np.linalg.norm(points, axis=1)
    keep = (dist >= min_range) & (dist <= max_range) & (points[:, 2] >= min_z)
    points = points[keep]
    if points.shape[0] == 0 or voxel_size <= 0.0:
        return points
    # 4. Vóxeles: índice entero (i, j, k) de cada punto. np.unique agrupa los
    # puntos del mismo vóxel e «inverse» dice a qué grupo pertenece cada uno.
    keys = np.floor(points / voxel_size).astype(np.int64)
    _, inverse, counts = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    inverse = inverse.reshape(-1)
    # Centroide de cada vóxel: suma de sus puntos / número de puntos.
    sums = np.zeros((counts.shape[0], 3))
    np.add.at(sums, inverse, points)
    return (sums / counts[:, None]).astype(np.float32)


class CloudFilter(Node):
    """Recorta y reduce la nube de la cámara RGB-D."""

    def __init__(self) -> None:
        super().__init__('cloud_filter')

        # --- Parámetros (metros) ----------------------------------------------
        self.declare_parameter('min_range', 0.2)
        self.declare_parameter('max_range', 3.0)
        self.declare_parameter('min_z', -0.12)
        self.declare_parameter('voxel_size', 0.05)
        self.min_range_: float = self.get_parameter('min_range').value
        self.max_range_: float = self.get_parameter('max_range').value
        self.min_z_: float = self.get_parameter('min_z').value
        self.voxel_size_: float = self.get_parameter('voxel_size').value

        # --- Comunicación ----------------------------------------------------
        # Nubes: perfil de sensores (best effort). Una nube perdida no se recupera
        # con reenvíos (son grandes y llegan otras 10 por segundo).
        self.sub_ = self.create_subscription(
            PointCloud2, '/depth_camera/points', self.cloud_callback, qos_profile_sensor_data)
        self.pub_ = self.create_publisher(
            PointCloud2, '/depth_camera/points_filtered', qos_profile_sensor_data)

        self.get_logger().info(
            f'cloud_filter listo: {self.min_range_:.2f}-{self.max_range_:.2f} m, '
            f'z >= {self.min_z_:.2f} m, vóxel {self.voxel_size_:.2f} m')

    def cloud_callback(self, msg: PointCloud2) -> None:
        """Filtra una nube y publica el resultado."""
        # read_points_numpy: copia los campos pedidos a un array Nx3 de float32.
        # ERROR TÍPICO: usar read_points() y recorrer la nube con un bucle for:
        # funciona, pero con 77 000 puntos a 10 Hz el nodo no da abasto.
        points = point_cloud2.read_points_numpy(msg, field_names=('x', 'y', 'z'))
        filtered = filter_points(
            points, self.min_range_, self.max_range_, self.min_z_, self.voxel_size_)

        # create_cloud_xyz32: nube con los campos x, y, z (float32) y el MISMO
        # header: el frame (depth_camera_link) y el stamp no cambian.
        out = point_cloud2.create_cloud_xyz32(msg.header, filtered.tolist())
        self.pub_.publish(out)
        self.get_logger().info(
            f'Nube: {points.shape[0]} puntos -> {filtered.shape[0]} tras el filtro',
            throttle_duration_sec=2.0)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = CloudFilter()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
