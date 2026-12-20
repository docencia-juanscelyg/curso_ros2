"""
Demo de MoveIt 2 en Python: brazo PRBT simulado + nodo moveit_demo (moveit_py).

Qué hace:
  - robot_state_publisher, ros2_control_node (hardware simulado) y los
    controladores joint_state_broadcaster y prbt_arm_controller.
  - El nodo moveit_demo, que crea un MoveItPy: planifica, gestiona la escena y
    ejecuta él mismo, SIN move_group.
  - RViz opcional (rviz:=true). Al terminar la demo, el launch se cierra solo.

Conceptos de ROS 2 / MoveIt que demuestra:
  - MoveItPy necesita en SU nodo todos los parámetros que en C++ tiene
    move_group: modelo, pipelines, controladores y opciones de MoveItCpp.
  - El nombre del nodo del launch debe coincidir con MoveItPy(node_name=...).

Cómo ejecutarlo:
  ros2 launch m3_8_moveit_py demo.launch.py rviz:=true

Documentación oficial:
  https://moveit.picknik.ai/main/doc/examples/motion_planning_python_api/motion_planning_python_api_tutorial.html
"""

import os
import sys

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, RegisterEventHandler, TimerAction
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import yaml

# prbt_params.py está junto a este archivo (también una vez instalado).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prbt_params import CONFIG_PKG, prbt_parameters  # noqa: E402, I100


def generate_launch_description() -> LaunchDescription:
    """Construye el launch de la demo en Python."""
    params = prbt_parameters()
    config_dir = get_package_share_directory(CONFIG_PKG)
    controllers_yaml = os.path.join(config_dir, 'config', 'prbt_ros_controllers.yaml')
    with open(os.path.join(get_package_share_directory('m3_8_moveit_py'),
                           'config', 'moveit_py.yaml'), encoding='utf-8') as stream:
        moveit_py_params = yaml.safe_load(stream)
    # El planificador de la demo (demo.plan_request_params) se puede cambiar
    # desde la línea de órdenes (ejercicio 1): pipeline:=pilz planner_id:=LIN.
    request = moveit_py_params['demo']['plan_request_params']
    request['planning_pipeline'] = LaunchConfiguration('pipeline')
    request['planner_id'] = LaunchConfiguration('planner_id')

    robot_state_publisher = Node(
        package='robot_state_publisher', executable='robot_state_publisher',
        output='log', parameters=[{'robot_description': params['robot_description']}])
    ros2_control_node = Node(
        package='controller_manager', executable='ros2_control_node',
        output='log', parameters=[controllers_yaml])
    spawners = [
        Node(package='controller_manager', executable='spawner', output='log',
             arguments=[name, '--controller-manager', '/controller_manager',
                        '--param-file', controllers_yaml])
        for name in ('joint_state_broadcaster', 'prbt_arm_controller')
    ]

    # Dos diccionarios por separado: prbt_parameters() tiene la lista
    # 'planning_pipelines' (la que lee move_group) y moveit_py.yaml el
    # parámetro 'planning_pipelines.pipeline_names' (el que lee MoveItPy).
    # ERROR TÍPICO: fusionarlos con dict.update(): la segunda clave pisa a la
    # primera y uno de los dos componentes se queda sin pipelines.
    # ERROR TÍPICO: poner aquí un name distinto del node_name de MoveItPy:
    # el nodo arranca sin parámetros y falla con «robot_description not found».
    demo = Node(
        package='m3_8_moveit_py', executable='moveit_demo', name='moveit_demo',
        output='screen', parameters=[params, moveit_py_params])

    rviz = Node(
        package='rviz2', executable='rviz2', output='log',
        # Configuración propia (escena y plan con rastro, cámara sobre el brazo):
        # la del PRBT apenas enseña la base del robot.
        arguments=['-d', os.path.join(
            get_package_share_directory('m3_8_moveit_py'), 'config', 'prbt_demo.rviz')],
        condition=IfCondition(LaunchConfiguration('rviz')),
        parameters=[{key: params[key] for key in (
            'robot_description', 'robot_description_semantic',
            'robot_description_kinematics', 'robot_description_planning')}])

    return LaunchDescription([
        DeclareLaunchArgument('rviz', default_value='false', description='Abrir RViz'),
        DeclareLaunchArgument('pipeline', default_value='ompl',
                              description='Pipeline de planificación: ompl o pilz'),
        DeclareLaunchArgument('planner_id', default_value='RRTConnectkConfigDefault',
                              description='Planificador: RRTConnectkConfigDefault, PTP, LIN...'),
        robot_state_publisher, ros2_control_node, *spawners, rviz,
        # Esperamos a que los controladores estén activos antes de planificar.
        TimerAction(period=5.0, actions=[demo]),
        RegisterEventHandler(OnProcessExit(
            target_action=demo, on_exit=[EmitEvent(event=Shutdown(reason='demo terminada'))])),
    ])
