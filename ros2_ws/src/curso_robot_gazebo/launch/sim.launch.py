"""
Simula curso_robot en Gazebo y lo conecta con ROS 2.

Qué arranca:
1. Gazebo (``gz sim``) con el mundo indicado, ya en marcha (``-r``): el
   servidor, con render sin pantalla (basta para el lidar y la cámara), y la
   interfaz gráfica como otro proceso, salvo con ``gui:=false``.
2. robot_state_publisher con el URDF de curso_robot_description procesado con
   ``use_gazebo:=true`` (incluye sensores y sistemas de Gazebo).
3. ``ros_gz_sim create``: lee /robot_description e inserta el robot en el mundo.
4. ``ros_gz_bridge``: cruza los topics de config/bridge.yaml.
5. RViz (opcional, ``rviz:=true``).
Todos los nodos ROS usan ``use_sim_time``: su reloj es el /clock de Gazebo.

Opciones de la fase 3 (desactivadas por defecto):

- ``use_ros2_control:=true`` (módulo 3.6): las ruedas las mueve ros2_control
  (gz_ros2_control + diff_drive_controller + joint_state_broadcaster) en vez
  del sistema DiffDrive de Gazebo. Los topics ROS son los mismos (/cmd_vel
  TwistStamped, /odom, /tf, /joint_states); el puente usa
  config/bridge_sensors.yaml y dos ``spawner`` activan los controladores.
- ``use_depth_camera:=true`` (módulo 3.7): añade la cámara RGB-D y sus topics
  /depth_camera/{image,depth_image,points,camera_info}.

Uso::

    ros2 launch curso_robot_gazebo sim.launch.py
    ros2 launch curso_robot_gazebo sim.launch.py gui:=false rviz:=true x:=-3.0 yaw:=1.57
    ros2 launch curso_robot_gazebo sim.launch.py use_ros2_control:=true use_depth_camera:=true

Documentación:
    https://gazebosim.org/docs/latest/ros2_launch_gazebo/
"""

import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, RegisterEventHandler, Shutdown
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import OnProcessExit
from launch.substitutions import (
    Command, EnvironmentVariable, LaunchConfiguration, PathJoinSubstitution)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe Gazebo, el robot, el puente y RViz."""
    gazebo_pkg = FindPackageShare('curso_robot_gazebo')
    description_pkg = FindPackageShare('curso_robot_description')

    world = LaunchConfiguration('world')
    gui = LaunchConfiguration('gui')

    robot_description = ParameterValue(
        Command([
            'xacro ',
            PathJoinSubstitution([description_pkg, 'urdf', 'curso_robot.urdf.xacro']),
            ' use_gazebo:=true',
            ' use_ros2_control:=', LaunchConfiguration('use_ros2_control'),
            ' use_depth_camera:=', LaunchConfiguration('use_depth_camera'),
        ]),
        value_type=str)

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

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{'robot_description': robot_description, 'use_sim_time': True}],
    )

    # create espera a que alguien publique /robot_description (robot_state_publisher
    # lo hace con durabilidad transient local, así que no importa quién arranque antes).
    spawn = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-topic', 'robot_description', '-name', 'curso_robot',
            '-x', LaunchConfiguration('x'), '-y', LaunchConfiguration('y'),
            '-z', '0.02', '-Y', LaunchConfiguration('yaw'),
        ],
        output='screen',
    )

    # Puente: en el modo por defecto cruza también cmd_vel, odom, tf y
    # joint_states (config/bridge.yaml); con ros2_control, solo el reloj y los
    # sensores (config/bridge_sensors.yaml), porque el resto ya está en ROS 2.
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        parameters=[{
            'config_file': PathJoinSubstitution([gazebo_pkg, 'config', 'bridge.yaml']),
            'use_sim_time': True,
        }],
        output='screen',
        condition=UnlessCondition(LaunchConfiguration('use_ros2_control')),
    )
    bridge_ros2_control = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        parameters=[{
            'config_file': PathJoinSubstitution([gazebo_pkg, 'config', 'bridge_sensors.yaml']),
            'use_sim_time': True,
        }],
        output='screen',
        condition=IfCondition(LaunchConfiguration('use_ros2_control')),
    )
    # Cámara RGB-D (módulo 3.7): un segundo puente solo para sus topics.
    bridge_depth = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='depth_camera_bridge',
        parameters=[{
            'config_file': PathJoinSubstitution(
                [gazebo_pkg, 'config', 'bridge_depth_camera.yaml']),
            'use_sim_time': True,
        }],
        output='screen',
        condition=IfCondition(LaunchConfiguration('use_depth_camera')),
    )

    # ros2_control (módulo 3.6): el controller_manager vive dentro de Gazebo
    # (gz_ros2_control) y aparece cuando se crea el robot. Los spawner cargan y
    # activan los controladores; se encadenan con OnProcessExit para no pedir
    # nada al controller_manager antes de que exista.
    # diff_drive_controller escucha en ~/cmd_vel y publica ~/odom: los remapeamos
    # a /cmd_vel y /odom para que el resto del curso no note la diferencia.
    # ERROR TÍPICO: no pasar --param-file. gz_ros2_control solo entrega el YAML
    # al controller_manager; el controlador arrancaría con wheel_separation = 0
    # y fallaría ("doesn't comply with floating point range").
    controllers_file = PathJoinSubstitution(
        [description_pkg, 'config', 'ros2_control.yaml'])
    joint_state_broadcaster_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster', '--param-file', controllers_file],
        output='screen',
    )
    diff_drive_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=[
            'diff_drive_controller',
            '--param-file', controllers_file,
            '--controller-ros-args',
            '-r /diff_drive_controller/cmd_vel:=/cmd_vel '
            '-r /diff_drive_controller/odom:=/odom',
        ],
        output='screen',
    )
    start_controllers = RegisterEventHandler(
        OnProcessExit(
            target_action=spawn,
            on_exit=[joint_state_broadcaster_spawner, diff_drive_spawner]),
        condition=IfCondition(LaunchConfiguration('use_ros2_control')),
    )

    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', PathJoinSubstitution([gazebo_pkg, 'rviz', 'sim.rviz'])],
        parameters=[{'use_sim_time': True}],
        condition=IfCondition(LaunchConfiguration('rviz')),
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'world',
            default_value=PathJoinSubstitution([gazebo_pkg, 'worlds', 'curso_world.sdf']),
            description='Ruta del mundo SDF'),
        DeclareLaunchArgument(
            'gui', default_value='true', description='Abrir la interfaz de Gazebo'),
        DeclareLaunchArgument('rviz', default_value='false', description='Abrir RViz'),
        DeclareLaunchArgument('x', default_value='-3.0', description='Posición inicial x [m]'),
        DeclareLaunchArgument('y', default_value='0.0', description='Posición inicial y [m]'),
        DeclareLaunchArgument('yaw', default_value='0.0', description='Orientación inicial [rad]'),
        DeclareLaunchArgument(
            'use_ros2_control', default_value='false',
            description='Mover las ruedas con ros2_control (módulo 3.6)'),
        DeclareLaunchArgument(
            'use_depth_camera', default_value='false',
            description='Añadir la cámara RGB-D (módulo 3.7)'),
        gazebo_server,
        robot_state_publisher,
        spawn,
        bridge,
        bridge_ros2_control,
        bridge_depth,
        start_controllers,
        rviz,
        # La interfaz, al final: así los procesos comunes conservan su número
        # (gazebo-1, robot_state_publisher-2...) con y sin gui.
        gazebo_gui,
    ])
