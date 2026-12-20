"""
Simulación de curso_robot en Gazebo con el filtro safety_stop (módulo 2.3, C++).

Qué arranca:
- La simulación común del curso (``curso_robot_gazebo/launch/sim.launch.py``):
  Gazebo, robot_state_publisher, el robot y ros_gz_bridge.
- ``safety_stop`` (de este paquete) con ``use_sim_time``: lee ``/scan`` y
  ``/cmd_vel_in`` y publica ``/cmd_vel``.

Las órdenes deben enviarse a ``/cmd_vel_in``; si se publican directamente en
``/cmd_vel``, el filtro no interviene.

Uso::

    ros2 launch m2_3_gazebo_cpp safety_sim.launch.py
    ros2 launch m2_3_gazebo_cpp safety_sim.launch.py gui:=false stop_distance:=0.8

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-ROS2-Launch-For-Large-Projects.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Incluye la simulación común y añade safety_stop."""
    # IncludeLaunchDescription reutiliza el launch de otro paquete sin copiarlo.
    # Reenviamos los argumentos que nos interesan; el resto toma su valor por defecto.
    # ERROR TÍPICO: IncludeLaunchDescription NO crea un ámbito propio: los
    # launch_arguments que le pasamos (y los argumentos que declara el launch
    # incluido) quedan en el contexto de ESTE launch y pisan las
    # LaunchConfiguration del mismo nombre que usemos después. GroupAction
    # (scoped=True por defecto) encierra la inclusión en su propio ámbito.
    sim = GroupAction([
        IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_robot_gazebo'), 'launch', 'sim.launch.py']),
            launch_arguments={
                'gui': LaunchConfiguration('gui'),
                'rviz': LaunchConfiguration('rviz'),
                'x': LaunchConfiguration('x'),
                'y': LaunchConfiguration('y'),
                'yaw': LaunchConfiguration('yaw'),
            }.items(),
        ),
    ])

    # ERROR TÍPICO: olvidar use_sim_time. El nodo mediría el tiempo con el reloj
    # del sistema y no con el de Gazebo: si la simulación va más lenta que el
    # tiempo real o está en pausa, scan_timeout se mediría mal, y los stamps que
    # pone en /cmd_vel no casarían con los del resto del sistema (TF, bags).
    safety_stop = Node(
        package='m2_3_gazebo_cpp',
        executable='safety_stop',
        parameters=[{
            'use_sim_time': True,
            'stop_distance': ParameterValue(
                LaunchConfiguration('stop_distance'), value_type=float),
        }],
        output='screen',
    )

    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='true', description='Abrir Gazebo'),
        DeclareLaunchArgument('rviz', default_value='false', description='Abrir RViz'),
        DeclareLaunchArgument('x', default_value='-3.0', description='Posición inicial x [m]'),
        DeclareLaunchArgument('y', default_value='0.0', description='Posición inicial y [m]'),
        DeclareLaunchArgument('yaw', default_value='0.0', description='Orientación inicial [rad]'),
        DeclareLaunchArgument(
            'stop_distance', default_value='0.5', description='Distancia de frenado [m]'),
        sim,
        safety_stop,
    ])
