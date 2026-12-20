"""
Monitor de una flota de robots en namespaces (módulo 3.9, Python).

Qué hace
--------
Vigila varios robots que comparten el mismo grafo de ROS 2, cada uno en su
namespace (``/robot1``, ``/robot2``...):

1. Se suscribe a ``/<robot>/odom`` de cada robot de la lista ``robots``.
2. Pasa la posición de la odometría (frame ``odom`` de CADA robot, que nace
   donde apareció) al frame común del mundo con su pose inicial
   (``initial_poses``).
3. Una vez por segundo publica en ``/fleet/min_distance`` la menor distancia
   entre dos robots y la escribe en el log; si baja de ``warning_distance``,
   avisa con un ``WARN``.

    /robot1/odom --+
                   +--> fleet_monitor --> /fleet/min_distance
    /robot2/odom --+

Conceptos de ROS 2 que demuestra
--------------------------------
- Namespaces: el mismo código (los dos robots) con topics distintos.
- Nombres absolutos construidos en tiempo de ejecución (``/<robot>/odom``).
- Parámetros de tipo lista (``string[]`` y ``double[]``).
- Por qué la odometría de dos robots no se puede comparar directamente: cada
  una tiene su propio origen.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_9_distributed_py
    source install/setup.bash
    ros2 launch m3_9_distributed_py fleet_sim.launch.py gui:=false

Documentación oficial
---------------------
- Nombres de topics y namespaces:
  https://design.ros2.org/articles/topic_and_service_names.html
- nav_msgs/Odometry: https://docs.ros.org/en/rolling/p/nav_msgs/msg/Odometry.html
"""  # noqa: E501

import itertools
import math

from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import Float64


def odom_to_world(
        initial: tuple[float, float, float], x: float, y: float) -> tuple[float, float]:
    """
    Pasa un punto del frame odom de un robot al frame del mundo.

    ``initial`` es la pose (x0, y0, yaw0) en la que apareció el robot: ahí está
    el origen de su odometría. Es una rotación de yaw0 seguida de una traslación.
    """
    x0, y0, yaw0 = initial
    return (x0 + math.cos(yaw0) * x - math.sin(yaw0) * y,
            y0 + math.sin(yaw0) * x + math.cos(yaw0) * y)


def min_pair_distance(
        positions: dict[str, tuple[float, float]]) -> tuple[float, str, str] | None:
    """Menor distancia entre dos robots y sus nombres; None si hay menos de dos."""
    best: tuple[float, str, str] | None = None
    # combinations: cada pareja una sola vez (robot1-robot2, no también robot2-robot1).
    for (name_a, pa), (name_b, pb) in itertools.combinations(sorted(positions.items()), 2):
        dist = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
        if best is None or dist < best[0]:
            best = (dist, name_a, name_b)
    return best


class FleetMonitor(Node):
    """Calcula la distancia mínima entre los robots de una flota."""

    def __init__(self) -> None:
        super().__init__('fleet_monitor')

        # --- Parámetros -------------------------------------------------------
        # Listas: robots y, por cada uno, tres números (x, y, yaw) seguidos.
        # Un parámetro no puede ser una lista de listas, por eso van «aplanados».
        self.declare_parameter('robots', ['robot1', 'robot2'])
        self.declare_parameter('initial_poses', [-3.0, 0.0, 0.0, 3.0, -1.0, 3.14])
        self.declare_parameter('warning_distance', 1.5)
        robots: list[str] = list(self.get_parameter('robots').value)
        poses: list[float] = list(self.get_parameter('initial_poses').value)
        self.warning_distance_: float = self.get_parameter('warning_distance').value

        # ERROR TÍPICO: olvidar una pose al añadir un robot. Mejor fallar al
        # arrancar con un mensaje claro que calcular distancias falsas.
        if len(poses) != 3 * len(robots):
            raise ValueError(
                f'initial_poses necesita 3 valores por robot ({3 * len(robots)}), '
                f'tiene {len(poses)}')
        self.initial_: dict[str, tuple[float, float, float]] = {
            name: (poses[3 * i], poses[3 * i + 1], poses[3 * i + 2])
            for i, name in enumerate(robots)}
        self.positions_: dict[str, tuple[float, float]] = {}

        # --- Comunicación ----------------------------------------------------
        # Una suscripción por robot. El nombre es ABSOLUTO (/robot1/odom): este
        # nodo no está dentro del namespace de ningún robot.
        # ERROR TÍPICO: escribir 'odom' (relativo) y lanzar el nodo sin
        # namespace: se suscribe a /odom, que en una flota no publica nadie.
        # functools.partial o una lambda con valor por defecto (name=name) fijan
        # el robot de cada callback; sin «name=name» todas usarían el último.
        self.subs_ = [
            self.create_subscription(
                Odometry, f'/{name}/odom',
                lambda msg, name=name: self.odom_callback(name, msg), 10)
            for name in robots]
        self.pub_ = self.create_publisher(Float64, '/fleet/min_distance', 10)
        # Timer de 1 s: el resumen no necesita ir al ritmo de la odometría (50 Hz).
        self.timer_ = self.create_timer(1.0, self.report)

        self.get_logger().info(
            f'fleet_monitor listo: {", ".join(robots)}; '
            f'aviso por debajo de {self.warning_distance_:.2f} m')

    def odom_callback(self, name: str, msg: Odometry) -> None:
        """Guarda la posición del robot ``name`` en el frame del mundo."""
        p = msg.pose.pose.position
        self.positions_[name] = odom_to_world(self.initial_[name], p.x, p.y)

    def report(self) -> None:
        """Publica la distancia mínima y escribe el estado de la flota."""
        missing = [n for n in self.initial_ if n not in self.positions_]
        if missing:
            self.get_logger().info(f'Esperando la odometría de: {", ".join(missing)}')
            return
        result = min_pair_distance(self.positions_)
        if result is None:
            return
        dist, name_a, name_b = result
        self.pub_.publish(Float64(data=dist))

        poses = ' | '.join(
            f'{n} ({x:.2f}, {y:.2f})' for n, (x, y) in sorted(self.positions_.items()))
        text = f'{poses} | mínima {dist:.2f} m ({name_a}-{name_b})'
        if dist < self.warning_distance_:
            self.get_logger().warning(f'{text}: ¡demasiado cerca!')
        else:
            self.get_logger().info(text)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = FleetMonitor()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
