"""
Métricas de navegación como funciones puras (módulo 3.4, Python).

Sin ROS: reciben listas de números y devuelven números. Así se prueban con
pytest sin simulador (ver test/test_metrics.py) y se reutilizan en el nodo
``nav_analyzer`` y en cualquier script que analice un bag.

Documentación oficial:
  Tests con pytest: https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Python.html
"""

import math
from typing import Sequence

Point = tuple[float, float]
Sample = tuple[float, float, float]  # (t [s], v [m/s], w [rad/s])


def path_length(points: Sequence[Point]) -> float:
    """Longitud de una polilínea [m]."""
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def total_turning(points: Sequence[Point], min_step: float = 0.05) -> float:
    """
    Giro acumulado de una ruta: suma de |cambio de rumbo| entre tramos [rad].

    La ruta se remuestrea antes: solo se toma un punto nuevo cuando está a
    ``min_step`` metros o más del anterior. Los saltos de celda en celda de una
    ruta sobre una rejilla solo añaden ruido de discretización.

    ERROR TÍPICO: descartar los tramos cortos en lugar de acumularlos. Si todos
    los puntos están a menos de ``min_step`` (una rejilla fina), no queda ningún
    tramo y el giro sale 0.
    """
    headings = []
    anchor = points[0] if points else None
    for p in points[1:]:
        if anchor is not None and math.dist(anchor, p) >= min_step:
            headings.append(math.atan2(p[1] - anchor[1], p[0] - anchor[0]))
            anchor = p
    turning = 0.0
    for h0, h1 in zip(headings, headings[1:]):
        turning += abs(math.atan2(math.sin(h1 - h0), math.cos(h1 - h0)))
    return turning


def velocity_stats(samples: Sequence[Sample]) -> dict[str, float]:
    """
    Estadísticas de los mandos de velocidad.

    Devuelve v media y máxima [m/s], |w| medio [rad/s] y la «brusquedad» del
    giro: raíz cuadrática media de la aceleración angular dw/dt [rad/s²]. Cuanto
    menor, más suave es el movimiento (y menos sufren los motores y la carga).
    """
    if not samples:
        return {'v_mean': 0.0, 'v_max': 0.0, 'w_abs_mean': 0.0, 'w_accel_rms': 0.0}
    v = [s[1] for s in samples]
    w = [s[2] for s in samples]
    accel_sq = []
    for (t0, _, w0), (t1, _, w1) in zip(samples, samples[1:]):
        dt = t1 - t0
        if dt > 1e-6:
            accel_sq.append(((w1 - w0) / dt) ** 2)
    return {
        'v_mean': sum(v) / len(v),
        'v_max': max(v),
        'w_abs_mean': sum(abs(x) for x in w) / len(w),
        'w_accel_rms': math.sqrt(sum(accel_sq) / len(accel_sq)) if accel_sq else 0.0,
    }
