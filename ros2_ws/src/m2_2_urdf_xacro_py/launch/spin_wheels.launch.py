"""
Launch del ejemplo del módulo 2.2 (versión Python de wheel_spinner).

Incluye ``display.launch.py`` de curso_robot_description con
``joint_states:=none`` (robot_state_publisher + RViz, sin publicador de
articulaciones) y arranca ``wheel_spinner``, que publica /joint_states.

Uso::

    ros2 launch m2_2_urdf_xacro_py spin_wheels.launch.py
    ros2 launch m2_2_urdf_xacro_py spin_wheels.launch.py rviz:=false

Documentación:
    https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Using-URDF-with-Robot-State-Publisher-py.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Reutiliza display.launch.py y añade wheel_spinner."""
    # IncludeLaunchDescription reutiliza un launch de otro paquete en lugar de
    # copiar sus nodos: si curso_robot_description cambia, este launch lo
    # hereda sin tocarlo.
    display = IncludeLaunchDescription(
        PathJoinSubstitution(
            [FindPackageShare('curso_robot_description'), 'launch', 'display.launch.py']),
        # ERROR TÍPICO: dejar joint_states en su valor por defecto (gui). Dos
        # nodos publicarían /joint_states a la vez y las ruedas "saltarían"
        # entre los dos valores.
        launch_arguments=[
            ('joint_states', 'none'),
            ('rviz', LaunchConfiguration('rviz')),
        ],
    )
    return LaunchDescription([
        DeclareLaunchArgument('rviz', default_value='true', description='Abrir RViz'),
        display,
        Node(
            package='m2_2_urdf_xacro_py',
            executable='wheel_spinner',
            output='screen',
        ),
    ])
