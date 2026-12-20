"""
Visualiza simple_robot (ejercicios 1 a 3 del módulo 2.2) en RViz.

Qué arranca:
- robot_state_publisher con el modelo elegido en ``model``: ``urdf`` (el
  URDF escrito a mano del ejercicio 1) o ``xacro`` (la versión con macros
  del ejercicio 2). Los dos describen el mismo robot.
- Una fuente de /joint_states (argumento ``joint_states``): ``gui``
  (deslizadores de joint_state_publisher_gui), ``jsp`` (ruedas en 0),
  ``spinner`` (wheel_spinner del módulo 2.2, ruedas girando) o ``none``.
- rviz2 (argumento ``rviz``).

Conceptos: Command + xacro, PythonExpression para elegir un archivo,
IfCondition + EqualsSubstitution (la alternativa no obsoleta a
LaunchConfigurationEquals en Rolling).

Uso::

    ros2 launch m2_2_ej1_simple_robot display.launch.py
    ros2 launch m2_2_ej1_simple_robot display.launch.py model:=xacro joint_states:=spinner

Documentación:
    https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Using-URDF-with-Robot-State-Publisher-py.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import (Command, EqualsSubstitution, LaunchConfiguration,
                                  PathJoinSubstitution, PythonExpression)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe robot_state_publisher, la fuente de joint_states y RViz."""
    pkg = FindPackageShare('m2_2_ej1_simple_robot')
    model = LaunchConfiguration('model')
    joint_states = LaunchConfiguration('joint_states')

    # Elegimos el archivo según el argumento 'model'. PythonExpression evalúa
    # la cadena al lanzar, cuando ya se conoce el valor del argumento.
    model_file = PathJoinSubstitution([pkg, 'urdf', PythonExpression([
        "'simple_robot.urdf' if '", model, "' == 'urdf' else 'simple_robot.urdf.xacro'"])])

    # xacro también acepta un URDF puro (lo devuelve tal cual), así que el
    # mismo Command sirve para los dos modelos.
    # ERROR TÍPICO: olvidar ParameterValue(value_type=str); launch intenta
    # leer el XML como YAML y falla.
    robot_description = ParameterValue(Command(['xacro ', model_file]), value_type=str)

    return LaunchDescription([
        DeclareLaunchArgument(
            'model', default_value='urdf', choices=['urdf', 'xacro'],
            description='Modelo: urdf (ejercicio 1) o xacro (ejercicio 2)'),
        DeclareLaunchArgument(
            'joint_states', default_value='gui', choices=['gui', 'jsp', 'spinner', 'none'],
            description='Quién publica /joint_states'),
        DeclareLaunchArgument('rviz', default_value='true', description='Abrir RViz'),

        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{'robot_description': robot_description}],
        ),
        Node(
            package='joint_state_publisher_gui',
            executable='joint_state_publisher_gui',
            condition=IfCondition(EqualsSubstitution(joint_states, 'gui')),
        ),
        Node(
            package='joint_state_publisher',
            executable='joint_state_publisher',
            condition=IfCondition(EqualsSubstitution(joint_states, 'jsp')),
        ),
        # Reutilizamos el nodo del ejemplo guiado: publica los mismos nombres
        # de joints (left_wheel_joint, right_wheel_joint) que tiene este robot.
        Node(
            package='m2_2_urdf_xacro_py',
            executable='wheel_spinner',
            condition=IfCondition(EqualsSubstitution(joint_states, 'spinner')),
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            arguments=['-d', PathJoinSubstitution([pkg, 'rviz', 'simple_robot.rviz'])],
            condition=IfCondition(LaunchConfiguration('rviz')),
        ),
    ])
