"""
Reto del módulo 2.3: simulación + safety_stop + wanderer (C++).

Incluye ``m2_3_gazebo_cpp/launch/safety_sim.launch.py`` (Gazebo, robot, puente y
safety_stop) y añade ``wanderer``, que publica en ``/cmd_vel_in``.

Uso::

    ros2 launch m2_3_ej4_wanderer_cpp wander.launch.py
    ros2 launch m2_3_ej4_wanderer_cpp wander.launch.py gui:=false

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-ROS2-Launch-For-Large-Projects.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Incluye la simulación con safety_stop y añade wanderer."""
    # ERROR TÍPICO: IncludeLaunchDescription NO crea un ámbito propio: los
    # launch_arguments que le pasamos (y los argumentos que declara el launch
    # incluido) quedan en el contexto de ESTE launch y pisan las
    # LaunchConfiguration del mismo nombre que usemos después. GroupAction
    # (scoped=True por defecto) encierra la inclusión en su propio ámbito.
    sim = GroupAction([
        IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('m2_3_gazebo_cpp'), 'launch', 'safety_sim.launch.py']),
            launch_arguments={'gui': LaunchConfiguration('gui')}.items(),
        ),
    ])
    wanderer = Node(
        package='m2_3_ej4_wanderer_cpp',
        executable='wanderer',
        parameters=[{'use_sim_time': True}],
        output='screen',
    )
    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='true', description='Abrir Gazebo'),
        sim,
        wanderer,
    ])
