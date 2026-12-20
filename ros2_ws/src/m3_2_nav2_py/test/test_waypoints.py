"""Pruebas unitarias de parse_waypoints (sin ROS)."""

from m3_2_nav2_py.nav_goal_sender import parse_waypoints
import pytest


def test_parse_two_waypoints() -> None:
    assert parse_waypoints([1.0, 2.0, 0.0, -1.0, -2.0, 3.14]) == [
        (1.0, 2.0, 0.0), (-1.0, -2.0, 3.14)]


@pytest.mark.parametrize('flat', [[], [1.0, 2.0], [1.0, 2.0, 0.0, 4.0]])
def test_parse_rejects_incomplete_lists(flat: list[float]) -> None:
    with pytest.raises(ValueError):
        parse_waypoints(flat)
