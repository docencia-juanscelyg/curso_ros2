"""
Experimento del módulo 3.5: simulación + stack de navegación + benchmark + bag.

Qué arranca:
1. El stack elegido con ``stack``, junto con la simulación (``sim:=true``) y sin
   ventanas por defecto:
   - ``nav2``: ``curso_navigation/launch/nav2.launch.py`` (mapa + AMCL + Nav2).
   - ``easynav``: ``curso_navigation/launch/easynav.launch.py`` con el puente
     ``easynav_nav2_bridge`` (``nav2_bridge:=true``), que ofrece la misma acción
     ``navigate_to_pose`` que Nav2.
2. ``nav_benchmark`` en Python o C++ (``language``), con la misma ruta y las mismas
   métricas para los dos stacks.
3. ``ros2 bag record`` de los resultados (``/benchmark/trials``) y de los datos
   en bruto (``/cmd_vel``, ``/odom``, ``/tf``, ``/tf_static``, ``/clock``).
Cuando el benchmark termina, el launch se cierra solo (y el bag queda cerrado
correctamente).

Para comparar variantes de un mismo stack, ``overrides_file`` pasa a EasyNav un
YAML con los parámetros que cambian, y ``label`` pone otra etiqueta a los
resultados (por defecto, el nombre del stack).

Uso::

    ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=nav2
    ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=easynav language:=cpp runs:=5
    ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=nav2 gui:=true rviz:=true
    ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=easynav \
        overrides_file:=$PWD/cambios.yaml label:=easynav_cambios bag:=bench_cambios
    ros2 run m3_5_benchmark_py analyze_benchmark bench_nav2_py bench_easynav_py --plot cmp.png

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-Event-Handlers.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, ExecuteProcess, GroupAction
from launch.actions import IncludeLaunchDescription, RegisterEventHandler
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.some_substitutions_type import SomeSubstitutionsType
from launch.substitutions import EqualsSubstitution, LaunchConfiguration
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

# Topics que se graban: resultados + datos en bruto para analizarlos después.
TOPICS: list[SomeSubstitutionsType] = [
    '/benchmark/trials', '/cmd_vel', '/odom', '/tf', '/tf_static', '/clock']


def generate_launch_description() -> LaunchDescription:
    """Describe el stack, el benchmark y la grabación."""
    stack = LaunchConfiguration('stack')
    language = LaunchConfiguration('language')
    nav_launch = PathJoinSubstitution([FindPackageShare('curso_navigation'), 'launch'])
    # Anotación explícita: al mezclar textos y sustituciones, mypy inferiría
    # list[tuple[str, object]], que IncludeLaunchDescription no acepta.
    common: list[tuple[SomeSubstitutionsType, SomeSubstitutionsType]] = [
        ('sim', 'true'),
        ('gui', LaunchConfiguration('gui')),
        ('rviz', LaunchConfiguration('rviz'))]

    # GroupAction (con ámbito propio) alrededor de cada include: así sus argumentos
    # (rviz, gui...) no pisan los de este launch (ERROR TÍPICO de la fase 2).
    # EqualsSubstitution en vez de LaunchConfigurationEquals, obsoleto en Rolling.
    nav2 = GroupAction(
        [IncludeLaunchDescription(
            PathJoinSubstitution([nav_launch, 'nav2.launch.py']), launch_arguments=common)],
        condition=IfCondition(EqualsSubstitution(stack, 'nav2')))
    easynav = GroupAction(
        [IncludeLaunchDescription(
            PathJoinSubstitution([nav_launch, 'easynav.launch.py']),
            launch_arguments=common + [
                ('nav2_bridge', 'true'),
                ('overrides_file', LaunchConfiguration('overrides_file'))])],
        condition=IfCondition(EqualsSubstitution(stack, 'easynav')))

    # El paquete del cliente se compone con la sustitución: m3_5_benchmark_py o _cpp.
    # Los dos ejecutables se llaman igual y aceptan los mismos parámetros.
    benchmark = Node(
        package=['m3_5_benchmark_', language],
        executable='nav_benchmark',
        parameters=[{
            'use_sim_time': True,
            'stack': LaunchConfiguration('label'),   # etiqueta de los resultados
            'runs': LaunchConfiguration('runs'),
            'start_delay': 10.0,
        }],
        output='screen',
    )

    # ros2 bag record como proceso: --use-sim-time estampa los mensajes con el
    # reloj de Gazebo, y -o fija la carpeta (bench_<stack>_<language> por defecto).
    # ERROR TÍPICO: olvidar --topics (obligatorio en Rolling para elegir topics).
    record_cmd: list[SomeSubstitutionsType] = [
        'ros2', 'bag', 'record', '--use-sim-time', '-o', LaunchConfiguration('bag'), '--topics']
    record = ExecuteProcess(
        cmd=record_cmd + TOPICS,
        output='screen',
        condition=IfCondition(LaunchConfiguration('record')),
    )

    # Cuando el benchmark termina, se cierra todo el launch: launch envía SIGINT a
    # cada proceso, y ros2 bag record cierra el bag (escribe metadata.yaml).
    shutdown_on_end = RegisterEventHandler(OnProcessExit(
        target_action=benchmark,
        on_exit=[EmitEvent(event=Shutdown(reason='benchmark terminado'))]))

    return LaunchDescription([
        DeclareLaunchArgument('stack', default_value='nav2',
                              choices=['nav2', 'easynav'], description='Stack de navegación'),
        DeclareLaunchArgument('language', default_value='py', choices=['py', 'cpp'],
                              description='Implementación del cliente de benchmark'),
        DeclareLaunchArgument('runs', default_value='3', description='Repeticiones de la ruta'),
        DeclareLaunchArgument('label', default_value=stack,
                              description='Etiqueta de los resultados (NavTrial.stack)'),
        DeclareLaunchArgument(
            'overrides_file',
            default_value=PathJoinSubstitution(
                [FindPackageShare('curso_navigation'), 'config', 'easynav_overrides_empty.yaml']),
            description='Solo EasyNav: parámetros que se aplican encima de los comunes'),
        DeclareLaunchArgument('gui', default_value='false', description='Interfaz de Gazebo'),
        DeclareLaunchArgument('rviz', default_value='false', description='Abrir RViz'),
        DeclareLaunchArgument('record', default_value='true', description='Grabar un bag'),
        DeclareLaunchArgument('bag', default_value=['bench_', stack, '_', language],
                              description='Carpeta del bag (no debe existir)'),
        nav2,
        easynav,
        record,
        benchmark,
        shutdown_on_end,
    ])
