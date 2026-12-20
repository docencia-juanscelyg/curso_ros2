"""
Tests unitarios adicionales de safety_filter (solución 2.8, ejercicio 1).

Qué hace
    Amplía los tests de m2_8_testing_py con casos límite que un lidar real
    produce y que es fácil olvidar:
    1. Lecturas no válidas (NaN, inf, por debajo de range_min) mezcladas con
       una válida: solo cuenta la válida.
    2. Todas las lecturas no válidas: no hay obstáculo (inf) y la orden pasa.
    3. Lidar que mide de 0 a 2π (no de -π a π): el haz de 350° es frontal.
    4. Marcha atrás permitida aunque haya un obstáculo pegado delante.
    5. Borde del sector: 29.5° cuenta, 30.5° no.
    6. Propiedad: la velocidad nunca crece al acercarse el obstáculo.
    7. Configuración propia (stop 0.2 m, slow 0.5 m).

Conceptos que demuestra
    - pytest: funciones test_*, assert simple, pytest.approx y
      @pytest.mark.parametrize para muchos casos con un solo test.
    - Un paquete de tests que depende de otro paquete (m2_8_testing_py).

Cómo ejecutarlo
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-up-to m2_8_ej1_unit_tests_py
    colcon test --packages-select m2_8_ej1_unit_tests_py
    colcon test-result --verbose

Documentación oficial
    https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Python.html
"""

import math

from m2_8_testing_py.safety_filter import (
    min_range_in_sector, safe_linear_velocity, SafetyConfig)
import pytest

# Valores de un lidar típico: los repetimos en todos los tests.
RANGE_MIN = 0.12
RANGE_MAX = 10.0
HALF_ANGLE = math.radians(30.0)


def sector(ranges: list[float], angle_min_deg: float, increment_deg: float = 1.0) -> float:
    """Atajo: llama a min_range_in_sector con ángulos en grados."""
    return min_range_in_sector(
        ranges, math.radians(angle_min_deg), math.radians(increment_deg),
        RANGE_MIN, RANGE_MAX, HALF_ANGLE)


def test_invalid_readings_are_ignored() -> None:
    # Cinco haces frontales (-2°..2°): solo 0.8 es una lectura válida.
    # 0.05 está por debajo de range_min: es ruido del propio robot.
    ranges = [math.nan, math.inf, 0.05, 0.8, -math.inf]
    assert sector(ranges, angle_min_deg=-2.0) == pytest.approx(0.8)


def test_all_invalid_means_no_obstacle() -> None:
    ranges = [math.nan, math.inf, 0.0, 50.0]
    distance = sector(ranges, angle_min_deg=-2.0)
    assert distance == math.inf
    # Sin obstáculo a la vista, la orden pasa intacta.
    assert safe_linear_velocity(0.5, distance, SafetyConfig()) == 0.5


def test_lidar_from_zero_to_two_pi() -> None:
    # 360 haces de 0° a 359°. El obstáculo está en 350° (= -10°): delante.
    # ERROR TÍPICO: suponer que angle_min siempre vale -π. Hay lidars que
    # empiezan en 0; sin normalizar el ángulo, 350° quedaría fuera del sector.
    ranges = [5.0] * 360
    ranges[350] = 0.3
    assert sector(ranges, angle_min_deg=0.0) == pytest.approx(0.3)


def test_reverse_is_allowed_with_obstacle_ahead() -> None:
    # El sector vigilado es el frontal: retroceder aleja del obstáculo.
    assert safe_linear_velocity(-0.2, 0.1, SafetyConfig()) == -0.2


@pytest.mark.parametrize('angle_deg, expected', [
    (29.5, 0.5),        # dentro del sector: cuenta
    (-29.5, 0.5),
    (30.5, math.inf),   # fuera del sector: se ignora
    (-30.5, math.inf),
])
def test_sector_edge(angle_deg: float, expected: float) -> None:
    # ERROR TÍPICO: probar exactamente en 30.0°. Con coma flotante,
    # radians(30) puede quedar un pelo por encima o por debajo tras
    # normalizar el ángulo; el test sería frágil. Probamos a ambos lados.
    assert sector([0.5], angle_min_deg=angle_deg) == expected


def test_velocity_never_increases_when_closer() -> None:
    # Propiedad: barriendo la distancia de 3 m a 0 m, la velocidad
    # permitida nunca sube. Un test de propiedad cubre muchos valores
    # sin tener que calcular a mano el resultado de cada uno.
    config = SafetyConfig()
    previous = math.inf
    for step in range(300, -1, -1):
        allowed = safe_linear_velocity(0.5, step / 100.0, config)
        assert 0.0 <= allowed <= previous
        previous = allowed


@pytest.mark.parametrize('distance, expected', [
    (0.1, 0.0), (0.2, 0.0), (0.35, 0.25), (0.5, 0.5), (2.0, 0.5),
])
def test_custom_config(distance: float, expected: float) -> None:
    config = SafetyConfig(stop_distance=0.2, slow_distance=0.5)
    assert safe_linear_velocity(0.5, distance, config) == pytest.approx(expected)
