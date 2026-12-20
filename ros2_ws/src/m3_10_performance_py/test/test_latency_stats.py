"""Pruebas unitarias de las estadísticas de latencia (sin ROS en marcha)."""

import math

from m3_10_performance_py.latency_stats import format_summary, percentile, summarize


def test_percentile_nearest_rank() -> None:
    """Con 1..100, el p99 por rango más cercano es 99 y no el máximo (100)."""
    values = [float(v) for v in range(1, 101)]
    assert percentile(values, 50) == 50.0
    assert percentile(values, 95) == 95.0
    assert percentile(values, 99) == 99.0
    assert percentile(values, 100) == 100.0


def test_summarize_unsorted_input() -> None:
    """La función summarize ordena por su cuenta y calcula media y máximo."""
    s = summarize([3.0, 1.0, 2.0, 10.0])
    assert s.n == 4
    assert s.mean == 4.0
    assert s.p50 == 2.0
    assert s.maximum == 10.0


def test_summarize_empty() -> None:
    """Sin muestras, todo es NaN salvo el contador."""
    s = summarize([])
    assert s.n == 0
    assert math.isnan(s.mean)


def test_format_summary_matches_cpp() -> None:
    """Mismo formato que la versión C++ (latency_stats.hpp)."""
    text = format_summary(summarize([1.0, 2.0, 3.0, 4.0]))
    assert text == 'n=4 media=2.500 p50=2.000 p95=4.000 p99=4.000 max=4.000 ms'
