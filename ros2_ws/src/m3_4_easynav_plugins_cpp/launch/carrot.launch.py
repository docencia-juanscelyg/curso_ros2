"""
EasyNav para curso_robot con el CarrotController de este paquete.

Incluye curso_navigation/launch/easynav.launch.py y le pasa como
``overrides_file`` el archivo config/carrot.params.yaml, que solo cambia el
controlador: mapa, localizador y planificador siguen siendo los de la
configuración común. Acepta los mismos argumentos (gui, rviz, sim...).

Uso::

    ros2 launch m3_4_easynav_plugins_cpp carrot.launch.py
    ros2 launch m3_4_easynav_plugins_cpp carrot.launch.py gui:=false rviz:=true

Documentación:
    https://easynavigation.github.io/latest/developer_guide/design.html
"""

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Incluye easynav.launch.py con las anulaciones del CarrotController."""
    overrides = PathJoinSubstitution(
        [FindPackageShare('m3_4_easynav_plugins_cpp'), 'config', 'carrot.params.yaml'])
    # Sin GroupAction a propósito: queremos que los argumentos que el usuario da a
    # ESTE launch (gui, rviz...) lleguen al incluido.
    return LaunchDescription([
        IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_navigation'), 'launch', 'easynav.launch.py']),
            launch_arguments={'overrides_file': overrides}.items()),
    ])
