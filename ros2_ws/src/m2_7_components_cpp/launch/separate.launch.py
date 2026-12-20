"""
Ejecuta camera_sim e image_processor en DOS procesos separados.

Es la forma clásica: cada nodo es un ejecutable. Sirve de referencia para
comparar la latencia con composed.launch.py.

Uso::

    ros2 launch m2_7_components_cpp separate.launch.py

Documentación:
    https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Composition.html
"""

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Describe los dos nodos como procesos independientes."""
    return LaunchDescription([
        Node(package='m2_7_components_cpp', executable='camera_sim', output='screen'),
        Node(package='m2_7_components_cpp', executable='image_processor', output='screen'),
    ])
