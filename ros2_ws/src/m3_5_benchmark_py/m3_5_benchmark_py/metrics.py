"""
Cálculo de métricas de navegación sin ROS (módulo 3.5, Python).

Qué hace
--------
Agrupa las cuentas que hace ``nav_benchmark`` durante cada intento de navegación:
distancia recorrida, latencia de reacción, aceleraciones entre órdenes de
velocidad consecutivas (suavidad) y periodo entre órdenes (regularidad).

Por qué está separado del nodo
------------------------------
Son funciones y clases puras (no importan rclpy): se prueban con pytest sin
arrancar ROS ni Gazebo (``test/test_metrics.py``), igual que en el módulo 2.8.
El nodo C++ (``m3_5_benchmark_cpp``) implementa exactamente las mismas cuentas.

Documentación oficial
---------------------
- Tests en Python con pytest:
  https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Python.html
"""

import math


def yaw_from_quaternion(x: float, y: float, z: float, w: float) -> float:
    """Devuelve el ángulo de guiñada (yaw) [rad] de un cuaternio unitario."""
    # Fórmula estándar para la rotación alrededor de Z (REP 103: Z hacia arriba).
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def angle_diff(a: float, b: float) -> float:
    """Devuelve a - b normalizado a [-pi, pi]."""
    # ERROR TÍPICO: restar ángulos sin normalizar. 3.1 - (-3.1) = 6.2 rad, cuando
    # en realidad los dos ángulos están a 0.08 rad el uno del otro.
    d = a - b
    return math.atan2(math.sin(d), math.cos(d))


class TrialMetrics:
    """Acumula las métricas de un intento (un objetivo) mientras se navega."""

    def __init__(self, min_cmd_speed: float = 1e-3) -> None:
        # Umbral para considerar que una orden de velocidad «mueve» el robot.
        self.min_cmd_speed = min_cmd_speed
        self.reset(0.0)

    def reset(self, t: float) -> None:
        """Empieza un intento nuevo en el instante t [s] (reloj del nodo)."""
        self.start_time = t
        self.reaction_time: float | None = None
        self.path_length = 0.0
        self.cmd_count = 0
        self._last_xy: tuple[float, float] | None = None
        self._last_cmd: tuple[float, float, float] | None = None   # (t, v, w)
        self._periods: list[float] = []
        self._lin_acc: list[float] = []
        self._ang_acc: list[float] = []

    def add_odom(self, x: float, y: float) -> None:
        """Suma el tramo recorrido desde la última odometría."""
        if self._last_xy is not None:
            self.path_length += math.hypot(x - self._last_xy[0], y - self._last_xy[1])
        self._last_xy = (x, y)

    def add_cmd(self, t: float, v: float, w: float) -> None:
        """Registra una orden de velocidad (v [m/s], w [rad/s]) en el instante t [s]."""
        self.cmd_count += 1
        if self.reaction_time is None and (
                abs(v) > self.min_cmd_speed or abs(w) > self.min_cmd_speed):
            self.reaction_time = t - self.start_time
        if self._last_cmd is not None:
            dt = t - self._last_cmd[0]
            # Dos órdenes con la misma marca de tiempo (dt = 0) no aportan
            # aceleración: dividir entre cero daría infinito.
            if dt > 1e-6:
                self._periods.append(dt)
                self._lin_acc.append(abs(v - self._last_cmd[1]) / dt)
                self._ang_acc.append(abs(w - self._last_cmd[2]) / dt)
        self._last_cmd = (t, v, w)

    @property
    def mean_abs_linear_acc(self) -> float:
        """Media de |Δv/Δt| [m/s²] (0 si hay menos de dos órdenes)."""
        return _mean(self._lin_acc)

    @property
    def mean_abs_angular_acc(self) -> float:
        """Media de |Δω/Δt| [rad/s²]."""
        return _mean(self._ang_acc)

    @property
    def cmd_period_mean(self) -> float:
        """Periodo medio entre órdenes [s]."""
        return _mean(self._periods)

    @property
    def cmd_period_max(self) -> float:
        """Periodo máximo entre órdenes [s]."""
        return max(self._periods, default=0.0)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0
