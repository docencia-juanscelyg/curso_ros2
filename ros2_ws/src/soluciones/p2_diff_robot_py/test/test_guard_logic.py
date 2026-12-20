"""
Tests unitarios de la lógica del guardián (sin ROS).

Se ejecutan en milisegundos: son la base de la pirámide de tests (módulo 2.8).
"""

import math

from p2_diff_robot_py.guard_logic import GuardLimits, limit_command, min_range_in_sector
import pytest

LIMITS = GuardLimits(stop_distance=0.5, slow_distance=1.0,
                     sector_half_angle=math.radians(30.0), max_linear=0.5, max_angular=1.5)


def scan_with(front: float, side: float = math.inf, n: int = 360) -> list[float]:
    """Scan de 360° (1° por muestra): `front` en los índices ±35 y `side` en el resto."""
    return [front if (i < 35 or i > n - 35) else side for i in range(n)]


def test_sector_ignores_obstacles_outside() -> None:
    """Un obstáculo lateral no cuenta como frontal."""
    ranges = scan_with(front=math.inf, side=0.2)
    d = min_range_in_sector(ranges, 0.0, math.tau / 360, 0.12, 10.0, LIMITS.sector_half_angle)
    assert d == math.inf


def test_sector_finds_front_obstacle() -> None:
    """La lectura frontal más cercana es la que cuenta (con ángulos que cruzan ±180°)."""
    ranges = scan_with(front=0.8)
    d = min_range_in_sector(ranges, -math.pi, math.tau / 360, 0.12, 10.0, math.radians(30.0))
    assert d == math.inf  # con angle_min = -pi, el índice 0 está DETRÁS del robot
    d = min_range_in_sector(ranges, 0.0, math.tau / 360, 0.12, 10.0, math.radians(30.0))
    assert d == pytest.approx(0.8)


@pytest.mark.parametrize('bad', [0.0, float('nan'), math.inf, 50.0])
def test_sector_ignores_invalid_readings(bad: float) -> None:
    """NaN, infinito y valores fuera de rango no detienen el robot."""
    ranges = scan_with(front=bad)
    assert min_range_in_sector(ranges, 0.0, math.tau / 360, 0.12, 10.0, 0.5) == math.inf


@pytest.mark.parametrize('distance, expected', [
    (math.inf, 0.4), (2.0, 0.4), (1.0, 0.4), (0.75, 0.2), (0.5, 0.0), (0.3, 0.0)])
def test_forward_speed_profile(distance: float, expected: float) -> None:
    """Libre, frenado proporcional y parada."""
    v, w = limit_command(0.4, 0.3, distance, LIMITS)
    assert v == pytest.approx(expected)
    assert w == pytest.approx(0.3)


def test_reverse_and_rotation_always_allowed() -> None:
    """Pegado a una pared aún puede retroceder y girar."""
    assert limit_command(-0.3, 1.0, 0.1, LIMITS) == pytest.approx((-0.3, 1.0))


def test_saturation() -> None:
    """Las órdenes se saturan a los máximos."""
    assert limit_command(3.0, -9.0, math.inf, LIMITS) == pytest.approx((0.5, -1.5))
