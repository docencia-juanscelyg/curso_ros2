"""
Reto del proyecto P1: dos tortugas patrullando a la vez (solución propuesta).

Cada patrulla (goto_server + patrol_controller) vive en su propio namespace
(robot1, robot2), así que sus acciones, servicios y topics no chocan:
/robot1/goto, /robot2/goto, /robot1/patrol_controller/pause...
turtlesim publica las poses de cada tortuga en /turtle1/... y /turtle2/..., de
modo que remapeamos los nombres relativos "turtle1/pose" y "turtle1/cmd_vel"
a los topics absolutos de cada tortuga.

Uso:
    ros2 launch p1_turtle_patrol_py two_patrols.launch.py
    ros2 service call /robot2/patrol_controller/pause std_srvs/srv/SetBool "{data: true}"

Documentación: https://docs.ros.org/en/rolling/Developer-Tools/Launch/Creating-Launch-Files.html
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import ExecuteProcess, GroupAction, TimerAction
from launch_ros.actions import Node, PushROSNamespace


def patrol(ns: str, turtle: str, params_file: str, overrides: dict) -> GroupAction:
    """Grupo con una patrulla completa dentro del namespace ``ns``."""
    remaps = [('turtle1/pose', f'/{turtle}/pose'),
              ('turtle1/cmd_vel', f'/{turtle}/cmd_vel')]
    return GroupAction([
        # PushROSNamespace afecta a todos los nodos del grupo.
        PushROSNamespace(ns),
        Node(package='p1_turtle_patrol_py', executable='goto_server',
             name='goto_server', parameters=[params_file], remappings=remaps,
             output='screen'),
        Node(package='p1_turtle_patrol_py', executable='patrol_controller',
             name='patrol_controller', parameters=[params_file, overrides],
             output='screen'),
    ])


def generate_launch_description() -> LaunchDescription:
    """Turtlesim, una segunda tortuga y dos patrullas independientes."""
    params_file = os.path.join(
        get_package_share_directory('p1_turtle_patrol_py'), 'config', 'patrol.yaml')

    spawn_turtle2 = ExecuteProcess(
        cmd=['ros2', 'service', 'call', '/spawn', 'turtlesim_msgs/srv/Spawn',
             "{x: 2.0, y: 2.0, theta: 0.0, name: 'turtle2'}"],
        output='log')

    return LaunchDescription([
        Node(package='turtlesim', executable='turtlesim_node', name='sim'),
        # Esperamos 2 s a que turtlesim ofrezca /spawn.
        TimerAction(period=2.0, actions=[spawn_turtle2]),
        patrol('robot1', 'turtle1', params_file,
               {'num_sides': 4, 'radius': 2.5, 'center_x': 7.5, 'center_y': 7.5}),
        patrol('robot2', 'turtle2', params_file,
               {'num_sides': 3, 'radius': 1.5, 'center_x': 3.0, 'center_y': 3.0}),
    ])
