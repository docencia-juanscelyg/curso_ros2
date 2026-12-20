"""Tests unitarios de las métricas del benchmark (sin ROS ni simulador)."""

import math

from m3_5_benchmark_py.metrics import angle_diff, TrialMetrics, yaw_from_quaternion
import pytest


def test_yaw_from_quaternion() -> None:
    """Un cuaternio de 90° alrededor de Z da yaw = pi/2."""
    s = math.sin(math.pi / 4)
    assert yaw_from_quaternion(0.0, 0.0, s, s) == pytest.approx(math.pi / 2)


def test_angle_diff_wraps() -> None:
    """La diferencia de ángulos se normaliza a [-pi, pi]."""
    # 3.1 - (-3.1) = 6.2 rad, pero los dos ángulos están a 2*pi - 6.2 ≈ 0.08 rad.
    assert angle_diff(3.1, -3.1) == pytest.approx(6.2 - 2 * math.pi)
    assert abs(angle_diff(3.1, -3.1)) < 0.1


def test_path_length_and_reaction() -> None:
    """La distancia suma tramos y la reacción es la primera orden no nula."""
    m = TrialMetrics()
    m.reset(10.0)
    m.add_odom(0.0, 0.0)
    m.add_odom(3.0, 4.0)
    m.add_cmd(10.1, 0.0, 0.0)
    m.add_cmd(10.3, 0.2, 0.0)
    assert m.path_length == pytest.approx(5.0)
    assert m.reaction_time == pytest.approx(0.3)


def test_accelerations_and_periods() -> None:
    """Aceleraciones y periodos entre órdenes consecutivas."""
    m = TrialMetrics()
    m.reset(0.0)
    m.add_cmd(0.0, 0.0, 0.0)
    m.add_cmd(0.1, 0.1, 0.5)
    m.add_cmd(0.3, 0.1, 0.5)
    m.add_cmd(0.3, 0.2, 0.5)     # misma marca de tiempo: se ignora para Δ/Δt
    assert m.cmd_count == 4
    assert m.cmd_period_mean == pytest.approx(0.15)
    assert m.cmd_period_max == pytest.approx(0.2)
    assert m.mean_abs_linear_acc == pytest.approx((1.0 + 0.0) / 2)
    assert m.mean_abs_angular_acc == pytest.approx((5.0 + 0.0) / 2)


def test_reset_clears_previous_trial() -> None:
    """Un intento nuevo no hereda datos del anterior."""
    m = TrialMetrics()
    m.reset(0.0)
    m.add_odom(0.0, 0.0)
    m.add_odom(1.0, 0.0)
    m.reset(5.0)
    assert m.path_length == 0.0
    assert m.reaction_time is None
    assert m.cmd_count == 0
