"""
Analiza los bags del benchmark y compara stacks (módulo 3.5, Python).

Qué hace
--------
Lee los mensajes ``m3_5_benchmark_interfaces/msg/NavTrial`` del topic
``/benchmark/trials`` de uno o varios bags, los agrupa por stack (``nav2``,
``easynav``...) y por lenguaje del cliente, y:

1. imprime una tabla con la tasa de éxito y la media ± desviación típica de cada
   métrica (solo de los intentos con éxito, salvo la tasa de éxito);
2. si se pide con ``--plot``, guarda una figura PNG con un punto por intento
   (y la media) para cada métrica, grupo y, en tiempo y distancia, objetivo;
3. si se pide con ``--csv``, vuelca todos los intentos en un CSV.

No necesita que ROS esté «en marcha» (no crea nodos): solo lee archivos. Por eso
se puede ejecutar en otra máquina con los bags copiados, que es justo lo que hace
reproducible un experimento.

Conceptos de ROS 2 que demuestra
--------------------------------
- Lectura de bags con ``rosbag2_py`` (``SequentialReader``, ``StorageFilter``,
  ``read_next_ext``) y deserialización con ``rclpy.serialization``.
- Análisis posterior (*offline*) de experimentos grabados.

Cómo ejecutarlo
---------------
    ros2 run m3_5_benchmark_py analyze_benchmark bags/nav2_py bags/easynav_py
        --plot comparativa.png --csv intentos.csv       (todo en una línea)

Documentación oficial
---------------------
- rosbag2 (grabar, reproducir y leer bags):
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.html
- Matplotlib:
  https://matplotlib.org/stable/
"""  # noqa: E501

import argparse
import csv
import statistics
import sys

from m3_5_benchmark_interfaces.msg import NavTrial
from rclpy.serialization import deserialize_message
import rosbag2_py

TOPIC = '/benchmark/trials'

# Métricas que se resumen y dibujan: (campo de NavTrial, título, unidad, factor).
METRICS = [
    ('duration', 'Tiempo hasta el objetivo', 's', 1.0),
    ('path_length', 'Distancia recorrida', 'm', 1.0),
    ('reaction_latency', 'Latencia de reacción', 'ms', 1000.0),
    ('final_error', 'Error final de posición', 'cm', 100.0),
    ('mean_abs_linear_acc', 'Suavidad: |Δv/Δt| medio', 'm/s²', 1.0),
    ('mean_abs_angular_acc', 'Suavidad: |Δω/Δt| medio', 'rad/s²', 1.0),
    ('cmd_period_mean', 'Periodo medio de /cmd_vel', 'ms', 1000.0),
    ('cmd_period_max', 'Periodo máximo de /cmd_vel', 'ms', 1000.0),
]


def read_trials(bag: str) -> list[NavTrial]:
    """Devuelve los NavTrial grabados en un bag (lista vacía si no hay)."""
    reader = rosbag2_py.SequentialReader()
    # storage_id vacío: rosbag2 detecta el formato (MCAP por defecto en Rolling).
    reader.open(rosbag2_py.StorageOptions(uri=bag, storage_id=''),
                rosbag2_py.ConverterOptions('', ''))
    # El filtro evita deserializar /cmd_vel, /odom, /tf... que no necesitamos.
    reader.set_filter(rosbag2_py.StorageFilter(topics=[TOPIC]))
    trials = []
    while reader.has_next():
        # read_next_ext() sustituye a read_next(), obsoleto en Rolling.
        _topic, data, _recv_ns, _send_ns = reader.read_next_ext()
        trials.append(deserialize_message(data, NavTrial))
    return trials


def summarize(trials: list[NavTrial]) -> dict[str, list[float]]:
    """Agrupa los valores de cada métrica de los intentos con éxito."""
    ok = [t for t in trials if t.success]
    values: dict[str, list[float]] = {}
    for name, _title, _unit, factor in METRICS:
        # Los valores -1 significan «no disponible» (p. ej. sin TF): se excluyen.
        values[name] = [getattr(t, name) * factor for t in ok if getattr(t, name) >= 0.0]
    return values


def fmt(values: list[float]) -> str:
    """Formatea media ± desviación típica (o '—' si no hay datos)."""
    if not values:
        return '—'
    if len(values) == 1:
        return f'{values[0]:.2f}'
    return f'{statistics.mean(values):.2f} ± {statistics.stdev(values):.2f}'


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de ``ros2 run m3_5_benchmark_py analyze_benchmark``."""
    parser = argparse.ArgumentParser(description='Compara stacks a partir de bags del benchmark.')
    parser.add_argument(
        'bags', nargs='+', help='carpetas de bags grabadas por benchmark.launch.py')
    parser.add_argument('--plot', help='guardar una figura PNG con la comparativa')
    parser.add_argument('--csv', help='volcar todos los intentos en un CSV')
    opts = parser.parse_args(argv)

    groups: dict[str, list[NavTrial]] = {}
    for bag in opts.bags:
        try:
            trials = read_trials(bag)
        except RuntimeError as ex:
            # ERROR TÍPICO: pasar la ruta de un archivo .mcap en vez de la carpeta
            # del bag, o un bag que se cortó sin cerrar (falta metadata.yaml).
            print(f'No se pudo abrir {bag}: {ex}', file=sys.stderr)
            return 1
        if not trials:
            print(f'Aviso: {bag} no contiene mensajes en {TOPIC}', file=sys.stderr)
        for t in trials:
            groups.setdefault(f'{t.stack} ({t.language})', []).append(t)
    if not groups:
        print('No hay intentos que analizar.', file=sys.stderr)
        return 1

    # --- Tabla Markdown (se puede pegar tal cual en la documentación) --------
    names = sorted(groups)
    print('| Métrica | ' + ' | '.join(names) + ' |')
    print('|---|' + '---|' * len(names))
    row = []
    for n in names:
        ok = sum(1 for t in groups[n] if t.success)
        row.append(f'{ok}/{len(groups[n])} ({100.0 * ok / len(groups[n]):.0f} %)')
    print('| Éxito | ' + ' | '.join(row) + ' |')
    summaries = {n: summarize(groups[n]) for n in names}
    for name, title, unit, _f in METRICS:
        # ERROR TÍPICO: una barra vertical dentro de una celda (|Δv/Δt|) parte la
        # fila de una tabla Markdown en dos celdas. Se escapa con \|.
        cell = title.replace('|', '\\|')
        print(f'| {cell} [{unit}] | ' + ' | '.join(fmt(summaries[n][name]) for n in names) + ' |')

    if opts.csv:
        fields = [f for f in NavTrial.get_fields_and_field_types() if f != 'header']
        with open(opts.csv, 'w', newline='', encoding='utf-8') as fh:
            writer = csv.writer(fh)
            writer.writerow(fields)
            for n in names:
                for t in groups[n]:
                    writer.writerow([getattr(t, f) for f in fields])
        print(f'CSV guardado en {opts.csv}')

    if opts.plot:
        plot(groups, names, opts.plot)
        print(f'Figura guardada en {opts.plot}')
    return 0


def plot(groups: dict[str, list[NavTrial]], names: list[str], path: str) -> None:
    """Dibuja un punto por intento con éxito (y la media) por métrica y lo guarda en PNG."""
    # Importamos matplotlib aquí y con el backend Agg (sin ventana): así el
    # script funciona en un servidor o en CI, sin pantalla.
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    # Color = stack (azul, naranja, verde azulado, en este orden y nunca más de
    # tres: con más, los colores dejan de distinguirse bien para todos los lectores).
    # Forma = lenguaje del cliente. Así la identidad nunca depende solo del color.
    palette = ['#257de0', '#f47230', '#00b894']
    stacks = list(dict.fromkeys(n.split(' (')[0] for n in names))
    color = {s: palette[i] if i < len(palette) else '#666666' for i, s in enumerate(stacks)}
    marker = {'py': 'o', 'cpp': 'D'}
    ink, ink2, grid = '#191919', '#666666', '#e6e6e6'

    def style(name: str) -> dict:
        stack, lang = name.split(' (')[0], name.split('(')[-1].rstrip(')')
        return {'color': color[stack], 'marker': marker.get(lang, 's'),
                'edgecolors': 'white', 'linewidths': 0.8, 's': 40, 'zorder': 3}

    def points(ax, x0: float, values: list[float], name: str) -> None:
        # Puntos repartidos en horizontal (sin aleatoriedad) y una raya en la media.
        n = len(values)
        xs = [x0 + (k - (n - 1) / 2) * 0.03 for k in range(n)]
        ax.scatter(xs, values, **style(name))
        if values:
            m = statistics.mean(values)
            ax.plot([x0 - 0.15, x0 + 0.15], [m, m], color=ink, linewidth=1.5, zorder=4)

    ok = {n: [t for t in groups[n] if t.success] for n in names}
    goals = sorted({t.goal_index for n in names for t in ok[n]})
    width = 0.8 / max(len(names), 1)

    fig, axes = plt.subplots(2, 4, figsize=(16, 7.5))
    for ax, (field, title, unit, factor) in zip(axes.flat, METRICS):
        if field in ('duration', 'path_length'):
            # Tiempo y distancia dependen sobre todo del objetivo: se separan por
            # objetivo para que la dispersión que se ve sea la del stack.
            for g in goals:
                for k, n in enumerate(names):
                    vals = [getattr(t, field) * factor for t in ok[n] if t.goal_index == g]
                    points(ax, g + (k - (len(names) - 1) / 2) * width, vals, n)
            ax.set_xticks(goals, [f'objetivo {g + 1}' for g in goals])
        else:
            for k, n in enumerate(names):
                vals = [getattr(t, field) * factor for t in ok[n] if getattr(t, field) >= 0.0]
                points(ax, k, vals, n)
            ax.set_xticks(range(len(names)), [n.replace(' (', '\n(') for n in names])
        ax.set_title(f'{title} [{unit}]', fontsize=10, color=ink)
        ax.tick_params(colors=ink2, labelsize=9)
        ax.grid(axis='y', color=grid, linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ('top', 'right'):
            ax.spines[side].set_visible(False)
        for side in ('left', 'bottom'):
            ax.spines[side].set_color(grid)

    handles = [Line2D([], [], linestyle='', markeredgecolor='white', markersize=8,
                      color=style(n)['color'], marker=style(n)['marker'], label=n)
               for n in names]
    handles.append(Line2D([], [], color=ink, linewidth=1.5, label='media'))
    fig.legend(handles=handles, loc='upper center', ncol=len(handles), frameon=False,
               bbox_to_anchor=(0.5, 0.955), fontsize=10)
    fig.suptitle('Benchmark de navegación: un punto por intento con éxito',
                 color=ink, fontsize=13, y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(path, dpi=100, facecolor='white')


if __name__ == '__main__':
    sys.exit(main())
