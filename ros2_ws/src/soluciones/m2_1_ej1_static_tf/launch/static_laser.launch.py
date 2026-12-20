"""
Solución del ejercicio 1 del módulo 2.1: TF estática del láser en un launch.

En lugar de que frame_broadcaster publique base_link -> laser_link, lo hace
``static_transform_publisher`` (paquete tf2_ros). frame_broadcaster se lanza
con ``publish_laser_tf: false`` y solo publica odom -> base_link.
point_transformer funciona igual: a tf2 le da igual QUIÉN publica cada TF.

Uso::

    ros2 launch m2_1_ej1_static_tf static_laser.launch.py
    ros2 launch m2_1_ej1_static_tf static_laser.launch.py language:=cpp

Documentación:
    https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Static-Broadcaster-Py.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Describe la TF estática, el broadcaster dinámico y el transformador."""
    # language:=py|cpp elige qué versión de los nodos del módulo se arranca.
    pkg = PythonExpression(["'m2_1_tf2_' + '", LaunchConfiguration('language'), "'"])

    return LaunchDescription([
        DeclareLaunchArgument(
            'language', default_value='py', choices=['py', 'cpp'],
            description='Versión de los nodos del módulo 2.1'),

        # Argumentos con nombre (--x, --frame-id...): la sintaxis actual.
        # ERROR TÍPICO: usar la forma antigua posicional "x y z yaw pitch roll
        # padre hijo"; está obsoleta y es fácil confundir el orden de los ángulos.
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='laser_static_tf',
            arguments=[
                '--x', '0.12', '--z', '0.115',
                '--frame-id', 'base_link', '--child-frame-id', 'laser_link',
            ],
        ),
        Node(
            package=pkg,
            executable='frame_broadcaster',
            parameters=[{'publish_laser_tf': False}],
            output='screen',
        ),
        Node(
            package=pkg,
            executable='point_transformer',
            output='screen',
        ),
    ])
