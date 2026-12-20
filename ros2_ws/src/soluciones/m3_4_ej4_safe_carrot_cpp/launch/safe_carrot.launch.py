"""
EasyNav para curso_robot con el SafeCarrotController (módulo 3.4, reto 4).

Incluye curso_navigation/launch/easynav.launch.py con ``overrides_file`` =
config/safe_carrot.params.yaml. Acepta los mismos argumentos (gui, rviz...).

Uso::

    ros2 launch m3_4_ej4_safe_carrot_cpp safe_carrot.launch.py gui:=false

Documentación:
    https://easynavigation.github.io/latest/developer_guide/design.html
"""

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Incluye easynav.launch.py con el controlador prudente."""
    overrides = PathJoinSubstitution(
        [FindPackageShare('m3_4_ej4_safe_carrot_cpp'), 'config', 'safe_carrot.params.yaml'])
    return LaunchDescription([
        IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_navigation'), 'launch', 'easynav.launch.py']),
            launch_arguments={'overrides_file': overrides}.items()),
    ])
