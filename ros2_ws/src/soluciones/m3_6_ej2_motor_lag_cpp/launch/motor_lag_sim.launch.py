"""
Solución del ejercicio 2 de 3.6: curso_robot con ros2_control y MotorLagHardware, sin Gazebo.

Igual que m3_6_ros2_control_cpp/launch/diffbot_sim.launch.py, con el argumento
``time_constant`` (s) que se pasa al xacro y de ahí al plugin.

Qué arranca:
1. robot_state_publisher con urdf/motor_lag.urdf.xacro (publica
   /robot_description y el TF de las partes fijas y de las ruedas).
2. ``ros2_control_node``: el controller_manager. Lee el URDF del topic
   /robot_description, carga el plugin de hardware del bloque <ros2_control> y
   ejecuta el bucle read() -> update() -> write() a 100 Hz.
3. Dos ``spawner``: joint_state_broadcaster (publica /joint_states) y
   diff_drive_controller (lee /cmd_vel y publica /odom y odom -> base_footprint).
4. RViz (opcional, ``rviz:=true``).

Los controladores se configuran con el MISMO archivo que en Gazebo
(curso_robot_description/config/ros2_control.yaml).

Uso::

    ros2 launch m3_6_ej2_motor_lag_cpp motor_lag_sim.launch.py time_constant:=0.5
    ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.2}}}"

Documentación:
    https://control.ros.org/rolling/doc/ros2_control/controller_manager/doc/userdoc.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe robot_state_publisher, el controller_manager, los spawner y RViz."""
    pkg = FindPackageShare('m3_6_ej2_motor_lag_cpp')
    controllers_file = PathJoinSubstitution(
        [FindPackageShare('curso_robot_description'), 'config', 'ros2_control.yaml'])

    robot_description = ParameterValue(
        Command([
            'xacro ', PathJoinSubstitution([pkg, 'urdf', 'motor_lag.urdf.xacro']),
            ' time_constant:=', LaunchConfiguration('time_constant')]),
        value_type=str)

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{'robot_description': robot_description}],
    )

    # El controller_manager se suscribe a ~/robot_description
    # (/controller_manager/robot_description): lo remapeamos al topic de
    # robot_state_publisher.
    # ERROR TÍPICO: pasarle robot_description como parámetro, como en versiones
    # antiguas de ros2_control. En Rolling lo ignora y se queda esperando con
    # "Waiting for data on 'robot_description' topic".
    controller_manager = Node(
        package='controller_manager',
        executable='ros2_control_node',
        parameters=[controllers_file],
        remappings=[('~/robot_description', '/robot_description')],
        output='screen',
    )

    joint_state_broadcaster_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster', '--param-file', controllers_file],
    )
    # Mismos remapeos que en Gazebo: el resto del curso habla con /cmd_vel y /odom.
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
    )

    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', PathJoinSubstitution(
            [FindPackageShare('m3_6_ros2_control_cpp'), 'rviz', 'diffbot_sim.rviz'])],
        condition=IfCondition(LaunchConfiguration('rviz')),
    )

    return LaunchDescription([
        DeclareLaunchArgument('rviz', default_value='false', description='Abrir RViz'),
        DeclareLaunchArgument(
            'time_constant', default_value='0.3',
            description='Constante de tiempo de los motores [s]'),
        robot_state_publisher,
        controller_manager,
        joint_state_broadcaster_spawner,
        diff_drive_spawner,
        rviz,
    ])
