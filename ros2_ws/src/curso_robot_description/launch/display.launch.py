"""
Visualiza curso_robot en RViz sin simulador.

Qué arranca:
- robot_state_publisher: lee el URDF (generado con xacro) y publica en /tf y
  /tf_static la posición de cada link, y el modelo en /robot_description.
- Una fuente de /joint_states para las ruedas (argumento ``joint_states``):
  ``gui`` (joint_state_publisher_gui, con deslizadores), ``jsp`` (todo a 0)
  o ``none`` (otro nodo, por ejemplo wheel_spinner del módulo 2.2).
- rviz2 con una configuración que muestra el modelo y sus frames.

Conceptos: Command + xacro en un launch, ParameterValue(value_type=str),
argumentos con choices, IfCondition + EqualsSubstitution.

Uso::

    ros2 launch curso_robot_description display.launch.py
    ros2 launch curso_robot_description display.launch.py joint_states:=none rviz:=false

Documentación:
    https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Using-URDF-with-Robot-State-Publisher-py.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import (
    Command, EqualsSubstitution, LaunchConfiguration, PathJoinSubstitution)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe robot_state_publisher, la fuente de joint_states y RViz."""
    pkg = FindPackageShare('curso_robot_description')

    rviz = LaunchConfiguration('rviz')
    joint_states = LaunchConfiguration('joint_states')
    use_gazebo = LaunchConfiguration('use_gazebo')

    # xacro se ejecuta al lanzar: el resultado (texto XML) es el parámetro
    # robot_description. Los espacios de 'xacro ' y ' use_gazebo:=' son
    # necesarios porque Command concatena las piezas tal cual.
    # ERROR TÍPICO: no envolverlo en ParameterValue(value_type=str); launch
    # intenta interpretar el XML como YAML y falla con un error confuso.
    robot_description = ParameterValue(
        Command([
            'xacro ', PathJoinSubstitution([pkg, 'urdf', 'curso_robot.urdf.xacro']),
            ' use_gazebo:=', use_gazebo,
        ]),
        value_type=str)

    return LaunchDescription([
        DeclareLaunchArgument(
            'joint_states', default_value='gui', choices=['gui', 'jsp', 'none'],
            description='Quién publica /joint_states: gui, jsp o none (otro nodo)'),
        DeclareLaunchArgument('rviz', default_value='true', description='Abrir RViz'),
        DeclareLaunchArgument(
            'use_gazebo', default_value='false',
            description='Incluir en el URDF los sensores y sistemas de Gazebo'),

        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{'robot_description': robot_description}],
        ),
        Node(
            package='joint_state_publisher_gui',
            executable='joint_state_publisher_gui',
            # ERROR TÍPICO: usar LaunchConfigurationEquals, obsoleto en Rolling
            # (UserWarning al lanzar); la forma actual es IfCondition + EqualsSubstitution.
            condition=IfCondition(EqualsSubstitution(joint_states, 'gui')),
        ),
        Node(
            package='joint_state_publisher',
            executable='joint_state_publisher',
            condition=IfCondition(EqualsSubstitution(joint_states, 'jsp')),
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            arguments=['-d', PathJoinSubstitution([pkg, 'rviz', 'display.rviz'])],
            condition=IfCondition(rviz),
        ),
    ])
