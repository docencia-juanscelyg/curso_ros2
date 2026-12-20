"""
Hace girar las ruedas de curso_robot publicando /joint_states (módulo 2.2, Python).

Qué hace
--------
Crea el nodo ``wheel_spinner``. A ``rate_hz`` veces por segundo integra las
velocidades ``left_speed`` y ``right_speed`` (rad/s) y publica el ángulo de
``left_wheel_joint`` y ``right_wheel_joint`` en ``/joint_states``
(``sensor_msgs/msg/JointState``). ``robot_state_publisher`` combina esos
ángulos con el URDF y publica en /tf la posición de cada rueda, así que en
RViz se ven girar. Es lo que hace ``joint_state_publisher_gui`` con sus
deslizadores, pero desde código: el mismo papel que tendrá el driver de los
motores en el robot real (o Gazebo, en el módulo 2.3).

Parámetros
----------
- ``left_speed`` (double, 2.0): velocidad de la rueda izquierda [rad/s].
- ``right_speed`` (double, 1.0): velocidad de la rueda derecha [rad/s].
- ``rate_hz`` (double, 30.0): frecuencia de publicación.

Conceptos de ROS 2 que demuestra
--------------------------------
- Mensaje ``sensor_msgs/msg/JointState``: listas paralelas ``name``,
  ``position``, ``velocity`` y ``effort``.
- Relación entre /joint_states, el URDF y robot_state_publisher.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-up-to m2_2_urdf_xacro_py
    source install/setup.bash
    ros2 launch m2_2_urdf_xacro_py spin_wheels.launch.py

Documentación oficial
---------------------
  https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Using-URDF-with-Robot-State-Publisher-py.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import math

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import JointState

# Nombres EXACTOS de los joints en curso_robot.urdf.xacro (macro drive_wheel).
# ERROR TÍPICO: escribir un nombre que no está en el URDF (p. ej. "left_wheel").
# robot_state_publisher lo ignora en silencio y la rueda no se mueve.
JOINT_NAMES = ['left_wheel_joint', 'right_wheel_joint']


class WheelSpinner(Node):
    """Publica el ángulo de las dos ruedas integrando velocidades constantes."""

    def __init__(self) -> None:
        super().__init__('wheel_spinner')
        self.speeds_: list[float] = [
            self.declare_parameter('left_speed', 2.0).value,
            self.declare_parameter('right_speed', 1.0).value,
        ]
        rate_hz: float = self.declare_parameter('rate_hz', 30.0).value

        self.positions_: list[float] = [0.0, 0.0]
        self.last_time_: Time = self.get_clock().now()

        # QoS 10: /joint_states es un flujo continuo; si se pierde un mensaje,
        # el siguiente lo sustituye enseguida.
        self.publisher_ = self.create_publisher(JointState, 'joint_states', 10)
        self.timer_ = self.create_timer(1.0 / rate_hz, self.timer_callback)
        self.get_logger().info(
            f'wheel_spinner: rueda izquierda a {self.speeds_[0]:.2f} rad/s, '
            f'derecha a {self.speeds_[1]:.2f} rad/s ({rate_hz:.1f} Hz)')

    def timer_callback(self) -> None:
        """Integra las velocidades y publica el estado de las articulaciones."""
        now = self.get_clock().now()
        dt = (now - self.last_time_).nanoseconds * 1e-9
        self.last_time_ = now

        for i, speed in enumerate(self.speeds_):
            # Ángulo acumulado, normalizado a [-pi, pi] para que sea legible en
            # `ros2 topic echo` (para un joint continuous ambos valen igual).
            angle = self.positions_[i] + speed * dt
            self.positions_[i] = math.atan2(math.sin(angle), math.cos(angle))

        msg = JointState()
        # El stamp es obligatorio: robot_state_publisher lo usa como instante
        # de las TF que genera.
        msg.header.stamp = now.to_msg()
        msg.name = JOINT_NAMES
        msg.position = list(self.positions_)
        msg.velocity = list(self.speeds_)
        self.publisher_.publish(msg)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada declarado en setup.py."""
    try:
        with rclpy.init(args=args):
            node = WheelSpinner()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
