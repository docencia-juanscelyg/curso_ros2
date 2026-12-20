"""
EasyNav para curso_robot con el StraightLinePlanner (módulo 3.4, ejercicio 2).

Incluye curso_navigation/launch/easynav.launch.py y le pasa como
``overrides_file`` config/straight.params.yaml, que solo cambia el
planificador. Acepta los mismos argumentos (gui, rviz, sim...).

Uso::

    ros2 launch m3_4_ej2_straight_planner_cpp straight.launch.py gui:=false

Documentación:
    https://easynavigation.github.io/latest/developer_guide/design.html
"""

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Incluye easynav.launch.py con el planificador en línea recta."""
    overrides = PathJoinSubstitution(
        [FindPackageShare('m3_4_ej2_straight_planner_cpp'), 'config', 'straight.params.yaml'])
    return LaunchDescription([
        IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_navigation'), 'launch', 'easynav.launch.py']),
            launch_arguments={'overrides_file': overrides}.items()),
    ])
