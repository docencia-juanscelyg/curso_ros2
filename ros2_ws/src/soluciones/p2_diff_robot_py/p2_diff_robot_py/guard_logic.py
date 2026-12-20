"""
Lógica pura del guardián de colisiones del proyecto P2 (sin ROS).

Separar la lógica del nodo permite probarla con tests unitarios rápidos, sin
arrancar ROS ni el simulador (módulo 2.8). El nodo collision_guard solo
traduce mensajes a estas funciones y de vuelta.

Convenios: ángulos en radianes, distancias en metros, el ángulo 0 del láser
mira hacia delante (REP 103: X adelante, Y a la izquierda).

Documentación oficial:
  Tests con pytest: https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Python.html
"""

from dataclasses import dataclass
import math
from typing import Sequence


@dataclass(frozen=True)
class GuardLimits:
    """Parámetros del guardián (los mismos que declara el nodo)."""

    stop_distance: float = 0.45
    slow_distance: float = 1.0
    sector_half_angle: float = math.radians(30.0)
    max_linear: float = 0.5
    max_angular: float = 1.5


def min_range_in_sector(ranges: Sequence[float], angle_min: float, angle_increment: float,
                        range_min: float, range_max: float, half_angle: float) -> float:
    """
    Devuelve la distancia mínima válida dentro del sector [-half_angle, half_angle].

    Ignora las lecturas no válidas (NaN, infinitas o fuera de [range_min, range_max]).
    Si no hay ninguna lectura válida en el sector devuelve ``math.inf``: el
    camino está libre hasta donde ve el sensor.
    """
    best = math.inf
    for i, r in enumerate(ranges):
        angle = math.remainder(angle_min + i * angle_increment, math.tau)
        if abs(angle) > half_angle:
            continue
        # ERROR TÍPICO: tomar min(ranges) sin filtrar; un 0.0 o un NaN de una
        # lectura fallida detendría el robot aunque no haya nada delante.
        if math.isfinite(r) and range_min <= r <= range_max:
            best = min(best, r)
    return best


def limit_command(linear: float, angular: float, front_distance: float,
                  limits: GuardLimits) -> tuple[float, float]:
    """
    Devuelve la velocidad segura (lineal, angular) para la distancia frontal dada.

    - La velocidad se satura a los máximos.
    - Hacia delante: 0 por debajo de stop_distance; entre stop y slow se
      reduce linealmente; por encima de slow_distance no se limita.
    - Marcha atrás y giros en el sitio se permiten siempre: son la forma de
      salir de un callejón.
    """
    linear = max(-limits.max_linear, min(limits.max_linear, linear))
    angular = max(-limits.max_angular, min(limits.max_angular, angular))
    if linear > 0.0:
        if front_distance <= limits.stop_distance:
            linear = 0.0
        elif front_distance < limits.slow_distance:
            scale = ((front_distance - limits.stop_distance)
                     / (limits.slow_distance - limits.stop_distance))
            linear *= scale
    return linear, angular
