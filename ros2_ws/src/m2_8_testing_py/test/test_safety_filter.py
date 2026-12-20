"""
Tests unitarios de la lógica del filtro de seguridad (pytest).

Son rápidos (milisegundos) y no necesitan ROS: prueban funciones puras con
datos inventados. Por eso puede haber muchos.
Documentación: https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Python.html
"""

import math

from m2_8_testing_py.safety_filter import (
    min_range_in_sector, safe_linear_velocity, SafetyConfig)
import pytest

CONFIG = SafetyConfig(stop_distance=0.4, slow_distance=1.0,
                      sector_half_angle=math.radians(30.0))


def make_scan(front: float, side: float = 5.0) -> list[float]:
    """Lidar de 360 haces (1 grado) de -180 a 179 grados con un obstáculo delante."""
    ranges = [side] * 360
    for deg in range(-10, 11):          # obstáculo de ±10 grados frente al robot
        ranges[deg + 180] = front
    return ranges


def sector(ranges: list[float]) -> float:
    """Aplica min_range_in_sector con la geometría de make_scan."""
    return min_range_in_sector(ranges, -math.pi, math.radians(1.0), 0.12, 10.0,
                               CONFIG.sector_half_angle)


def test_min_range_detects_front_obstacle() -> None:
    assert sector(make_scan(front=0.8)) == pytest.approx(0.8)


def test_min_range_ignores_obstacles_outside_sector() -> None:
    # Obstáculo muy cerca, pero a 90 grados: no está en el sector frontal.
    ranges = make_scan(front=5.0)
    ranges[90 + 180] = 0.2
    assert sector(ranges) == pytest.approx(5.0)


def test_min_range_without_valid_readings_is_infinite() -> None:
    assert math.isinf(sector([math.inf] * 360))


@pytest.mark.parametrize('distance, expected', [
    (0.2, 0.0),     # dentro de la zona de parada
    (0.4, 0.0),     # justo en el límite: parada
    (0.7, 0.25),    # a mitad del frenado: la mitad de 0.5
    (1.0, 0.5),     # en el límite de frenado: libre
    (3.0, 0.5),     # lejos: libre
])
def test_safe_velocity_profile(distance: float, expected: float) -> None:
    assert safe_linear_velocity(0.5, distance, CONFIG) == pytest.approx(expected)


def test_safe_velocity_with_no_obstacle() -> None:
    assert safe_linear_velocity(0.5, math.inf, CONFIG) == pytest.approx(0.5)
