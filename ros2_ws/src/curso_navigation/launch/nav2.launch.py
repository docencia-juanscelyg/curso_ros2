r"""
Navegación autónoma de curso_robot con Nav2 (módulo 3.2).

Qué arranca:
1. (``sim:=true``) La simulación de la fase 2.
2. La localización de ``localization.launch.py``: map_server con el mapa
   común + AMCL (pose inicial x, y, yaw) + su lifecycle manager.
3. La navegación de Nav2 con el launch oficial
   ``nav2_bringup/launch/navigation_launch.py`` y ``config/nav2_params.yaml``:
   controller_server, smoother_server, planner_server, route_server,
   behavior_server, bt_navigator, waypoint_follower, velocity_smoother,
   collision_monitor, docking_server y following_server; más nuestro
   lifecycle_manager_navigation, que los configura y activa.
4. (``rviz:=true``) RViz con ``rviz/nav2.rviz``: mapa, costmaps, plan,
   partículas de AMCL y el panel de Nav2 (botón «Nav2 Goal»).

Uso::

    ros2 launch curso_navigation nav2.launch.py
    ros2 launch curso_navigation nav2.launch.py gui:=false
    ros2 launch curso_navigation nav2.launch.py params_file:=/ruta/a/mis_params.yaml

Y para enviar un objetivo desde la terminal::

    ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose \
      "{pose: {header: {frame_id: map},
              pose: {position: {x: 3.5, y: -0.5}, orientation: {w: 1.0}}}}"

Documentación:
    https://docs.nav2.org/rolling/getting_started/
    https://docs.nav2.org/rolling/configuration_and_development/first_time_robot_setup_guide/
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe simulación, localización, Nav2 y RViz."""
    nav_pkg = FindPackageShare('curso_navigation')
    use_sim_time = LaunchConfiguration('use_sim_time')

    # --- 1 y 2. Simulación + localización -----------------------------------
    # Reutilizamos nuestro propio launch de localización (que ya sabe lanzar
    # la simulación). RViz lo abrimos aquí, una sola vez.
    localization = GroupAction([IncludeLaunchDescription(
        PathJoinSubstitution([nav_pkg, 'launch', 'localization.launch.py']),
        launch_arguments={
            'sim': LaunchConfiguration('sim'),
            'gui': LaunchConfiguration('gui'),
            'rviz': 'false',
            'use_sim_time': use_sim_time,
            'map': LaunchConfiguration('map'),
            # ERROR TÍPICO: no pasar params_file. GroupAction deja que el launch
            # incluido vea las configuraciones del padre, y el DeclareLaunchArgument
            # del hijo NO sustituye un valor que ya existe: localization.launch.py
            # recibiría nav2_params.yaml en lugar de amcl.yaml, y su lifecycle
            # manager moriría con «Parameter node_names not in overrides».
            # Por eso el archivo de localización tiene su propio argumento.
            'params_file': LaunchConfiguration('localization_params_file'),
            'x': LaunchConfiguration('x'),
            'y': LaunchConfiguration('y'),
            'yaw': LaunchConfiguration('yaw'),
            'sim_x': LaunchConfiguration('x'),
            'sim_y': LaunchConfiguration('y'),
            'sim_yaw': LaunchConfiguration('yaw'),
        }.items())])

    # --- 3. Navegación (launch oficial de nav2_bringup) ----------------------
    # use_keepout_zones / use_speed_zones a False: nuestro nav2_params.yaml no
    # tiene filtros de costmap (no hay máscaras de zonas).
    navigation = GroupAction([IncludeLaunchDescription(
        PathJoinSubstitution(
            [FindPackageShare('nav2_bringup'), 'launch', 'navigation_launch.py']),
        launch_arguments={
            'use_sim_time': use_sim_time,
            'params_file': LaunchConfiguration('params_file'),
            'autostart': 'true',
            'use_keepout_zones': 'False',
            'use_speed_zones': 'False',
        }.items())])

    # --- 3b. Lifecycle manager de la navegación -----------------------------
    # Nota de Rolling: en la rama main de Nav2, navigation_launch.py ya no
    # arranca un lifecycle manager; lo hace bringup_launch.py, con uno solo
    # (lifecycle_manager_nav2) para localización y navegación. Como aquí
    # incluimos navigation_launch.py por separado, lanzamos el nuestro con los
    # mismos nodos que get_lifecycle_nodes() de navigation_launch.py.
    # ERROR TÍPICO: olvidarlo. Todos los servidores quedan en «unconfigured»,
    # /navigate_to_pose no existe y no aparece ningún error.
    lifecycle_manager = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager',
        name='lifecycle_manager_navigation',
        output='screen',
        parameters=[{
            'use_sim_time': use_sim_time,
            'autostart': True,
            'bond_timeout': 4.0,
            'node_names': [
                'controller_server', 'smoother_server', 'planner_server',
                'route_server', 'behavior_server', 'velocity_smoother',
                'collision_monitor', 'bt_navigator', 'waypoint_follower',
                'docking_server', 'following_server',
            ],
        }],
    )

    # --- 4. RViz -----------------------------------------------------------
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', PathJoinSubstitution([nav_pkg, 'rviz', 'nav2.rviz'])],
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
            default_value=PathJoinSubstitution([nav_pkg, 'config', 'nav2_params.yaml']),
            description='Parámetros de navegación de Nav2'),
        DeclareLaunchArgument(
            'localization_params_file',
            default_value=PathJoinSubstitution([nav_pkg, 'config', 'amcl.yaml']),
            description='Parámetros de map_server, amcl y su lifecycle manager'),
        DeclareLaunchArgument('x', default_value='-3.0',
                              description='Pose inicial del robot (Gazebo y AMCL): x [m]'),
        DeclareLaunchArgument('y', default_value='0.0',
                              description='Pose inicial del robot: y [m]'),
        DeclareLaunchArgument('yaw', default_value='0.0',
                              description='Pose inicial del robot: yaw [rad]'),
        localization,
        navigation,
        lifecycle_manager,
        rviz,
    ])
