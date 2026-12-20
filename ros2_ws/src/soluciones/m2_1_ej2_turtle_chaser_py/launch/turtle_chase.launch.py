"""
Solución del ejercicio 2 del módulo 2.1: tortuga perseguidora (Python).

Arranca turtlesim, un ``turtle_tf_broadcaster`` por tortuga (world -> turtle1 y
world -> turtle2) y ``turtle_chaser``, que crea turtle2 y la lleva hacia
``target``. Mueve turtle1 con ``ros2 run turtlesim turtle_teleop_key``.

Uso::

    ros2 launch m2_1_ej2_turtle_chaser_py turtle_chase.launch.py
    ros2 launch m2_1_ej2_turtle_chaser_py turtle_chase.launch.py target:=carrot1

Documentación:
    https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Tf2-Main.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

PKG = 'm2_1_ej2_turtle_chaser_py'


def generate_launch_description() -> LaunchDescription:
    """Describe turtlesim, los dos broadcasters y el perseguidor."""
    return LaunchDescription([
        DeclareLaunchArgument(
            'target', default_value='turtle1', description='Frame que se persigue'),
        Node(package='turtlesim', executable='turtlesim_node', name='sim'),
        # El mismo ejecutable dos veces: cada instancia necesita un nombre de
        # nodo propio. ERROR TÍPICO: lanzar dos nodos con el mismo nombre;
        # ROS 2 lo permite, pero los parámetros y los logs se confunden.
        Node(
            package=PKG, executable='turtle_tf_broadcaster', name='turtle1_tf_broadcaster',
            parameters=[{'turtlename': 'turtle1'}]),
        Node(
            package=PKG, executable='turtle_tf_broadcaster', name='turtle2_tf_broadcaster',
            parameters=[{'turtlename': 'turtle2'}]),
        Node(
            package=PKG, executable='turtle_chaser', output='screen',
            parameters=[{'target_frame': LaunchConfiguration('target')}]),
    ])
