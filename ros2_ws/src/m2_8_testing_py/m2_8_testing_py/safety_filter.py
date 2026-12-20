"""
Lógica pura del filtro de seguridad (módulo 2.8, Python).

Qué hace
    Dos funciones sin ninguna dependencia de ROS:
    - min_range_in_sector(): la distancia más corta medida por el lidar dentro
      de un sector frontal, ignorando lecturas no válidas.
    - safe_linear_velocity(): la velocidad lineal permitida según esa distancia
      (parada por debajo de stop_distance, reducción lineal hasta
      slow_distance y velocidad libre por encima).

Conceptos que demuestra
    - Separar la lógica (fácil de probar con tests unitarios rápidos) del nodo
      ROS (que se prueba con tests de integración). Es la base de la pirámide
      de tests: muchos tests baratos de la lógica, pocos tests caros del nodo.

Cómo probarlo
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m2_8_testing_py
    colcon test --packages-select m2_8_testing_py
    colcon test-result --verbose

Documentación oficial
    https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Python.html
"""

from dataclasses import dataclass
import math
from typing import Sequence


@dataclass(frozen=True)
class SafetyConfig:
    """Parámetros del filtro de seguridad."""

    stop_distance: float = 0.4          # por debajo: parada [m]
    slow_distance: float = 1.0          # por encima: velocidad libre [m]
    sector_half_angle: float = math.radians(30.0)   # semiancho del sector frontal [rad]


def min_range_in_sector(
        ranges: Sequence[float], angle_min: float, angle_increment: float,
        range_min: float, range_max: float, half_angle: float) -> float:
    """
    Devuelve la distancia mínima válida en el sector |ángulo| <= half_angle.

    Las lecturas NaN, infinitas o fuera de [range_min, range_max] se ignoran
    (un lidar devuelve inf cuando el haz no choca con nada). Si no queda
    ninguna lectura válida, devuelve math.inf: no hay obstáculo a la vista.
    """
    closest = math.inf
    for i, distance in enumerate(ranges):
        # Normalizamos el ángulo a [-pi, pi]: hay lidares que barren de 0 a
        # 2*pi, y para ellos "delante" son los extremos del vector.
        # ERROR TÍPICO: comparar angle_min + i * angle_increment directamente
        # con half_angle; con esos lidares el sector frontal sale vacío.
        angle = angle_min + i * angle_increment
        angle = math.atan2(math.sin(angle), math.cos(angle))
        if abs(angle) > half_angle:
            continue
        if not math.isfinite(distance) or not range_min <= distance <= range_max:
            continue
        closest = min(closest, distance)
    return closest


def safe_linear_velocity(
        requested: float, obstacle_distance: float, config: SafetyConfig) -> float:
    """
    Limita la velocidad lineal hacia delante según la distancia al obstáculo.

    Marcha atrás y parada no se limitan: el sector vigilado es el frontal.
    """
    if requested <= 0.0:
        return requested
    if obstacle_distance <= config.stop_distance:
        return 0.0
    if obstacle_distance >= config.slow_distance:
        return requested
    # Entre las dos distancias, la velocidad crece linealmente de 0 a requested.
    scale = (obstacle_distance - config.stop_distance) / (
        config.slow_distance - config.stop_distance)
    return requested * scale
