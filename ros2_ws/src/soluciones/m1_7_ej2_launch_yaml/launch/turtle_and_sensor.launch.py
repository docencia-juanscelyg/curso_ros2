"""
Solución del ejercicio 2 del módulo 1.7: launch con un archivo YAML.

Arranca turtlesim (con el color de fondo del YAML) y el ``range_sensor`` del
ejemplo del módulo, en Python o en C++ según el argumento ``language``.

Uso::

    ros2 launch m1_7_ej2_launch_yaml turtle_and_sensor.launch.py
    ros2 launch m1_7_ej2_launch_yaml turtle_and_sensor.launch.py language:=cpp

Documentación: https://docs.ros.org/en/rolling/Developer-Tools/Launch/Creating-Launch-Files.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe los nodos y argumentos del ejercicio 2."""
    language = LaunchConfiguration('language')

    # choices: ros2 launch rechaza cualquier valor que no esté en la lista,
    # con un mensaje claro, en vez de fallar más tarde al buscar el paquete.
    declare_language = DeclareLaunchArgument(
        'language', default_value='py', choices=['py', 'cpp'],
        description='Versión del range_sensor: py o cpp')

    params_file = PathJoinSubstitution(
        [FindPackageShare('m1_7_ej2_launch_yaml'), 'config', 'turtle_and_sensor.yaml'])

    turtlesim = Node(
        package='turtlesim',
        executable='turtlesim_node',
        name='sim',                 # debe coincidir con la clave del YAML
        parameters=[params_file],
        output='screen',
    )

    # Una lista de sustituciones se concatena: 'm1_7_params_launch_' + 'py'.
    sensor = Node(
        package=['m1_7_params_launch_', language],
        executable='range_sensor',
        name='range_sensor',
        parameters=[params_file],
        output='screen',
    )

    return LaunchDescription([declare_language, turtlesim, sensor])
