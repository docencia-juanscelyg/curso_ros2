"""
Launch del proyecto P1: turtlesim + goto_server + patrol_controller (Python).

Uso:
    ros2 launch p1_turtle_patrol_py patrol.launch.py
    ros2 launch p1_turtle_patrol_py patrol.launch.py num_sides:=3 laps:=2

Documentación: https://docs.ros.org/en/rolling/Developer-Tools/Launch/Creating-Launch-Files.html
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    """Describe los tres nodos del sistema y sus parámetros."""
    # Ruta al YAML instalado (share/<paquete>/config). Se busca en install/,
    # no en src/: por eso el YAML debe declararse en data_files de setup.py.
    params_file = os.path.join(
        get_package_share_directory('p1_turtle_patrol_py'), 'config', 'patrol.yaml')

    # Argumentos que permiten cambiar la forma sin editar el YAML.
    num_sides = LaunchConfiguration('num_sides')
    laps = LaunchConfiguration('laps')

    return LaunchDescription([
        DeclareLaunchArgument('num_sides', default_value='5',
                              description='Número de lados del polígono'),
        DeclareLaunchArgument('laps', default_value='0',
                              description='Vueltas a completar (0 = sin fin)'),
        # El simulador.
        Node(package='turtlesim', executable='turtlesim_node', name='sim'),
        # El servidor de la acción goto.
        Node(package='p1_turtle_patrol_py', executable='goto_server',
             name='goto_server', parameters=[params_file], output='screen'),
        # El controlador: YAML primero y argumentos después (lo último gana).
        # ParameterValue(value_type=int) evita que '5' llegue como string.
        Node(package='p1_turtle_patrol_py', executable='patrol_controller',
             name='patrol_controller', output='screen',
             parameters=[params_file,
                         {'num_sides': ParameterValue(num_sides, value_type=int),
                          'laps': ParameterValue(laps, value_type=int)}]),
    ])
