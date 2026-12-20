"""
Experimento de latencia con traza LTTng de ros2_tracing (módulo 3.10, C++).

Hace lo mismo que ``latency.launch.py`` (ping/pong en dos procesos, cierre
automático al acabar) y, además, añade la acción ``Trace`` de
``tracetools_launch``: crea una sesión LTTng ANTES de arrancar los nodos y la
cierra al terminar el launch. La traza queda en ``~/.ros/tracing/<session_name>``
(``~/.ros/tracing/latency`` por defecto; la variable de entorno
``ROS_TRACE_DIR`` cambia la carpeta base).

Solo se activan los eventos de espacio de usuario ``ros2:*`` (los
tracepoints de rcl, rclcpp y rmw): no hace falta ser root. Los eventos del
kernel necesitarían el grupo ``tracing`` y el módulo de LTTng para el kernel.

Uso::

    ros2 run tracetools status            # debe responder «Tracing enabled»
    ros2 launch m3_10_performance_cpp trace_latency.launch.py samples:=2000
    ros2 run m3_10_performance_py trace_callbacks ~/.ros/tracing/latency

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Introspection-and-analysis/Tracing/ROS2-Tracing-Trace-and-Analyze.html
    https://github.com/ros2/ros2_tracing
"""  # noqa: E501

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare
from tracetools_launch.action import Trace


def generate_launch_description() -> LaunchDescription:
    """Describe la sesión de tracing y el experimento ping/pong."""
    # La acción Trace va la PRIMERA: así la sesión LTTng existe antes de que
    # arranquen los nodos y se registran sus eventos de inicialización (nombres
    # de nodos, topics y callbacks), sin los cuales el análisis no sabe a quién
    # pertenece cada callback.
    # ERROR TÍPICO: empezar a trazar con `ros2 trace` cuando los nodos ya están
    # en marcha; el análisis muestra los callbacks como «[desconocido]».
    trace = Trace(
        session_name=LaunchConfiguration('session_name'),
        events_ust=['ros2:*'],
        events_kernel=[],
    )
    experiment = IncludeLaunchDescription(
        PathJoinSubstitution(
            [FindPackageShare('m3_10_performance_cpp'), 'launch', 'latency.launch.py']),
        launch_arguments={
            'samples': LaunchConfiguration('samples'),
            'payload_bytes': LaunchConfiguration('payload_bytes'),
            'rate_hz': LaunchConfiguration('rate_hz'),
        }.items())
    return LaunchDescription([
        DeclareLaunchArgument('session_name', default_value='latency',
                              description='Nombre de la sesión LTTng (y de su carpeta)'),
        DeclareLaunchArgument('samples', default_value='1000'),
        DeclareLaunchArgument('payload_bytes', default_value='1024'),
        DeclareLaunchArgument('rate_hz', default_value='100.0'),
        trace,
        experiment,
    ])
