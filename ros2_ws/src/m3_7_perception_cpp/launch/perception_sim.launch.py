"""
Percepción con curso_robot en Gazebo: detector por color y filtro de nubes (módulo 3.7, C++).

Qué arranca:
- La simulación común (``curso_robot_gazebo/launch/sim.launch.py``) con la
  cámara RGB-D (``use_depth_camera:=true``) y el robot mirando al cilindro
  verde del mundo (x=-3, y=0, yaw=-1.107 rad).
- ``image_processor``: /camera/image_raw -> /detections y su imagen de depuración.
- ``cloud_filter``: /depth_camera/points -> /depth_camera/points_filtered.
- RViz con la imagen de depuración y las dos nubes (``rviz:=true``).

Uso::

    ros2 launch m3_7_perception_cpp perception_sim.launch.py
    ros2 launch m3_7_perception_cpp perception_sim.launch.py gui:=false rviz:=true

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-ROS2-Launch-For-Large-Projects.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

PACKAGE = 'm3_7_perception_cpp'


def generate_launch_description() -> LaunchDescription:
    """Incluye la simulación con cámara RGB-D y añade los dos nodos de percepción."""
    # GroupAction: el include no debe filtrar sus argumentos (rviz, gui...) a
    # este launch (ERROR TÍPICO visto en la fase 2).
    sim = GroupAction([
        IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_robot_gazebo'), 'launch', 'sim.launch.py']),
            # Lista de pares (nombre, valor): equivale a un dict.items(), pero
            # mypy acepta la mezcla de str y LaunchConfiguration sin quejarse.
            launch_arguments=[
                ('gui', LaunchConfiguration('gui')),
                ('use_depth_camera', 'true'),
                ('x', LaunchConfiguration('x')),
                ('y', LaunchConfiguration('y')),
                ('yaw', LaunchConfiguration('yaw')),
            ],
        ),
    ])

    # Los dos nodos con use_sim_time: sus logs y sus stamps van con el reloj de Gazebo.
    image_processor = Node(
        package=PACKAGE,
        executable='image_processor',
        parameters=[{'use_sim_time': True}],
        output='screen',
    )
    cloud_filter = Node(
        package=PACKAGE,
        executable='cloud_filter',
        parameters=[{'use_sim_time': True}],
        output='screen',
    )
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', PathJoinSubstitution(
            [FindPackageShare(PACKAGE), 'rviz', 'perception.rviz'])],
        parameters=[{'use_sim_time': True}],
        condition=IfCondition(LaunchConfiguration('rviz')),
    )

    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='true', description='Abrir Gazebo'),
        DeclareLaunchArgument('rviz', default_value='false', description='Abrir RViz'),
        DeclareLaunchArgument('x', default_value='-3.0', description='Posición inicial x [m]'),
        DeclareLaunchArgument('y', default_value='0.0', description='Posición inicial y [m]'),
        DeclareLaunchArgument(
            'yaw', default_value='-1.107', description='Orientación inicial [rad]'),
        sim,
        image_processor,
        cloud_filter,
        rviz,
    ])
