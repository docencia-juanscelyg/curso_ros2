"""Tests de las métricas de navegación (funciones puras, sin ROS)."""

import math

from m3_4_easynav_plugins_py.metrics import path_length, total_turning, velocity_stats


def test_path_length_square_corner() -> None:
    """Dos tramos de 1 m suman 2 m."""
    assert math.isclose(path_length([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]), 2.0)


def test_total_turning_ignores_tiny_steps() -> None:
    """Un giro de 90 grados cuenta pi/2; los tramos minúsculos no añaden ruido."""
    pts = [(0.0, 0.0), (1.0, 0.0), (1.0, 0.01), (1.0, 1.0)]
    assert math.isclose(total_turning(pts), math.pi / 2, rel_tol=1e-2)


def test_velocity_stats() -> None:
    """Media, máximo y brusquedad (RMS de dw/dt) de tres muestras."""
    samples = [(0.0, 0.2, 0.0), (0.1, 0.4, 0.1), (0.2, 0.3, 0.1)]
    stats = velocity_stats(samples)
    assert math.isclose(stats['v_mean'], 0.3)
    assert math.isclose(stats['v_max'], 0.4)
    # dw/dt = 1.0 y 0.0 -> RMS = sqrt(0.5)
    assert math.isclose(stats['w_accel_rms'], math.sqrt(0.5))


def test_velocity_stats_empty() -> None:
    """Sin muestras, todo a cero (y sin dividir por cero)."""
    assert velocity_stats([])['v_mean'] == 0.0


def test_total_turning_fine_grid() -> None:
    """En una rejilla fina (pasos de 1 cm) el giro de 90 grados sigue contando."""
    pts = [(i * 0.01, 0.0) for i in range(101)] + [(1.0, j * 0.01) for j in range(1, 101)]
    assert math.isclose(total_turning(pts), math.pi / 2, rel_tol=0.1)
