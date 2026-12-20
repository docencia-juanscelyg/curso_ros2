"""
Launch del ejemplo del módulo 1.7 (versión C++ de los nodos).

Arranca, dentro del namespace del argumento ``robot``:
- ``range_sensor``, con los parámetros de ``config/params.yaml``;
- ``obstacle_warner`` (opcional, argumento ``use_warner``).

Los dos remapean ``range`` -> ``front_range``, así que el topic final es
``/<robot>/front_range``.

Uso::

    ros2 launch m1_7_params_launch_cpp sensors.launch.py
    ros2 launch m1_7_params_launch_cpp sensors.launch.py robot:=robot2 use_warner:=false
    ros2 launch m1_7_params_launch_cpp sensors.launch.py --show-args

Documentación: https://docs.ros.org/en/rolling/Developer-Tools/Launch/Creating-Launch-Files.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node, PushROSNamespace
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Función que `ros2 launch` busca y ejecuta en todo archivo .launch.py."""
    # --- Argumentos del launch -------------------------------------------------
    # LaunchConfiguration es una "sustitución": un valor que no se conoce al
    # escribir el archivo, sino cuando se ejecuta (lo da el usuario o el defecto).
    robot = LaunchConfiguration('robot')
    use_warner = LaunchConfiguration('use_warner')

    declare_robot = DeclareLaunchArgument(
        'robot', default_value='robot1',
        description='Namespace del robot (todos los nodos y topics cuelgan de él)')
    declare_use_warner = DeclareLaunchArgument(
        'use_warner', default_value='true',
        description='Si es true, arranca también obstacle_warner')

    # --- Ruta al YAML ---------------------------------------------------------
    # FindPackageShare localiza install/<paquete>/share/<paquete> en tiempo de
    # ejecución. ERROR TÍPICO: usar una ruta relativa ('config/params.yaml'):
    # solo funcionaría si lanzas desde la carpeta del código fuente.
    params_file = PathJoinSubstitution(
        [FindPackageShare('m1_7_params_launch_cpp'), 'config', 'params.yaml'])

    # Remapeo común a los dos nodos: el nombre relativo 'range' pasa a ser
    # 'front_range' (y, con el namespace, '/robot1/front_range').
    remappings = [('range', 'front_range')]

    # --- Nodos agrupados en un namespace --------------------------------------
    # GroupAction + PushROSNamespace aplica el namespace a todo lo del grupo,
    # sin repetir namespace=... en cada Node.
    sensors = GroupAction([
        PushROSNamespace(robot),
        Node(
            package='m1_7_params_launch_cpp',
            executable='range_sensor',
            name='range_sensor',
            parameters=[params_file],
            remappings=remappings,
            output='screen',
        ),
        Node(
            package='m1_7_params_launch_cpp',
            executable='obstacle_warner',
            name='obstacle_warner',
            parameters=[params_file],
            remappings=remappings,
            output='screen',
            # IfCondition evalúa el texto 'true'/'false' del argumento.
            condition=IfCondition(use_warner),
        ),
    ])

    return LaunchDescription([declare_robot, declare_use_warner, sensors])
