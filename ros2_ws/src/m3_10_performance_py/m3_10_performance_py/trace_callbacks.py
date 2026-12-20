"""
Duración de cada callback a partir de una traza de ros2_tracing (módulo 3.10, Python).

Qué hace
--------
Lee una traza LTTng grabada con ``ros2 trace`` o con la acción ``Trace`` de un
launch (``trace_latency.launch.py``), la procesa con ``tracetools_analysis``
y escribe una tabla Markdown con, para cada callback (timer o suscripción):
a quién pertenece, cuántas veces se ejecutó y su duración (media, p50, p99,
máximo), con las mismas estadísticas que ``latency_report``.

La latencia de ping/pong dice CUÁNTO tarda un mensaje; la traza dice DÓNDE se
va el tiempo: si un callback dura 5 ms, ningún ajuste de QoS bajará la
latencia por debajo de eso.

Cómo ejecutarlo
---------------
    ros2 launch m3_10_performance_cpp trace_latency.launch.py
    ros2 run m3_10_performance_py trace_callbacks ~/.ros/tracing/latency

La primera vez, ``tracetools_analysis`` convierte la traza a un archivo
``converted`` dentro del directorio (las siguientes lecturas son más rápidas).

Documentación oficial
---------------------
- Tutorial de ros2_tracing:
  https://docs.ros.org/en/rolling/Developer-Tools/Introspection-and-analysis/Tracing/ROS2-Tracing-Trace-and-Analyze.html
- tracetools_analysis: https://github.com/ros-tracing/tracetools_analysis
"""  # noqa: E501

import argparse
import pathlib
import sys

from m3_10_performance_py.latency_stats import summarize


def callback_table(trace_dir: pathlib.Path, procname_prefix: str = 'latency_') -> str:
    """
    Procesa la traza y devuelve la tabla de duraciones de los callbacks.

    Solo se analizan los eventos de procesos cuyo nombre empieza por
    procname_prefix ('' = todos).
    """
    # Importación diferida: el resto del paquete funciona aunque
    # tracetools_analysis no esté instalado (rosdep lo instala con este paquete).
    # tracetools_analysis no publica anotaciones de tipo: mypy no lo comprueba.
    from tracetools_analysis.loading import load_file  # type: ignore
    from tracetools_analysis.processor.ros2 import Ros2Handler  # type: ignore
    from tracetools_analysis.utils.ros2 import Ros2DataModelUtil  # type: ignore

    events = load_file(str(trace_dir), quiet=True)
    # Una sesión LTTng de usuario recoge TODOS los procesos ROS 2 del usuario,
    # no solo los del launch. Nos quedamos con los nuestros por su procname
    # (LTTng lo recorta a 15 caracteres).
    # ERROR TÍPICO: procesar la traza entera. Dos procesos pueden usar la
    # misma dirección de memoria para sus nodos o timers; tracetools_analysis
    # las confunde y falla con «TypeError: unhashable type: 'Series'».
    if procname_prefix:
        events = [e for e in events if str(e.get('procname', '')).startswith(procname_prefix)]
    handler = Ros2Handler.process(events, quiet=True)
    util = Ros2DataModelUtil(handler.data)

    lines = ['| Callback (propietario) | n | media | p50 | p99 | máx |',
             '|---|---|---|---|---|---|']
    for obj in util.get_callback_symbols():
        # get_callback_owner_info devuelve varias líneas (tipo, nodo, tid, topic
        # o periodo): las unimos para que quepan en una celda de la tabla.
        owner = (util.get_callback_owner_info(obj) or '[desconocido]').replace('\n', ', ')
        # Las suscripciones internas a /parameter_events no nos interesan.
        if '/parameter_events' in owner:
            continue
        durations = util.get_callback_durations(obj)['duration']
        ms = [d.total_seconds() * 1e3 for d in durations]
        s = summarize(ms)
        lines.append(f'| {owner} | {s.n} | {s.mean:.4f} | {s.p50:.4f} | '
                     f'{s.p99:.4f} | {s.maximum:.4f} |')
    return '\n'.join(lines)


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de la herramienta."""
    parser = argparse.ArgumentParser(description='Duración de callbacks de una traza.')
    parser.add_argument('trace_dir', type=pathlib.Path,
                        help='Directorio de la traza (p. ej. ~/.ros/tracing/latency)')
    parser.add_argument('--procname-prefix', default='latency_',
                        help="Analizar solo procesos cuyo nombre empiece así ('' = todos)")
    args = parser.parse_args(argv)
    trace_dir = args.trace_dir.expanduser()
    # ERROR TÍPICO: pasar la ruta entre comillas con ~ ('~/.ros/...'): la shell
    # no la expande. expanduser() lo arregla aquí.
    if not trace_dir.is_dir():
        print(f'No existe el directorio de traza {trace_dir}', file=sys.stderr)
        return 1
    print(callback_table(trace_dir, args.procname_prefix))
    return 0


if __name__ == '__main__':
    sys.exit(main())
