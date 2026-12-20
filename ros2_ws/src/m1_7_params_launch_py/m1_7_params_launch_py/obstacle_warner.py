"""
Avisador de obstáculos con umbral configurable (módulo 1.7, Python).

Qué hace
--------
Se suscribe a ``range`` (``sensor_msgs/msg/Range``) y escribe un aviso cuando la
distancia baja del parámetro ``threshold``. El aviso se limita a uno por
segundo (*throttle*) para no inundar la terminal.

Parámetros
----------
- ``threshold`` (double, 0.5 m): distancia por debajo de la cual se avisa.

Conceptos de ROS 2 que demuestra
--------------------------------
- Leer un parámetro en el momento de usarlo (``get_parameter``), de modo que los
  cambios en caliente se aplican sin callbacks.
- Nombres relativos y remapeo: en el launch, ``range`` se remapea a ``front_range``.
- Logging con límite de frecuencia (``throttle_duration_sec``).

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m1_7_params_launch_py
    source install/setup.bash
    ros2 run m1_7_params_launch_py obstacle_warner --ros-args -p threshold:=0.8

Documentación oficial
---------------------
- Parámetros: https://docs.ros.org/en/rolling/ROS-Framework/About-Parameters.html
- Logging: https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Logging/About-Logging.html
"""

from rcl_interfaces.msg import FloatingPointRange
from rcl_interfaces.msg import ParameterDescriptor
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Range


class ObstacleWarner(Node):
    """Avisa cuando el sensor de distancia ve algo demasiado cerca."""

    def __init__(self) -> None:
        super().__init__('obstacle_warner')

        # Parámetro con rango: ROS 2 rechaza solo los valores fuera de [0, 10].
        self.declare_parameter(
            'threshold', 0.5,
            ParameterDescriptor(
                description='Distancia de aviso [m]',
                floating_point_range=[FloatingPointRange(
                    from_value=0.0, to_value=10.0, step=0.0)]))

        # Nombre relativo 'range': el namespace y los remapeos lo transforman.
        self.subscription_ = self.create_subscription(
            Range, 'range', self.range_callback, 10)

        self.get_logger().info(
            f'obstacle_warner escuchando {self.subscription_.topic_name}, umbral '
            f'{self.get_parameter("threshold").value:.2f} m')

    def range_callback(self, msg: Range) -> None:
        """Compara cada medida con el umbral actual."""
        # Leemos el parámetro en cada mensaje: así `ros2 param set` tiene efecto
        # inmediato sin necesidad de un callback post-set. Es barato (lectura
        # local, sin comunicación) y a 5 Hz no importa.
        threshold = self.get_parameter('threshold').value
        if msg.range < threshold:
            # throttle_duration_sec: como mucho un aviso por segundo.
            # ERROR TÍPICO: avisar en cada mensaje; a 50 Hz la terminal se
            # vuelve ilegible y el logging consume CPU.
            self.get_logger().warning(
                f'¡Obstáculo a {msg.range:.2f} m! (umbral {threshold:.2f} m)',
                throttle_duration_sec=1.0)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada del ejecutable obstacle_warner."""
    try:
        with rclpy.init(args=args):
            node = ObstacleWarner()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
