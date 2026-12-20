"""
Demo de MoveIt 2 en C++: brazo PRBT simulado + move_group + nodo moveit_demo.

Qué hace:
  Incluye prbt_moveit.launch.py (ros2_control, move_group y RViz opcional) y
  arranca el nodo moveit_demo, que planifica y ejecuta los cuatro pasos de la
  demo. Al terminar la demo, el launch se cierra solo.

Conceptos de ROS 2 que demuestra:
  - IncludeLaunchDescription para reutilizar el arranque del brazo.
  - Pasar al cliente los mismos parámetros de modelo que a move_group.
  - OnProcessExit + Shutdown para cerrar todo cuando acaba la demo.

Cómo ejecutarlo:
  ros2 launch m3_8_moveit_cpp demo.launch.py rviz:=true

Documentación oficial:
  https://moveit.picknik.ai/main/doc/examples/move_group_interface/move_group_interface_tutorial.html
"""

import os
import sys

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, EmitEvent, IncludeLaunchDescription,
                            RegisterEventHandler, TimerAction)
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

# Reutilizamos prbt_parameters() (prbt_params.py, junto a este archivo): así
# move_group y el cliente usan EXACTAMENTE el mismo modelo del robot.
LAUNCH_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, LAUNCH_DIR)
from prbt_params import prbt_parameters  # noqa: E402  (después de ajustar sys.path)


def generate_launch_description() -> LaunchDescription:
    """Construye el launch de la demo."""
    params = prbt_parameters()
    bringup = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(LAUNCH_DIR, 'prbt_moveit.launch.py')),
        # prbt_demo.rviz: escena y plan con rastro; sin el marcador de MotionPlanning,
        # que aquí confundiría (la demo no lo mueve).
        launch_arguments={
            'rviz': LaunchConfiguration('rviz'),
            'rviz_config': os.path.join(
                get_package_share_directory('m3_8_moveit_cpp'), 'config', 'prbt_demo.rviz'),
        }.items())

    # El cliente solo necesita el modelo: URDF, SRDF, cinemática y límites.
    demo = Node(
        package='m3_8_moveit_cpp', executable='moveit_demo', name='moveit_demo',
        output='screen',
        parameters=[{key: params[key] for key in (
            'robot_description', 'robot_description_semantic',
            'robot_description_kinematics', 'robot_description_planning')},
            # Planificador elegido desde la línea de órdenes (ejercicio 1).
            {'pipeline': LaunchConfiguration('pipeline'),
             'planner_id': LaunchConfiguration('planner_id')}])

    return LaunchDescription([
        DeclareLaunchArgument('rviz', default_value='false', description='Abrir RViz'),
        DeclareLaunchArgument('pipeline', default_value='ompl',
                              description='Pipeline de planificación: ompl o pilz'),
        DeclareLaunchArgument('planner_id', default_value='RRTConnectkConfigDefault',
                              description='Planificador: RRTConnectkConfigDefault, PTP, LIN...'),
        bringup,
        # Damos unos segundos a move_group y a los controladores para arrancar.
        # ERROR TÍPICO: arrancar el cliente a la vez que move_group. Funciona
        # a veces y otras falla con «Action client not connected».
        TimerAction(period=5.0, actions=[demo]),
        RegisterEventHandler(OnProcessExit(
            target_action=demo, on_exit=[EmitEvent(event=Shutdown(reason='demo terminada'))])),
    ])
