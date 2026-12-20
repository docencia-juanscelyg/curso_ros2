"""
Compara varios experimentos de latencia guardados en CSV (módulo 3.10, Python).

Qué hace
--------
Lee uno o varios CSV escritos por ``latency_ping`` (columnas ``seq,rtt_ms``;
da igual que vengan de la versión Python o de la C++), escribe una tabla
Markdown con media, p50, p95, p99 y máximo de cada uno y, con ``--plot``,
guarda un gráfico de la distribución acumulada (CDF) de todos.

No es un nodo de ROS 2: es una herramienta de análisis que se ejecuta después
del experimento, sobre los datos guardados. Separar «medir» de «analizar»
permite repetir el análisis (o cambiarlo) sin repetir la medida.

Cómo ejecutarlo
---------------
    ros2 run m3_10_performance_py latency_report rtt_py.csv rtt_cpp.csv
    ros2 run m3_10_performance_py latency_report *.csv --plot cdf.png

Documentación oficial
---------------------
- matplotlib: https://matplotlib.org/stable/
"""

import argparse
import csv
import pathlib
import sys

from m3_10_performance_py.latency_stats import summarize


def load_rtts(path: pathlib.Path) -> list[float]:
    """Lee la columna rtt_ms de un CSV de latency_ping."""
    with path.open(newline='') as f:
        return [float(row['rtt_ms']) for row in csv.DictReader(f)]


def markdown_table(results: dict[str, list[float]]) -> str:
    """Tabla Markdown con el resumen de cada experimento."""
    lines = ['| Experimento | n | media | p50 | p95 | p99 | máx |',
             '|---|---|---|---|---|---|---|']
    for name, rtts in results.items():
        s = summarize(rtts)
        lines.append(f'| {name} | {s.n} | {s.mean:.3f} | {s.p50:.3f} | '
                     f'{s.p95:.3f} | {s.p99:.3f} | {s.maximum:.3f} |')
    return '\n'.join(lines)


def plot_cdf(results: dict[str, list[float]], out: pathlib.Path) -> None:
    """Guarda la distribución acumulada de los RTT de cada experimento."""
    # Backend 'Agg': dibuja en memoria y guarda un PNG sin abrir ventanas
    # (funciona también en un contenedor o en CI, donde no hay pantalla).
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 4))
    for name, rtts in results.items():
        ordered = sorted(rtts)
        n = len(ordered)
        ax.plot(ordered, [(i + 1) / n for i in range(n)], label=name)
    # Escala logarítmica en x: las colas (p99, máximo) quedan a la vista
    # aunque sean 10 o 100 veces la mediana.
    ax.set_xscale('log')
    ax.set_xlabel('RTT [ms] (escala logarítmica)')
    ax.set_ylabel('Fracción de mensajes')
    ax.set_title('Distribución acumulada del RTT')
    ax.grid(True, which='both', alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out, dpi=110)


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de la herramienta."""
    parser = argparse.ArgumentParser(description='Compara CSV de latency_ping.')
    parser.add_argument('csv', nargs='+', type=pathlib.Path, help='CSV de latency_ping')
    parser.add_argument('--plot', type=pathlib.Path, help='PNG donde guardar la CDF')
    args = parser.parse_args(argv)

    results = {}
    for path in args.csv:
        if not path.is_file():
            print(f'No existe {path}', file=sys.stderr)
            return 1
        # El nombre del archivo (sin extensión) identifica el experimento.
        results[path.stem] = load_rtts(path)
    print(markdown_table(results))
    if args.plot:
        plot_cdf(results, args.plot)
        print(f'\nGráfico guardado en {args.plot}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
