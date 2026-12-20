"""
Dos robots simulados + fleet_monitor (módulo 3.9, Python).

Incluye ``curso_robot_gazebo/multi_robot.launch.py`` (robot1 y robot2 en el
mismo mundo, cada uno en su namespace) y arranca ``fleet_monitor`` con las
mismas poses iniciales que usa ese launch.

Uso::

    ros2 launch m3_9_distributed_py fleet_sim.launch.py
    ros2 launch m3_9_distributed_py fleet_sim.launch.py gui:=false

Documentación oficial:
  Namespaces y nombres: https://design.ros2.org/articles/topic_and_service_names.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

PACKAGE = 'm3_9_distributed_py'


def generate_launch_description() -> LaunchDescription:
    """Describe la simulación de dos robots y el monitor de la flota."""
    # GroupAction: los argumentos del include no se filtran a este launch.
    fleet = GroupAction([
        IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_robot_gazebo'), 'launch', 'multi_robot.launch.py']),
            launch_arguments=[('gui', LaunchConfiguration('gui'))],
        ),
    ])

    # El monitor va FUERA de los namespaces: ve a los dos robots con nombres
    # absolutos (/robot1/odom, /robot2/odom).
    # ERROR TÍPICO: cambiar las poses en multi_robot.launch.py y no aquí: el
    # monitor calcula posiciones en el mundo equivocadas.
    monitor = Node(
        package=PACKAGE,
        executable='fleet_monitor',
        parameters=[{
            'use_sim_time': True,
            'robots': ['robot1', 'robot2'],
            'initial_poses': [-3.0, 0.0, 0.0, 3.0, -1.0, 3.14],
            'warning_distance': 1.5,
        }],
        output='screen',
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'gui', default_value='true', description='Abrir la interfaz de Gazebo'),
        fleet,
        monitor,
    ])
