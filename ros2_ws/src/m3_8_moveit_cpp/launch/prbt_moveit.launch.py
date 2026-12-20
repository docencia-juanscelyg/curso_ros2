"""
Arranca el brazo PRBT simulado con MoveIt 2: ros2_control + move_group (+ RViz).

Qué hace:
  - robot_state_publisher con el URDF del PRBT (moveit_resources_prbt_support).
  - ros2_control_node con hardware simulado (mock_components/GenericSystem) y
    los controladores joint_state_broadcaster y prbt_arm_controller.
  - move_group, el nodo central de MoveIt, con los planificadores OMPL y Pilz,
    la cinemática inversa IKFast del PRBT y el gestor de controladores simple.
  - RViz con el plugin MotionPlanning (opcional, rviz:=true). La configuración
    del PRBT (moveit_resources_prbt_moveit_config/launch/moveit.rviz) no lo
    trae, así que usamos la nuestra: config/prbt_motion_planning.rviz.

Conceptos de ROS 2 / MoveIt que demuestra:
  - Los parámetros que necesita move_group: robot_description (URDF),
    robot_description_semantic (SRDF), robot_description_kinematics,
    robot_description_planning (límites), pipelines de planificación y
    controladores de ejecución.
  - ros2_control con hardware simulado: el mismo launch serviría con el
    hardware real cambiando solo el plugin de la interfaz de hardware.

Cómo ejecutarlo:
  ros2 launch m3_8_moveit_cpp prbt_moveit.launch.py rviz:=true

Documentación oficial:
  https://moveit.picknik.ai/main/doc/concepts/move_group.html
"""

import os
import sys

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

# prbt_params.py está junto a este archivo (también una vez instalado).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prbt_params import CONFIG_PKG, prbt_parameters  # noqa: E402


def generate_launch_description() -> LaunchDescription:
    """Construye el launch del brazo con move_group."""
    params = prbt_parameters()
    controllers_yaml = os.path.join(
        get_package_share_directory(CONFIG_PKG), 'config', 'prbt_ros_controllers.yaml')
    # ERROR TÍPICO: abrir el moveit.rviz del PRBT esperando el panel
    # MotionPlanning: ese archivo solo trae PlanningScene y Trajectory.
    default_rviz = os.path.join(
        get_package_share_directory('m3_8_moveit_cpp'), 'config', 'prbt_motion_planning.rviz')

    rviz_arg = DeclareLaunchArgument(
        'rviz', default_value='false', description='Abrir RViz con el plugin MotionPlanning')
    # demo.launch.py lo cambia por config/prbt_demo.rviz (escena y plan, sin marcador).
    rviz_config_arg = DeclareLaunchArgument(
        'rviz_config', default_value=default_rviz, description='Configuración de RViz')

    robot_state_publisher = Node(
        package='robot_state_publisher', executable='robot_state_publisher',
        output='log', parameters=[{'robot_description': params['robot_description']}])

    # ros2_control lee el URDF del topic /robot_description (que publica
    # robot_state_publisher) y los controladores de prbt_ros_controllers.yaml.
    ros2_control_node = Node(
        package='controller_manager', executable='ros2_control_node',
        output='log', parameters=[controllers_yaml])

    # Los «spawners» piden al controller_manager que cargue y active cada
    # controlador; terminan en cuanto lo consiguen.
    spawners = [
        Node(package='controller_manager', executable='spawner', output='log',
             arguments=[name, '--controller-manager', '/controller_manager',
                        '--param-file', controllers_yaml])
        for name in ('joint_state_broadcaster', 'prbt_arm_controller')
    ]

    # publish_robot_description_semantic: move_group publica el SRDF en el
    # topic /robot_description_semantic (como robot_state_publisher hace con
    # el URDF). Así un cliente lanzado con «ros2 run», sin parámetros, puede
    # cargar el modelo del robot (ejercicio 2).
    move_group = Node(
        package='moveit_ros_move_group', executable='move_group',
        output='screen', parameters=[params, {'publish_robot_description_semantic': True}])

    # RViz necesita también URDF, SRDF y cinemática: el plugin MotionPlanning
    # carga su propio modelo del robot para dibujar y arrastrar el marcador.
    rviz = Node(
        package='rviz2', executable='rviz2', output='log',
        arguments=['-d', LaunchConfiguration('rviz_config')],
        condition=IfCondition(LaunchConfiguration('rviz')),
        parameters=[{key: params[key] for key in (
            'robot_description', 'robot_description_semantic',
            'robot_description_kinematics', 'robot_description_planning')},
            # ERROR TÍPICO: no decirle a RViz qué pipeline usar. El panel
            # MotionPlanning no pregunta a move_group: sin estos parámetros elige
            # «pilz» sin planificador y al pulsar Plan falla con
            # «planner ID '' does not exist».
            {'default_planning_pipeline': params['default_planning_pipeline'],
             'move_group.default_planning_pipeline': params['default_planning_pipeline']}])

    return LaunchDescription(
        [rviz_arg, rviz_config_arg, robot_state_publisher, ros2_control_node, *spawners,
         move_group, rviz])
