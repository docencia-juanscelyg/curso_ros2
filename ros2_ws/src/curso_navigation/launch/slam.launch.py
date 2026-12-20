"""
Construye el mapa de curso_world con slam_toolbox (módulo 3.1).

Qué arranca:
1. (``sim:=true``) La simulación de la fase 2: Gazebo + curso_robot + puente
   (``curso_robot_gazebo/launch/sim.launch.py``).
2. slam_toolbox en modo online asíncrono, con ``config/slam_toolbox.yaml``,
   usando el launch oficial ``slam_toolbox/launch/online_async_launch.py``.
   Publica /map y la TF map -> odom.
3. (``rviz:=true``) RViz con ``rviz/slam.rviz`` (mapa, láser, robot y TF).

Para mover el robot mientras se construye el mapa::

    ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -p stamped:=true

Para guardar el mapa (en otra terminal)::

    ros2 run nav2_map_server map_saver_cli -f ~/mi_mapa --ros-args -p use_sim_time:=true

Uso::

    ros2 launch curso_navigation slam.launch.py
    ros2 launch curso_navigation slam.launch.py gui:=false rviz:=true
    ros2 launch curso_navigation slam.launch.py sim:=false   # robot real o simulación ya lanzada

Documentación:
    https://github.com/SteveMacenski/slam_toolbox
    https://docs.nav2.org/rolling/tutorials/general_tutorials/navigation2_with_slam/navigation2_with_slam/
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe la simulación (opcional), slam_toolbox y RViz."""
    nav_pkg = FindPackageShare('curso_navigation')
    use_sim_time = LaunchConfiguration('use_sim_time')

    # --- 1. Simulación -----------------------------------------------------
    # GroupAction delimita el ámbito de los argumentos del include.
    # ERROR TÍPICO (fase 2): sin GroupAction, launch_arguments={'rviz': 'false'}
    # sobrescribe el argumento «rviz» de ESTE launch y RViz nunca se abre.
    sim = GroupAction(
        condition=IfCondition(LaunchConfiguration('sim')),
        actions=[IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_robot_gazebo'), 'launch', 'sim.launch.py']),
            launch_arguments={
                'gui': LaunchConfiguration('gui'),
                'rviz': 'false',  # usamos nuestra propia configuración de RViz
            }.items())])

    # --- 2. slam_toolbox ---------------------------------------------------
    # Reutilizamos el launch oficial: crea el nodo como LifecycleNode y lo lleva
    # solo a «active» (autostart). Le pasamos nuestro archivo de parámetros.
    slam = GroupAction([IncludeLaunchDescription(
        PathJoinSubstitution(
            [FindPackageShare('slam_toolbox'), 'launch', 'online_async_launch.py']),
        launch_arguments={
            'slam_params_file': LaunchConfiguration('slam_params_file'),
            'use_sim_time': use_sim_time,
        }.items())])

    # --- 3. RViz -----------------------------------------------------------
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', PathJoinSubstitution([nav_pkg, 'rviz', 'slam.rviz'])],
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
            'slam_params_file',
            default_value=PathJoinSubstitution([nav_pkg, 'config', 'slam_toolbox.yaml']),
            description='Parámetros de slam_toolbox'),
        sim,
        slam,
        rviz,
    ])
