"""
Analizador de navegaciones de EasyNav (módulo 3.4, Python).

Qué hace
--------
``nav_analyzer`` escucha, sin intervenir, cada navegación de EasyNav y al
terminar muestra (y opcionalmente guarda en un CSV) sus métricas:

- de la RUTA planificada (``path_topic``): longitud y giro acumulado del primer
  plan, que dependen del PLANIFICADOR;
- de los MANDOS (``/cmd_vel``): velocidad media y máxima, giro medio y
  brusquedad del giro, que dependen del CONTROLADOR;
- de la ODOMETRÍA (``/odom``): distancia realmente recorrida;
- del protocolo (``/easynav_control``): resultado y tiempo de navegación.

Sirve para comparar plugins: lanza EasyNav con una configuración, navega,
cámbiala (otro controlador u otro planificador) y repite con el mismo
``csv_file`` y otra ``label``.

Parámetros
----------
``path_topic`` (``/planner_node/costmap/path``: ``/<nodo>/<alias del plugin>/path``),
``label`` (``easynav``, etiqueta de la fila del CSV) y ``csv_file`` (``''``: no guardar).

Conceptos que demuestra
-----------------------
- Un nodo «observador» que no forma parte de EasyNav: solo usa sus topics.
- Separar el cálculo (``metrics.py``, funciones puras con tests) del nodo ROS.
- Usar el sello de tiempo de los mensajes (tiempo de simulación) y no el reloj
  del nodo para medir.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_4_easynav_plugins_py
    ros2 launch curso_navigation easynav.launch.py                    # terminal 1
    ros2 run m3_4_easynav_plugins_py nav_analyzer --ros-args -p label:=rpp -p csv_file:=c.csv
    ros2 run m3_3_easynav_py easynav_goal_client                       # terminal 3

Documentación oficial
---------------------
- EasyNav: https://easynavigation.github.io/latest/developer_guide/design.html
"""

import csv
import os

from easynav_interfaces.msg import NavigationControl
from geometry_msgs.msg import TwistStamped
from m3_4_easynav_plugins_py.metrics import path_length, total_turning, velocity_stats
from nav_msgs.msg import Odometry, Path
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

# Tipos de NavigationControl que cierran una navegación, con su nombre.
FINAL_TYPES = {
    NavigationControl.FINISHED: 'FINISHED',
    NavigationControl.FAILED: 'FAILED',
    NavigationControl.CANCELLED: 'CANCELLED',
    NavigationControl.ERROR: 'ERROR',
}


class NavAnalyzer(Node):
    """Mide cada navegación de EasyNav y muestra un informe al terminar."""

    def __init__(self) -> None:
        super().__init__('nav_analyzer')
        self.declare_parameter('path_topic', '/planner_node/costmap/path')
        self.declare_parameter('label', 'easynav')
        self.declare_parameter('csv_file', '')
        self.label_: str = self.get_parameter('label').value
        self.csv_file_: str = self.get_parameter('csv_file').value
        path_topic: str = self.get_parameter('path_topic').value

        self.active_ = False
        self.path_: list[tuple[float, float]] = []
        self.samples_: list[tuple[float, float, float]] = []
        self.odom_dist_ = 0.0
        self.last_xy_: tuple[float, float] | None = None
        self.count_ = 0

        # Profundidad 100 en /easynav_control: es la que usan EasyNav y sus
        # clientes; con una cola corta podríamos perder el ACCEPT o el FINISHED
        # si llegan juntos con muchos FEEDBACK.
        self.create_subscription(NavigationControl, 'easynav_control', self.on_control, 100)
        # ERROR TÍPICO: suscribirse a /planner_node/path. El topic de la ruta lo
        # crea el PLUGIN y lleva su alias: /planner_node/<alias>/path.
        self.create_subscription(Path, path_topic, self.on_path, 10)
        self.create_subscription(TwistStamped, 'cmd_vel', self.on_cmd_vel, 50)
        self.create_subscription(Odometry, 'odom', self.on_odom, 50)
        self.get_logger().info(
            f'Analizando navegaciones de EasyNav (ruta en {path_topic}, etiqueta "{self.label_}")')

    def on_control(self, msg: NavigationControl) -> None:
        """Abre una navegación con ACCEPT y la cierra con un estado final."""
        if msg.type == NavigationControl.ACCEPT:
            self.active_ = True
            self.path_ = []
            self.samples_ = []
            self.odom_dist_ = 0.0
            self.last_xy_ = None
        elif msg.type in FINAL_TYPES and self.active_:
            self.active_ = False
            self.report(FINAL_TYPES[msg.type], msg)

    def on_path(self, msg: Path) -> None:
        """Guarda el PRIMER plan de la navegación (el planificador replanifica)."""
        if self.active_ and not self.path_ and msg.poses:
            self.path_ = [(p.pose.position.x, p.pose.position.y) for p in msg.poses]

    def on_cmd_vel(self, msg: TwistStamped) -> None:
        """Acumula los mandos con el sello de tiempo del mensaje (tiempo de simulación)."""
        if self.active_:
            t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
            self.samples_.append((t, msg.twist.linear.x, msg.twist.angular.z))

    def on_odom(self, msg: Odometry) -> None:
        """Integra la distancia recorrida según la odometría."""
        if not self.active_:
            return
        xy = (msg.pose.pose.position.x, msg.pose.pose.position.y)
        if self.last_xy_ is not None:
            self.odom_dist_ += ((xy[0] - self.last_xy_[0]) ** 2 +
                                (xy[1] - self.last_xy_[1]) ** 2) ** 0.5
        self.last_xy_ = xy

    def report(self, result: str, msg: NavigationControl) -> None:
        """Muestra las métricas de la navegación y, si se pidió, las guarda en CSV."""
        self.count_ += 1
        stats = velocity_stats(self.samples_)
        row = {
            'label': self.label_,
            'n': self.count_,
            'result': result,
            'time_s': round(msg.navigation_time.sec + msg.navigation_time.nanosec * 1e-9, 2),
            'plan_length_m': round(path_length(self.path_), 2),
            'plan_turning_rad': round(total_turning(self.path_), 2),
            'odom_distance_m': round(self.odom_dist_, 2),
            'v_mean': round(stats['v_mean'], 3),
            'v_max': round(stats['v_max'], 3),
            'w_abs_mean': round(stats['w_abs_mean'], 3),
            'w_accel_rms': round(stats['w_accel_rms'], 3),
            'cmd_samples': len(self.samples_),
        }
        self.get_logger().info(
            f'Navegación {self.count_} [{self.label_}]: {result} en {row["time_s"]} s\n'
            f'  plan:     {row["plan_length_m"]} m, giro acumulado {row["plan_turning_rad"]} rad '
            f'({len(self.path_)} puntos)\n'
            f'  recorrido (odometría): {row["odom_distance_m"]} m\n'
            f'  mandos:   v media {row["v_mean"]} m/s, v máx {row["v_max"]} m/s, '
            f'|w| medio {row["w_abs_mean"]} rad/s, brusquedad {row["w_accel_rms"]} rad/s² '
            f'({row["cmd_samples"]} muestras)')
        if self.csv_file_:
            new = not os.path.exists(self.csv_file_)
            with open(self.csv_file_, 'a', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=list(row.keys()))
                if new:
                    writer.writeheader()
                writer.writerow(row)
            self.get_logger().info(f'Fila añadida a {self.csv_file_}')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: crea el nodo y lo hace girar hasta Ctrl+C."""
    try:
        with rclpy.init(args=args):
            node = NavAnalyzer()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
