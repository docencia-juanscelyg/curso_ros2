"""
Arranca EasyNav para curso_robot (y, opcionalmente, la simulación y RViz).

Qué arranca:
1. (sim:=true) curso_robot_gazebo/launch/sim.launch.py: Gazebo + puente + robot.
2. ``easynav_system/system_main``: UN SOLO proceso con el SystemNode y sus nodos
   (sensors, maps_manager, localizer, planner, controller, recovery), configurado
   con un único archivo de parámetros. Arranca 5 s después, cuando el simulador ya
   publica /clock, /scan y /odom.
3. (nav2_bridge:=true) ``easynav_nav2_bridge/nav2_bridge_main``: servidor de la
   acción nav2_msgs/action/NavigateToPose en /navigate_to_pose, que reenvía los
   objetivos a EasyNav por /easynav_control (lo usa el módulo 3.5).
4. (rviz:=true) RViz con rviz/easynav.rviz.

Uso::

    ros2 launch curso_navigation easynav.launch.py
    ros2 launch curso_navigation easynav.launch.py gui:=false rviz:=true
    ros2 launch curso_navigation easynav.launch.py sim:=false   # robot ya en marcha
    ros2 launch curso_navigation easynav.launch.py nav2_bridge:=true
    ros2 launch curso_navigation easynav.launch.py params_file:=/ruta/a/params.yaml
    ros2 launch curso_navigation easynav.launch.py overrides_file:=/ruta/a/cambios.yaml

Documentación:
    https://easynavigation.github.io/latest/developer_guide/design.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.actions import TimerAction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe la simulación (opcional), EasyNav, el puente y RViz."""
    nav_pkg = FindPackageShare('curso_navigation')
    use_sim_time = ParameterValue(LaunchConfiguration('use_sim_time'), value_type=bool)

    # La simulación va dentro de un GroupAction: IncludeLaunchDescription NO
    # aísla sus argumentos, y sin el grupo el «rviz» que le pasamos (false, para
    # no abrir el RViz de sim.launch.py) sobrescribiría el nuestro.
    # ERROR TÍPICO: incluir sin GroupAction y ver que el RViz de EasyNav no se abre.
    sim = GroupAction(
        [IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_robot_gazebo'), 'launch', 'sim.launch.py']),
            launch_arguments={
                'gui': LaunchConfiguration('gui'),
                'rviz': 'false',
            }.items())],
        condition=IfCondition(LaunchConfiguration('sim')))

    # EasyNav entero en un proceso. Los parámetros del YAML se aplican a cada nodo
    # por su nombre (controller_node, localizer_node...); el diccionario con
    # use_sim_time se aplica a TODOS los nodos del proceso. La lista se aplica en
    # orden: overrides_file, después de params_file, sobrescribe solo lo que
    # contiene (p. ej., otro plugin de controlador) sin copiar todo el archivo.
    # EasyNav publica TwistStamped en «cmd_vel_stamped» (use_cmd_vel_stamped):
    # el remapeo lo lleva al /cmd_vel que escucha curso_robot.
    # ERROR TÍPICO: no remapear y ver el robot quieto con EasyNav «navegando».
    easynav = Node(
        package='easynav_system',
        executable='system_main',
        output='screen',
        parameters=[LaunchConfiguration('params_file'), LaunchConfiguration('overrides_file'),
                    {'use_sim_time': use_sim_time}],
        remappings=[('cmd_vel_stamped', 'cmd_vel')],
    )

    # Puente NavigateToPose: permite mandar a EasyNav con las herramientas de Nav2.
    bridge = Node(
        package='easynav_nav2_bridge',
        executable='nav2_bridge_main',
        output='screen',
        parameters=[{'use_sim_time': use_sim_time}],
        condition=IfCondition(LaunchConfiguration('nav2_bridge')),
    )

    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', LaunchConfiguration('rviz_config')],
        parameters=[{'use_sim_time': use_sim_time}],
        condition=IfCondition(LaunchConfiguration('rviz')),
    )

    return LaunchDescription([
        DeclareLaunchArgument('sim', default_value='true',
                              description='Lanzar también la simulación de Gazebo'),
        DeclareLaunchArgument('gui', default_value='true',
                              description='Abrir la interfaz de Gazebo (si sim:=true)'),
        DeclareLaunchArgument('rviz', default_value='false', description='Abrir RViz'),
        DeclareLaunchArgument('use_sim_time', default_value='true',
                              description='Usar el reloj de la simulación (/clock)'),
        DeclareLaunchArgument('nav2_bridge', default_value='false',
                              description='Lanzar el puente NavigateToPose de EasyNav'),
        DeclareLaunchArgument(
            'params_file',
            default_value=PathJoinSubstitution(
                [nav_pkg, 'config', 'easynav_costmap.params.yaml']),
            description='Archivo de parámetros de EasyNav'),
        DeclareLaunchArgument(
            'overrides_file',
            default_value=PathJoinSubstitution(
                [nav_pkg, 'config', 'easynav_overrides_empty.yaml']),
            description='Parámetros que se aplican encima de params_file'),
        DeclareLaunchArgument(
            'rviz_config',
            default_value=PathJoinSubstitution([nav_pkg, 'rviz', 'easynav.rviz']),
            description='Configuración de RViz'),
        sim,
        # Retraso: EasyNav necesita /clock, TF y /scan para configurarse.
        TimerAction(period=5.0, actions=[easynav, bridge]),
        rviz,
    ])
