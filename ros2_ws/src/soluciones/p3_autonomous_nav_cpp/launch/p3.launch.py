"""
Launch del proyecto final P3: patrulla autónoma con Nav2 o EasyNav (versión C++).

Qué arranca:
1. El stack elegido con ``stack`` y la simulación (Gazebo + curso_robot):
   - ``nav2``: ``curso_navigation/launch/nav2.launch.py`` (mapa + AMCL + Nav2 + RViz).
   - ``easynav``: ``curso_navigation/launch/easynav.launch.py`` con el puente
     ``easynav_nav2_bridge``, que ofrece la misma acción ``navigate_to_pose``.
2. ``patrol_manager`` (nodo gestionado) con la ruta de ``patrol_file`` (por defecto,
   ``config/patrol.yaml`` del paquete). Con
   ``patrol_autostart:=true`` (por defecto) el launch lo configura y lo activa;
   con ``patrol_autostart:=false`` queda en unconfigured y se controla con ``ros2 lifecycle``.
3. (``record:=true``) un bag con el estado de la patrulla y los datos del robot,
   para analizar o repetir la misión después.

Uso::

    ros2 launch p3_autonomous_nav_cpp p3.launch.py                       # Nav2
    ros2 launch p3_autonomous_nav_cpp p3.launch.py stack:=easynav gui:=false
    ros2 launch p3_autonomous_nav_cpp p3.launch.py record:=true bag:=mision_1
    ros2 launch p3_autonomous_nav_cpp p3.launch.py patrol_file:=$PWD/mi_ruta.yaml
    ros2 service call /patrol_manager/pause std_srvs/srv/SetBool "{data: true}"

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Creating-Launch-Files.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, GroupAction
from launch.actions import IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.some_substitutions_type import SomeSubstitutionsType
from launch.substitutions import EqualsSubstitution, LaunchConfiguration
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import LifecycleNode
from launch_ros.substitutions import FindPackageShare

PACKAGE = 'p3_autonomous_nav_cpp'
# Topics del bag de la misión (record:=true).
TOPICS: list[SomeSubstitutionsType] = [
    '/patrol_status', '/cmd_vel', '/odom', '/tf', '/tf_static', '/clock', '/scan']


def generate_launch_description() -> LaunchDescription:
    """Describe el stack, la patrulla y la grabación opcional."""
    stack = LaunchConfiguration('stack')
    nav_launch = PathJoinSubstitution([FindPackageShare('curso_navigation'), 'launch'])
    # Anotación explícita: al mezclar textos y sustituciones, mypy inferiría
    # list[tuple[str, object]], que IncludeLaunchDescription no acepta.
    common: list[tuple[SomeSubstitutionsType, SomeSubstitutionsType]] = [
        ('sim', 'true'),
        ('gui', LaunchConfiguration('gui')),
        ('rviz', LaunchConfiguration('rviz'))]

    # Un GroupAction (con ámbito propio) por stack: los argumentos del include no
    # pisan los de este launch. Solo se arranca el que pide ``stack``.
    nav2 = GroupAction(
        [IncludeLaunchDescription(
            PathJoinSubstitution([nav_launch, 'nav2.launch.py']), launch_arguments=common)],
        condition=IfCondition(EqualsSubstitution(stack, 'nav2')))
    easynav = GroupAction(
        [IncludeLaunchDescription(
            PathJoinSubstitution([nav_launch, 'easynav.launch.py']),
            launch_arguments=common + [('nav2_bridge', 'true')])],
        condition=IfCondition(EqualsSubstitution(stack, 'easynav')))

    # LifecycleNode (y no Node) para que launch gestione sus transiciones.
    # ERROR TÍPICO: lanzarlo con Node; se queda en unconfigured y no patrulla.
    patrol = LifecycleNode(
        package=PACKAGE,
        executable='patrol_manager',
        name='patrol_manager',
        namespace='',
        parameters=[LaunchConfiguration('patrol_file')],
        autostart=LaunchConfiguration('patrol_autostart'),
        output='screen',
    )

    record_cmd: list[SomeSubstitutionsType] = [
        'ros2', 'bag', 'record', '--use-sim-time', '-o', LaunchConfiguration('bag'), '--topics']
    record = ExecuteProcess(
        cmd=record_cmd + TOPICS,
        output='screen',
        condition=IfCondition(LaunchConfiguration('record')),
    )

    return LaunchDescription([
        DeclareLaunchArgument('stack', default_value='nav2', choices=['nav2', 'easynav'],
                              description='Stack de navegación'),
        DeclareLaunchArgument('gui', default_value='true', description='Interfaz de Gazebo'),
        DeclareLaunchArgument('rviz', default_value='true', description='Abrir RViz'),
        # patrol_autostart y no autostart: nav2.launch.py ya tiene un autostart
        # (el de sus servidores), y lo recibiría también (ver patrol_file).
        DeclareLaunchArgument('patrol_autostart', default_value='true',
                              description='Configurar y activar patrol_manager al arrancar'),
        DeclareLaunchArgument('record', default_value='false', description='Grabar un bag'),
        # ERROR TÍPICO: llamarlo params_file. Los launch incluidos dentro de un
        # GroupAction ven los argumentos de este launch, y nav2.launch.py y
        # easynav.launch.py también tienen un params_file: recibirían la ruta
        # de la patrulla como configuración del stack y no arrancarían.
        DeclareLaunchArgument(
            'patrol_file',
            default_value=PathJoinSubstitution(
                [FindPackageShare(PACKAGE), 'config', 'patrol.yaml']),
            description='Ruta y parámetros de patrol_manager'),
        DeclareLaunchArgument('bag', default_value=['p3_', stack],
                              description='Carpeta del bag (no debe existir)'),
        nav2,
        easynav,
        record,
        patrol,
    ])
