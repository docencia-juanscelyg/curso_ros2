r"""
Robot simulado del curso con el filtro de seguridad delante de /cmd_vel.

Qué arranca
- curso_robot_gazebo/sim.launch.py (Gazebo, puente y robot_state_publisher).
- safety_filter_node con use_sim_time: lee /cmd_vel_in y /scan y publica
  /cmd_vel, que es el topic que mueve el robot.
Teleopera publicando en /cmd_vel_in, por ejemplo::

    ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args \\
        -p stamped:=true -r cmd_vel:=cmd_vel_in

Uso::

    ros2 launch m2_8_testing_cpp safety_sim.launch.py
    ros2 launch m2_8_testing_cpp safety_sim.launch.py gui:=false

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Creating-Launch-Files.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe la simulación y el filtro."""
    # GroupAction (con ámbito propio por defecto) envuelve el include.
    # ERROR TÍPICO: incluir otro launch sin GroupAction. IncludeLaunchDescription
    # NO crea ámbito: los argumentos que declara o recibe el incluido (gui,
    # rviz, x...) sobrescriben los del launch padre que se llamen igual.
    sim = GroupAction([
        IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_robot_gazebo'), 'launch', 'sim.launch.py']),
            launch_arguments={'gui': LaunchConfiguration('gui')}.items()),
    ])
    safety = Node(
        package='m2_8_testing_cpp',
        executable='safety_filter_node',
        parameters=[{'use_sim_time': True}],
        output='screen',
    )
    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='true', description='Abrir Gazebo'),
        sim,
        safety,
    ])
