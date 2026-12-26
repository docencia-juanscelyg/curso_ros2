"""
Localiza curso_robot en el mapa conocido con AMCL (módulo 3.1).

Qué arranca:
1. (``sim:=true``) La simulación de la fase 2, con el robot en (x, y, yaw).
2. ``map_server`` (nav2_map_server): carga el mapa (``map``) y lo publica en
   /map con QoS TRANSIENT_LOCAL.
3. ``amcl`` (nav2_amcl): filtro de partículas; publica /amcl_pose,
   /particle_cloud y la TF map -> odom. Su pose inicial son los argumentos
   x, y, yaw (por defecto, la pose de salida de la simulación).
4. ``lifecycle_manager_localization``: map_server y amcl son nodos gestionados
   (módulo 2.6); este nodo los configura y activa en orden.
5. (``rviz:=true``) RViz con ``rviz/localization.rviz``: la de Nav2 sin los paneles
   Navigation 2, Selector y Docking. Esos paneles esperan a servidores de Nav2
   que aquí no se lanzan (bt_navigator, controller_server...) y, en Lyrical,
   dejan RViz sin dibujar mientras esperan.

Uso::

    ros2 launch curso_navigation localization.launch.py
    ros2 launch curso_navigation localization.launch.py gui:=false rviz:=true
    # Pose inicial deliberadamente errónea (ejercicio 2 del módulo 3.1):
    ros2 launch curso_navigation localization.launch.py x:=-2.0 y:=1.0

Documentación:
    https://docs.nav2.org/lyrical/configuration_and_development/configuration_guide/others/configuring_amcl/
    https://docs.nav2.org/lyrical/configuration_and_development/configuration_guide/core_servers/configuring_lifecycle_manager/
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe la simulación (opcional), map_server, AMCL, su lifecycle manager y RViz."""
    nav_pkg = FindPackageShare('curso_navigation')
    use_sim_time = LaunchConfiguration('use_sim_time')
    params_file = LaunchConfiguration('params_file')

    # --- 1. Simulación (robot en la pose inicial de x, y, yaw) ---------------
    sim = GroupAction(
        condition=IfCondition(LaunchConfiguration('sim')),
        actions=[IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_robot_gazebo'), 'launch', 'sim.launch.py']),
            launch_arguments={
                'gui': LaunchConfiguration('gui'),
                'rviz': 'false',
                'x': LaunchConfiguration('sim_x'),
                'y': LaunchConfiguration('sim_y'),
                'yaw': LaunchConfiguration('sim_yaw'),
            }.items())])

    # --- 2. map_server -----------------------------------------------------
    map_server = Node(
        package='nav2_map_server',
        executable='map_server',
        name='map_server',
        output='screen',
        parameters=[params_file, {
            'yaml_filename': LaunchConfiguration('map'),
            'use_sim_time': use_sim_time,
        }],
    )

    # --- 3. AMCL -----------------------------------------------------------
    # Los argumentos de launch son texto: ParameterValue(..., value_type=float)
    # los convierte al tipo que AMCL declara.
    # ERROR TÍPICO: pasar '-3' como texto a un parámetro double → AMCL no
    # arranca con «parameter ... has invalid type».
    amcl = Node(
        package='nav2_amcl',
        executable='amcl',
        name='amcl',
        output='screen',
        parameters=[params_file, {
            'use_sim_time': use_sim_time,
            'initial_pose.x': ParameterValue(LaunchConfiguration('x'), value_type=float),
            'initial_pose.y': ParameterValue(LaunchConfiguration('y'), value_type=float),
            'initial_pose.yaw': ParameterValue(LaunchConfiguration('yaw'), value_type=float),
        }],
    )

    # --- 4. Lifecycle manager ---------------------------------------------
    # map_server y amcl arrancan en «unconfigured»: hasta que este nodo no
    # los activa no publican nada (ver máquina de estados del módulo 2.6).
    lifecycle_manager = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager',
        name='lifecycle_manager_localization',
        output='screen',
        parameters=[params_file, {'use_sim_time': use_sim_time}],
    )

    # --- 5. RViz -----------------------------------------------------------
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', PathJoinSubstitution([nav_pkg, 'rviz', 'localization.rviz'])],
        parameters=[{'use_sim_time': use_sim_time}],
        condition=IfCondition(LaunchConfiguration('rviz')),
    )

    return LaunchDescription([
        DeclareLaunchArgument('sim', default_value='true',
                              description='Lanzar también la simulación de Gazebo'),
        DeclareLaunchArgument('gui', default_value='true',
                              description='Abrir la interfaz de Gazebo (si sim:=true)'),
        DeclareLaunchArgument('rviz', default_value='true', description='Abrir RViz'),
        DeclareLaunchArgument('use_sim_time', default_value='true',
                              description='Usar el reloj /clock de la simulación'),
        DeclareLaunchArgument(
            'map',
            default_value=PathJoinSubstitution([nav_pkg, 'maps', 'curso_world.yaml']),
            description='Mapa (archivo .yaml de map_server)'),
        DeclareLaunchArgument(
            'params_file',
            default_value=PathJoinSubstitution([nav_pkg, 'config', 'amcl.yaml']),
            description='Parámetros de map_server, amcl y lifecycle manager'),
        DeclareLaunchArgument('x', default_value='-3.0',
                              description='Pose inicial de AMCL: x [m] (frame map)'),
        DeclareLaunchArgument('y', default_value='0.0',
                              description='Pose inicial de AMCL: y [m]'),
        DeclareLaunchArgument('yaw', default_value='0.0',
                              description='Pose inicial de AMCL: yaw [rad]'),
        DeclareLaunchArgument('sim_x', default_value='-3.0',
                              description='Pose REAL del robot en Gazebo: x [m]'),
        DeclareLaunchArgument('sim_y', default_value='0.0',
                              description='Pose REAL del robot en Gazebo: y [m]'),
        DeclareLaunchArgument('sim_yaw', default_value='0.0',
                              description='Pose REAL del robot en Gazebo: yaw [rad]'),
        sim,
        map_server,
        amcl,
        lifecycle_manager,
        rviz,
    ])
