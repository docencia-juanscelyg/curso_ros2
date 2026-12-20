"""
Experimento de latencia ping/pong en dos procesos (módulo 3.10, C++).

Arranca ``latency_pong`` y ``latency_ping`` con los mismos parámetros de QoS y,
cuando ``latency_ping`` termina (ha recogido todas las muestras), cierra el
launch entero: así el experimento se lanza con una sola orden y acaba solo.

Uso::

    ros2 launch m3_10_performance_cpp latency.launch.py
    ros2 launch m3_10_performance_cpp latency.launch.py payload_bytes:=1048576 \
        reliability:=best_effort samples:=2000 csv_path:=/tmp/rtt_cpp.csv

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-Event-Handlers.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    """Describe el par ping/pong y el cierre automático."""
    args = {
        'rate_hz': ('100.0', 'Frecuencia de envío [Hz]', float),
        'payload_bytes': ('1024', 'Tamaño de la carga útil [B]', int),
        'samples': ('1000', 'Muestras a medir (sin contar el calentamiento)', int),
        'warmup': ('50', 'Muestras iniciales descartadas', int),
        'reliability': ('reliable', 'reliable | best_effort', str),
        'depth': ('10', 'Profundidad de la cola (KEEP_LAST)', int),
        'csv_path': ('', 'CSV donde guardar las muestras (vacío: no se guarda)', str),
    }
    declared = [DeclareLaunchArgument(name, default_value=default, description=desc)
                for name, (default, desc, _) in args.items()]

    # ParameterValue con value_type: un argumento de launch siempre es texto; sin
    # el tipo, "1024" podría llegar como string y el nodo fallaría al declararlo.
    def param(name: str) -> ParameterValue:
        return ParameterValue(LaunchConfiguration(name), value_type=args[name][2])

    qos = {'reliability': param('reliability'), 'depth': param('depth')}
    pong = Node(
        package='m3_10_performance_cpp', executable='latency_pong',
        parameters=[qos], output='screen')
    ping = Node(
        package='m3_10_performance_cpp', executable='latency_ping',
        parameters=[qos, {name: param(name) for name in
                          ('rate_hz', 'payload_bytes', 'samples', 'warmup', 'csv_path')}],
        output='screen')

    # Cuando ping sale, apagamos el launch (y con él, pong).
    # ERROR TÍPICO: lanzar el experimento sin este manejador; pong sigue vivo y
    # el launch no termina nunca, así que un script que lo ejecute se queda colgado.
    shutdown_on_ping_exit = RegisterEventHandler(
        OnProcessExit(target_action=ping, on_exit=[EmitEvent(event=Shutdown())]))

    return LaunchDescription([*declared, pong, ping, shutdown_on_ping_exit])
