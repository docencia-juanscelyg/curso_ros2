"""
Lógica de la patrulla del proyecto final, sin ROS (P3, Python).

Qué hace
--------
``PatrolPlan`` lleva la cuenta de por dónde va la patrulla: objetivo actual,
vueltas completadas, reintentos de un objetivo que ha fallado y si la patrulla
ha terminado. El nodo ``patrol_manager`` solo le avisa de lo que ocurre (éxito o
fallo de cada objetivo) y le pregunta a dónde ir.

Por qué está separada del nodo
------------------------------
Así se prueba con pytest sin ROS ni simulador (``test/test_patrol_logic.py``),
como en el proyecto P2. La versión C++ (``patrol_logic.hpp``) es idéntica.

Documentación oficial:
  Tests con pytest: https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Python.html
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Waypoint:
    """Un punto de patrulla con nombre, en el frame map."""

    name: str
    x: float
    y: float
    yaw: float


class PatrolPlan:
    """Recorre una lista de waypoints en bucle, con reintentos limitados."""

    def __init__(self, waypoints: list[Waypoint], laps: int = 0, max_retries: int = 1) -> None:
        if not waypoints:
            raise ValueError('la patrulla necesita al menos un waypoint')
        self.waypoints = waypoints
        self.laps = laps                  # 0 = patrullar sin fin
        self.max_retries = max_retries    # reintentos de un objetivo fallido
        self.index = 0
        self.laps_completed = 0
        self.retries = 0
        self.skipped = 0                  # objetivos abandonados tras agotar reintentos
        self.finished = False

    @property
    def current(self) -> Waypoint:
        """Devuelve el waypoint al que hay que ir ahora."""
        return self.waypoints[self.index]

    def on_success(self) -> None:
        """El objetivo actual se ha alcanzado: pasa al siguiente."""
        self._advance()

    def on_failure(self) -> str:
        """
        El objetivo actual ha fallado.

        Devuelve ``'retry'`` si hay que volver a intentarlo o ``'skip'`` si se
        abandona y se pasa al siguiente. Un robot que patrulla no debe quedarse
        atascado para siempre en un punto inalcanzable (una puerta cerrada).
        """
        if self.retries < self.max_retries:
            self.retries += 1
            return 'retry'
        self.skipped += 1
        self._advance()
        return 'skip'

    def _advance(self) -> None:
        self.retries = 0
        self.index += 1
        if self.index >= len(self.waypoints):
            self.index = 0
            self.laps_completed += 1
            if self.laps > 0 and self.laps_completed >= self.laps:
                self.finished = True
