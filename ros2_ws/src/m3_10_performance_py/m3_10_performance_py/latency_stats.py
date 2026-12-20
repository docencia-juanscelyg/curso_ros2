"""
Estadísticas de latencia y QoS común para el par ping/pong (módulo 3.10, Python).

Qué hace
--------
- ``summarize()`` resume una lista de latencias (en ms): número de muestras,
  media, percentiles p50/p95/p99 y máximo.
- ``format_summary()`` lo convierte en una línea de texto, idéntica a la de la
  versión C++ (``latency_stats.hpp``), para comparar las salidas línea a línea.
- ``qos_from_parameters()`` declara ``reliability`` y ``depth`` en el nodo y
  devuelve el perfil de QoS: ping y pong deben usar el mismo.

Por qué percentiles y no solo la media
--------------------------------------
En robótica importa el peor caso: un controlador a 100 Hz tolera una media de
1 ms, pero no un pico de 50 ms cada pocos segundos. La media esconde esos
picos; p99 y el máximo los muestran.

Se usa el método del rango más cercano (*nearest-rank*): el percentil p es el
valor que ocupa la posición ceil(p/100 * n) en la lista ordenada. Es sencillo,
no interpola y da el mismo resultado en Python y en C++.

Documentación oficial
---------------------
- Calidad de servicio:
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html
"""  # noqa: E501

import math
from typing import NamedTuple, Sequence

from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy

RELIABILITY = {
    'reliable': ReliabilityPolicy.RELIABLE,
    'best_effort': ReliabilityPolicy.BEST_EFFORT,
}


class Summary(NamedTuple):
    """Resumen de una serie de latencias, en milisegundos."""

    n: int
    mean: float
    p50: float
    p95: float
    p99: float
    maximum: float


def percentile(sorted_values: Sequence[float], p: float) -> float:
    """Percentil p (0-100) por rango más cercano; la lista debe estar ordenada."""
    if not sorted_values:
        return math.nan
    # ERROR TÍPICO: usar int(p / 100 * n) como índice. Con n=100 y p=99 da 99,
    # que es el ÚLTIMO elemento (el máximo), no el p99. El rango más cercano es
    # ceil(p/100 * n) contado desde 1, es decir, índice ceil(...) - 1.
    rank = max(1, math.ceil(p / 100.0 * len(sorted_values)))
    return sorted_values[rank - 1]


def summarize(values_ms: Sequence[float]) -> Summary:
    """Calcula el resumen de una lista de latencias (no hace falta ordenarla)."""
    if not values_ms:
        return Summary(0, math.nan, math.nan, math.nan, math.nan, math.nan)
    ordered = sorted(values_ms)
    return Summary(
        n=len(ordered),
        mean=sum(ordered) / len(ordered),
        p50=percentile(ordered, 50),
        p95=percentile(ordered, 95),
        p99=percentile(ordered, 99),
        maximum=ordered[-1],
    )


def format_summary(s: Summary) -> str:
    """Línea de texto con el resumen (mismo formato que la versión C++)."""
    return (f'n={s.n} media={s.mean:.3f} p50={s.p50:.3f} p95={s.p95:.3f} '
            f'p99={s.p99:.3f} max={s.maximum:.3f} ms')


def qos_from_parameters(node: Node) -> QoSProfile:
    """Declara ``reliability`` y ``depth`` y devuelve el perfil de QoS."""
    node.declare_parameter('reliability', 'reliable')
    node.declare_parameter('depth', 10)
    reliability = node.get_parameter('reliability').value
    depth = node.get_parameter('depth').value
    if reliability not in RELIABILITY:
        raise ValueError(f'reliability={reliability!r} no es válido; usa {list(RELIABILITY)}')
    if depth < 1:
        raise ValueError('depth debe ser >= 1')
    return QoSProfile(depth=depth, reliability=RELIABILITY[reliability])
