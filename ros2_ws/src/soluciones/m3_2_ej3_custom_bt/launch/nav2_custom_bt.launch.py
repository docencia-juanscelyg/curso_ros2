"""
Nav2 con un behavior tree propio por defecto (solución del ejercicio 3 del módulo 3.2).

Incluye ``curso_navigation/launch/nav2.launch.py`` pero le pasa como
``params_file`` una copia de ``nav2_params.yaml`` reescrita al vuelo con
``RewrittenYaml`` (nav2_common): añade el parámetro
``bt_navigator.default_nav_to_pose_bt_xml`` con la ruta de
``behavior_trees/spin_then_navigate.xml``. Así no hay que duplicar las
cientos de líneas de nav2_params.yaml para cambiar un solo valor.

Uso::

    ros2 launch m3_2_ej3_custom_bt nav2_custom_bt.launch.py
    ros2 launch m3_2_ej3_custom_bt nav2_custom_bt.launch.py gui:=false rviz:=false

Documentación:
    https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare
from nav2_common.launch import RewrittenYaml


def generate_launch_description() -> LaunchDescription:
    """Describe Nav2 de curso_navigation con el BT propio."""
    bt_xml = PathJoinSubstitution(
        [FindPackageShare('m3_2_ej3_custom_bt'), 'behavior_trees', 'spin_then_navigate.xml'])

    # RewrittenYaml genera un YAML temporal: con la ruta completa
    # «nodo.ros__parameters.parámetro» añade la clave aunque no exista.
    # ERROR TÍPICO: escribir solo 'default_nav_to_pose_bt_xml': como la clave no
    # está en nav2_params.yaml, no hay nada que sustituir y se ignora en silencio.
    params = RewrittenYaml(
        source_file=PathJoinSubstitution(
            [FindPackageShare('curso_navigation'), 'config', 'nav2_params.yaml']),
        param_rewrites={'bt_navigator.ros__parameters.default_nav_to_pose_bt_xml': bt_xml},
        convert_types=True)

    nav2 = GroupAction([IncludeLaunchDescription(
        PathJoinSubstitution(
            [FindPackageShare('curso_navigation'), 'launch', 'nav2.launch.py']),
        launch_arguments={
            'params_file': params,
            'gui': LaunchConfiguration('gui'),
            'rviz': LaunchConfiguration('rviz'),
        }.items())])

    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='true', description='Interfaz de Gazebo'),
        DeclareLaunchArgument('rviz', default_value='true', description='Abrir RViz'),
        nav2,
    ])
