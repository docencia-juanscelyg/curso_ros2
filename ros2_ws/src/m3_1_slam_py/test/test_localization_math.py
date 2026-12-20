"""Pruebas unitarias de las funciones puras de localization_monitor (sin ROS)."""

import math

from m3_1_slam_py.localization_monitor import (map_stats, sigmas_from_covariance,
                                               yaw_to_quaternion)


def test_map_stats_counts_unknown_free_and_occupied() -> None:
    # 2 desconocidas, 1 libre (0), 1 «casi libre» (50) y 1 ocupada (100).
    known, free, occupied = map_stats([-1, -1, 0, 50, 100])
    assert math.isclose(known, 60.0)
    assert math.isclose(free, 40.0)
    assert math.isclose(occupied, 20.0)


def test_map_stats_empty_map() -> None:
    assert map_stats([]) == (0.0, 0.0, 0.0)


def test_sigmas_use_diagonal_of_6x6_covariance() -> None:
    cov = [0.0] * 36
    cov[0], cov[7], cov[35] = 0.04, 0.09, 0.01
    sx, sy, syaw = sigmas_from_covariance(cov)
    assert math.isclose(sx, 0.2) and math.isclose(sy, 0.3) and math.isclose(syaw, 0.1)


def test_yaw_to_quaternion_half_turn() -> None:
    z, w = yaw_to_quaternion(math.pi)
    assert math.isclose(z, 1.0) and math.isclose(w, 0.0, abs_tol=1e-12)
