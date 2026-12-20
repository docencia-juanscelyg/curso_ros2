r"""
Launch del proyecto P2: robot diferencial simulado (versión C++).

Qué arranca:
1. La simulación de curso_robot_gazebo (Gazebo + robot_state_publisher +
   spawn + ros_gz_bridge), sin su RViz.
2. collision_guard: nodo gestionado que filtra /cmd_vel_in -> /cmd_vel. Con
   ``autostart:=true`` (por defecto) el launch lo configura y lo activa.
3. obstacle_tracker: publica el obstáculo más cercano en odom.
4. RViz con la configuración del proyecto (láser, cámara, odometría y el
   marcador del obstáculo).
La teleoperación se lanza aparte, porque necesita una terminal interactiva::

    ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args \
        -p stamped:=true -r cmd_vel:=cmd_vel_in

Uso::

    ros2 launch p2_diff_robot_cpp p2.launch.py
    ros2 launch p2_diff_robot_cpp p2.launch.py gui:=false rviz:=false autostart:=false

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Creating-Launch-Files.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution, TextSubstitution
from launch_ros.actions import LifecycleNode, Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe la simulación, los dos nodos del proyecto y RViz."""
    pkg = FindPackageShare('p2_diff_robot_cpp')
    params = PathJoinSubstitution([pkg, 'config', 'p2.yaml'])

    # GroupAction (scoped=True por defecto) aísla los argumentos del launch
    # incluido. ERROR TÍPICO: incluir sin GroupAction. IncludeLaunchDescription
    # no crea un ámbito propio: el rviz:=false que se pasa a sim.launch.py
    # sobrescribiría el argumento rviz de ESTE launch y el RViz del proyecto
    # no arrancaría nunca.
    sim = GroupAction([IncludeLaunchDescription(
        PathJoinSubstitution([FindPackageShare('curso_robot_gazebo'), 'launch', 'sim.launch.py']),
        launch_arguments=[('gui', LaunchConfiguration('gui')),
                          ('rviz', TextSubstitution(text='false'))])])

    # LifecycleNode (y no Node) para que launch pueda gestionar sus
    # transiciones. autostart lo lleva a active al arrancar; con
    # autostart:=false queda en unconfigured y lo controlas con `ros2 lifecycle`.
    # ERROR TÍPICO: lanzar un nodo gestionado con Node; arranca, pero se queda
    # en unconfigured para siempre y no publica nada.
    guard = LifecycleNode(
        package='p2_diff_robot_cpp',
        executable='collision_guard',
        name='collision_guard',
        namespace='',
        parameters=[params],
        autostart=LaunchConfiguration('autostart'),
        output='screen',
    )

    tracker = Node(
        package='p2_diff_robot_cpp',
        executable='obstacle_tracker',
        parameters=[params],
        output='screen',
    )

    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', PathJoinSubstitution([pkg, 'rviz', 'p2.rviz'])],
        parameters=[{'use_sim_time': True}],
        condition=IfCondition(LaunchConfiguration('rviz')),
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'gui', default_value='true', description='Abrir la interfaz de Gazebo'),
        DeclareLaunchArgument('rviz', default_value='true', description='Abrir RViz'),
        DeclareLaunchArgument(
            'autostart', default_value='true',
            description='Configurar y activar collision_guard al arrancar'),
        sim,
        guard,
        tracker,
        rviz,
    ])
