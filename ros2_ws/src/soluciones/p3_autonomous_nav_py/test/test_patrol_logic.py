"""Tests unitarios de la lógica de patrulla (sin ROS ni simulador)."""

from p3_autonomous_nav_py.patrol_logic import PatrolPlan, Waypoint
import pytest

A = Waypoint('a', 0.0, 0.0, 0.0)
B = Waypoint('b', 1.0, 0.0, 0.0)


def test_empty_plan_is_rejected() -> None:
    """Sin waypoints no hay patrulla."""
    with pytest.raises(ValueError):
        PatrolPlan([])


def test_laps_and_finish() -> None:
    """Dos vueltas a dos puntos terminan tras cuatro éxitos."""
    plan = PatrolPlan([A, B], laps=2)
    for expected in ['a', 'b', 'a']:
        assert plan.current.name == expected
        plan.on_success()
        assert not plan.finished
    plan.on_success()
    assert plan.finished
    assert plan.laps_completed == 2


def test_endless_patrol() -> None:
    """Con laps = 0 la patrulla no termina nunca."""
    plan = PatrolPlan([A], laps=0)
    for _ in range(10):
        plan.on_success()
    assert not plan.finished
    assert plan.laps_completed == 10


def test_retry_then_skip() -> None:
    """Un fallo se reintenta max_retries veces y después se abandona."""
    plan = PatrolPlan([A, B], max_retries=1)
    assert plan.on_failure() == 'retry'
    assert plan.current.name == 'a'
    assert plan.on_failure() == 'skip'
    assert plan.current.name == 'b'
    assert plan.skipped == 1
    # Los reintentos se reinician al cambiar de objetivo.
    assert plan.on_failure() == 'retry'
