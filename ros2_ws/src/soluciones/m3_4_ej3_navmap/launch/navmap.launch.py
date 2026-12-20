"""
EasyNav para curso_robot planificando sobre un NavMap (módulo 3.4, ejercicio 3).

Incluye curso_navigation/launch/easynav.launch.py con:

* ``overrides_file`` = config/navmap.params.yaml (gestor NavMap + A* de NavMap).
* ``rviz_config`` = rviz/navmap.rviz (muestra el NavMap en lugar del costmap).

Acepta los mismos argumentos que easynav.launch.py (gui, rviz, sim...).

Uso::

    ros2 launch m3_4_ej3_navmap navmap.launch.py
    ros2 launch m3_4_ej3_navmap navmap.launch.py gui:=false rviz:=true

Documentación:
    https://easynavigation.github.io/latest/howtos/navmap_navigating.html
"""

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Incluye easynav.launch.py con la configuración de NavMap."""
    share = FindPackageShare('m3_4_ej3_navmap')
    # Sin GroupAction a propósito: los argumentos que el usuario da a ESTE
    # launch (gui, rviz...) deben llegar al incluido.
    return LaunchDescription([
        IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_navigation'), 'launch', 'easynav.launch.py']),
            launch_arguments={
                'overrides_file': PathJoinSubstitution([share, 'config', 'navmap.params.yaml']),
                'rviz_config': PathJoinSubstitution([share, 'rviz', 'navmap.rviz']),
            }.items()),
    ])
