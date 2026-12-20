"""
Simula DOS curso_robot en el mismo mundo de Gazebo, cada uno en su namespace (módulo 3.9).

Qué arranca:
1. Gazebo con el mundo indicado (una sola simulación para todos los robots).
2. Un puente para /clock, sin namespace: el reloj es común.
3. Por cada robot (``robot1`` y ``robot2``), dentro de su namespace:
   - robot_state_publisher con el URDF procesado con ``namespace:=robotN``,
     que prefija los topics de Gazebo del robot (robotN/scan, robotN/cmd_vel...).
   - ``ros_gz_sim create``, que lo inserta en el mundo con el nombre robotN.
   - ``ros_gz_bridge`` con config/bridge_namespaced.yaml y
     ``expand_gz_topic_names:=true``.

Resultado en ROS 2: /robot1/cmd_vel, /robot1/odom, /robot1/scan, /robot1/tf...
y lo mismo para robot2.

Árbol TF: cada robot tiene el SUYO en /robotN/tf y /robotN/tf_static, con los
nombres de frame de siempre (odom, base_footprint, laser_link...). Es la
solución que usa Nav2 para varios robots: la configuración de navegación de
un robot vale tal cual para el otro. La alternativa (un único /tf con frames
con prefijo, robot1/base_link, mediante el parámetro frame_prefix de
robot_state_publisher) permite ver todos los robots en un mismo árbol, pero
obliga a cambiar los frames en todos los archivos de configuración.

Uso::

    ros2 launch curso_robot_gazebo multi_robot.launch.py
    ros2 launch curso_robot_gazebo multi_robot.launch.py gui:=false

Documentación:
    https://gazebosim.org/docs/latest/ros2_launch_gazebo/
    https://github.com/ros-navigation/navigation2/blob/main/nav2_bringup/launch/cloned_multi_tb3_simulation_launch.py
"""

import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, GroupAction, Shutdown
from launch.conditions import IfCondition
from launch.substitutions import (
    Command, EnvironmentVariable, LaunchConfiguration, PathJoinSubstitution)
from launch_ros.actions import Node, PushROSNamespace
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare

# Robots de la simulación: (namespace, x, y, yaw). Para añadir un tercero basta
# con otra línea. Las posiciones están en metros, en el frame del mundo.
ROBOTS = [
    ('robot1', -3.0, 0.0, 0.0),
    ('robot2', 3.0, -1.0, 3.14),
]


def robot_actions(namespace: str, x: float, y: float, yaw: float) -> GroupAction:
    """Devuelve las acciones de un robot, encerradas en su namespace."""
    gazebo_pkg = FindPackageShare('curso_robot_gazebo')
    description_pkg = FindPackageShare('curso_robot_description')

    robot_description = ParameterValue(
        Command([
            'xacro ',
            PathJoinSubstitution([description_pkg, 'urdf', 'curso_robot.urdf.xacro']),
            ' use_gazebo:=true namespace:=', namespace,
        ]),
        value_type=str)

    # ERROR TÍPICO: no remapear /tf. TransformBroadcaster publica SIEMPRE en el
    # topic absoluto /tf (el namespace no le afecta): los dos robots mezclarían
    # sus base_link en un único árbol y TF2 saltaría de uno a otro.
    tf_remaps = [('/tf', 'tf'), ('/tf_static', 'tf_static')]

    return GroupAction([
        # PushROSNamespace: todos los nodos de este grupo van a /robotN y sus
        # nombres relativos (joint_states, robot_description...) también.
        PushROSNamespace(namespace),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{'robot_description': robot_description, 'use_sim_time': True}],
            remappings=tf_remaps,
        ),
        Node(
            package='ros_gz_sim',
            executable='create',
            arguments=[
                '-topic', f'/{namespace}/robot_description', '-name', namespace,
                '-x', str(x), '-y', str(y), '-z', '0.02', '-Y', str(yaw),
            ],
            output='screen',
        ),
        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            parameters=[{
                'config_file': PathJoinSubstitution(
                    [gazebo_pkg, 'config', 'bridge_namespaced.yaml']),
                # Antepone el namespace del nodo también a los topics de Gazebo:
                # scan -> /robot1/scan en los dos lados del puente.
                'expand_gz_topic_names': True,
                'use_sim_time': True,
            }],
            output='screen',
        ),
    ])


def generate_launch_description() -> LaunchDescription:
    """Describe Gazebo, el reloj y los robots."""
    gazebo_pkg = FindPackageShare('curso_robot_gazebo')
    world = LaunchConfiguration('world')
    gui = LaunchConfiguration('gui')

    # --- Gazebo: con interfaz o solo servidor ------------------------------
    # Se lanza ``gz sim`` directamente con ExecuteProcess, sin shell. El launch
    # oficial ros_gz_sim/gz_sim.launch.py lo arranca con ``shell=True``: el
    # proceso que vigila launch es ``sh``, y cuando el launch se cierra solo
    # (un Shutdown al acabar un experimento, un launch_testing) la señal llega a
    # ``sh`` pero no al servidor gz-sim-main, que queda huérfano y sigue
    # simulando. Sin shell, la señal llega al propio Gazebo.
    # ERROR TÍPICO: el siguiente launch arranca un segundo mundo con el mismo
    # nombre ("Another world of the same name is running") y el robot recibe
    # datos de dos simulaciones a la vez: localización y odometría sin sentido.
    # GZ_SIM_SYSTEM_PLUGIN_PATH incluye LD_LIBRARY_PATH (como hace gz_sim.launch.py)
    # para que Gazebo encuentre plugins instalados por ROS, como gz_ros2_control.
    gz_env = {'GZ_SIM_SYSTEM_PLUGIN_PATH': [
        EnvironmentVariable('GZ_SIM_SYSTEM_PLUGIN_PATH', default_value=''), os.pathsep,
        EnvironmentVariable('LD_LIBRARY_PATH', default_value='')]}
    # on_exit=Shutdown(): si se cierra Gazebo (o su ventana), termina todo el launch.
    # ERROR TÍPICO: olvidar -r; Gazebo arranca en pausa, el reloj no avanza y
    # los nodos con use_sim_time parecen colgados.
    # El servidor (-s) y la interfaz (-g) van en dos procesos: ``gz sim`` sin
    # -s ni -g crea los dos como hijos de un tercero que, al cerrar el launch,
    # no los termina. --headless-rendering: render sin pantalla, que basta para
    # que funcionen el lidar y la cámara aunque no haya interfaz.
    # Limitación conocida: ``gz sim -g`` abre la ventana en un proceso hijo
    # (gz-sim-gui-client) al que no reenvía la señal. Con Ctrl+C la recibe todo
    # el grupo y se cierra; si el launch termina solo con la interfaz abierta,
    # puede quedar la ventana (ya sin servidor): ciérrala a mano. Por eso los
    # experimentos automáticos usan gui:=false.
    gazebo_server = ExecuteProcess(
        cmd=['gz', 'sim', '-r', '-s', '--headless-rendering', world],
        name='gazebo', output='screen', additional_env=gz_env, on_exit=Shutdown())
    gazebo_gui = ExecuteProcess(
        cmd=['gz', 'sim', '-g'],
        name='gazebo_gui', output='screen', on_exit=Shutdown(),
        condition=IfCondition(gui))

    # Un único /clock para todos: el tiempo de la simulación es uno.
    clock_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='clock_bridge',
        arguments=['/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock'],
        output='screen',
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'world',
            default_value=PathJoinSubstitution([gazebo_pkg, 'worlds', 'curso_world.sdf']),
            description='Ruta del mundo SDF'),
        DeclareLaunchArgument(
            'gui', default_value='true', description='Abrir la interfaz de Gazebo'),
        gazebo_server,
        clock_bridge,
        *[robot_actions(*robot) for robot in ROBOTS],
        # La interfaz, al final: así los procesos comunes conservan su número
        # (gazebo-1, robot_state_publisher-2...) con y sin gui.
        gazebo_gui,
    ])
