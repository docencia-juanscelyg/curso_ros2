"""
Ejecuta camera_sim e image_processor (Python) en dos procesos separados.

Uso::

    ros2 launch m2_7_components_py separate.launch.py

Documentación:
    https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Composition.html
"""

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Describe los dos nodos como procesos independientes."""
    return LaunchDescription([
        Node(package='m2_7_components_py', executable='camera_sim', output='screen'),
        Node(package='m2_7_components_py', executable='image_processor', output='screen'),
    ])
