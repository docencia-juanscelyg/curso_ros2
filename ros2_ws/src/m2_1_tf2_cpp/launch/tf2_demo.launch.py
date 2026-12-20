"""
Launch del ejemplo del módulo 2.1 (versión C++ de los nodos).

Arranca:
- ``frame_broadcaster``: publica odom -> base_link (círculo) y base_link -> laser_link.
- ``point_transformer``: expresa en odom un obstáculo visto por el láser.
- ``rviz2`` (opcional, ``rviz:=true``) con los frames y el punto transformado.

Uso::

    ros2 launch m2_1_tf2_cpp tf2_demo.launch.py
    ros2 launch m2_1_tf2_cpp tf2_demo.launch.py rviz:=true radius:=2.0

Documentación:
    https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Tf2-Main.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe los dos nodos del ejemplo y, opcionalmente, RViz."""
    return LaunchDescription([
        DeclareLaunchArgument('rviz', default_value='false', description='Abrir RViz'),
        DeclareLaunchArgument('radius', default_value='1.0', description='Radio del círculo [m]'),
        Node(
            package='m2_1_tf2_cpp',
            executable='frame_broadcaster',
            parameters=[{'radius': LaunchConfiguration('radius')}],
            output='screen',
        ),
        Node(
            package='m2_1_tf2_cpp',
            executable='point_transformer',
            output='screen',
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            arguments=['-d', PathJoinSubstitution(
                [FindPackageShare('m2_1_tf2_cpp'), 'rviz', 'tf2_demo.rviz'])],
            condition=IfCondition(LaunchConfiguration('rviz')),
        ),
    ])
