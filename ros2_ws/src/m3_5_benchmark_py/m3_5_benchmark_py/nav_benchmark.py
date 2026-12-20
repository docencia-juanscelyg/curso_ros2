"""
Benchmark de navegación: misma ruta, mismas métricas, cualquier stack (módulo 3.5, Python).

Qué hace
--------
Recorre ``runs`` veces una ruta de objetivos (parámetro ``waypoints``) enviando cada
uno con la acción ``nav2_msgs/action/NavigateToPose``. Nav2 ofrece esa acción de
serie y EasyNav la ofrece a través de su puente (``easynav_nav2_bridge``): por eso el
mismo cliente sirve para comparar los dos stacks sin cambiar una línea.

Mientras dura cada objetivo mide, con el reloj del nodo (el de Gazebo):

- éxito y estado final de la acción, y duración desde que se acepta el objetivo;
- latencia de reacción: tiempo hasta la primera orden de velocidad no nula;
- distancia recorrida (``/odom``) y error final de posición y orientación
  (TF ``map -> base_footprint``);
- suavidad (|Δv/Δt| y |Δω/Δt| entre órdenes de ``/cmd_vel`` consecutivas) y
  regularidad (periodo medio y máximo entre órdenes).

Al terminar cada objetivo publica un ``m3_5_benchmark_interfaces/msg/NavTrial`` en
``/benchmark/trials``. Grabando ese topic en un bag (lo hace ``benchmark.launch.py``)
el experimento queda guardado y se analiza después con ``analyze_benchmark``.

Conceptos de ROS 2 que demuestra
--------------------------------
- Cliente de acción asíncrono (``ActionClient``): ``send_goal_async``,
  ``get_result_async``, ``cancel_goal_async`` y callbacks encadenados.
- Una máquina de estados sencilla dirigida por callbacks y un timer (sin bloquear).
- TF2 (``Buffer.lookup_transform``) para medir el error final en el frame ``map``.
- Un mensaje propio para guardar resultados en un bag (experimentos reproducibles).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-up-to m3_5_benchmark_py
    source install/setup.bash
    # Con Nav2 o EasyNav (+ puente) ya en marcha:
    ros2 run m3_5_benchmark_py nav_benchmark --ros-args -p use_sim_time:=true -p stack:=nav2
    # O todo junto (simulación + stack + benchmark + bag):
    ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=nav2 language:=py

Documentación oficial
---------------------
- Acciones (concepto):
  https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Actions.html
- Navegar a una pose con Nav2:
  https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/
- Puente NavigateToPose de EasyNav:
  https://easynavigation.github.io/latest/developer_guide/commanding.html
"""  # noqa: E501

import math

from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped, TwistStamped
from m3_5_benchmark_interfaces.msg import NavTrial
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
import rclpy
from rclpy.action import ActionClient
from rclpy.action.client import ClientGoalHandle
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.task import Future
from rclpy.time import Time
from tf2_ros import Buffer, TransformException, TransformListener

from .metrics import angle_diff, TrialMetrics, yaw_from_quaternion

# Nombres legibles de los estados finales de una acción (action_msgs/GoalStatus).
STATUS_NAMES = {
    GoalStatus.STATUS_SUCCEEDED: 'SUCCEEDED',
    GoalStatus.STATUS_ABORTED: 'ABORTED',
    GoalStatus.STATUS_CANCELED: 'CANCELED',
}


class NavBenchmark(Node):
    """Envía la ruta con NavigateToPose y publica las métricas de cada objetivo."""

    def __init__(self) -> None:
        super().__init__('nav_benchmark')

        # --- Parámetros ----------------------------------------------------
        # Ruta: lista plana [x0, y0, yaw0, x1, y1, yaw1, ...] en el frame map.
        # Por defecto: cruzar la puerta hasta la sala este, volver a la esquina
        # noroeste y regresar al punto de salida (así cada repetición empieza
        # en el mismo sitio sin reiniciar la simulación).
        self.declare_parameter(
            'waypoints', [3.5, -0.5, 0.0, -3.5, 2.8, 3.1416, -3.0, 0.0, 0.0])
        self.declare_parameter('runs', 3)
        self.declare_parameter('stack', 'unknown')        # etiqueta del experimento
        self.declare_parameter('goal_timeout', 120.0)     # [s] por objetivo
        self.declare_parameter('start_delay', 5.0)        # [s] antes del primer objetivo
        self.declare_parameter('inter_goal_delay', 1.0)   # [s] entre objetivos
        self.declare_parameter('action_name', 'navigate_to_pose')
        self.declare_parameter('global_frame', 'map')
        self.declare_parameter('robot_frame', 'base_footprint')

        flat = list(self.get_parameter('waypoints').value)
        # ERROR TÍPICO: una lista con un número de valores que no es múltiplo de 3.
        # Mejor fallar al arrancar con un mensaje claro que a mitad del experimento.
        if len(flat) == 0 or len(flat) % 3 != 0:
            raise ValueError('waypoints debe tener 3 valores (x, y, yaw) por objetivo')
        self.waypoints_ = [tuple(flat[i:i + 3]) for i in range(0, len(flat), 3)]
        self.runs_: int = self.get_parameter('runs').value
        self.stack_: str = self.get_parameter('stack').value
        self.goal_timeout_: float = self.get_parameter('goal_timeout').value
        self.start_delay_: float = self.get_parameter('start_delay').value
        self.inter_goal_delay_: float = self.get_parameter('inter_goal_delay').value
        self.delay_ = self.start_delay_    # espera que toca ahora
        self.global_frame_: str = self.get_parameter('global_frame').value
        self.robot_frame_: str = self.get_parameter('robot_frame').value

        # --- Estado ----------------------------------------------------------
        self.run_ = 0
        self.goal_index_ = 0
        self.goal_handle_: ClientGoalHandle | None = None
        self.waiting_ = False              # entre send_goal_async y su respuesta
        self.accepted_any_ = False         # el servidor ya ha aceptado algún objetivo
        self.goal_active_ = False          # entre la aceptación y el resultado
        self.timed_out_ = False
        self.metrics_ = TrialMetrics()
        self.server_ready_time_: Time | None = None
        self.done = False                  # main() deja de girar cuando es True
        self.results_: list[NavTrial] = []

        # --- Comunicación ---------------------------------------------------
        # Cliente de la acción. Mismo nombre que usan Nav2 y el puente de EasyNav.
        self.client_ = ActionClient(
            self, NavigateToPose, self.get_parameter('action_name').value)
        # Las métricas solo se acumulan mientras hay un objetivo activo. QoS por
        # defecto (reliable, 10): queremos todas las órdenes para medir periodos.
        self.create_subscription(TwistStamped, '/cmd_vel', self.on_cmd, 10)
        self.create_subscription(Odometry, '/odom', self.on_odom, 10)
        # Resultados: reliable con historial amplio; si el grabador del bag
        # arranca un poco tarde, no se pierde ninguno de los ya publicados.
        self.trial_pub_ = self.create_publisher(NavTrial, '/benchmark/trials', 50)
        # TF: el listener rellena el buffer en segundo plano (módulo 2.1).
        self.tf_buffer_ = Buffer()
        self.tf_listener_ = TransformListener(self.tf_buffer_, self)

        # Un único timer a 10 Hz hace avanzar la máquina de estados: espera al
        # servidor, respeta start_delay y vigila el timeout. Los callbacks de la
        # acción hacen el resto. Nada bloquea: el executor sigue atendiendo /odom,
        # /cmd_vel y TF mientras tanto.
        self.timer_ = self.create_timer(0.1, self.on_timer)

        self.get_logger().info(
            f'nav_benchmark [{self.stack_}]: {len(self.waypoints_)} objetivos x '
            f'{self.runs_} repeticiones; esperando a la acción '
            f"'{self.get_parameter('action_name').value}'...")

    # ------------------------------------------------------------------------
    def now_s(self) -> float:
        """Devuelve el instante actual del reloj del nodo [s]."""
        return self.get_clock().now().nanoseconds * 1e-9

    def on_timer(self) -> None:
        """Avanza la máquina de estados: espera inicial y timeout de cada objetivo."""
        if self.done:
            return
        if self.server_ready_time_ is None:
            # server_is_ready() no bloquea (a diferencia de wait_for_server()).
            if self.client_.server_is_ready():
                self.server_ready_time_ = self.get_clock().now()
                self.get_logger().info(
                    f'Servidor de acción disponible; primer objetivo en '
                    f'{self.start_delay_:.0f} s')
            return
        if self.goal_handle_ is None and not self.goal_active_ and not self.waiting_:
            waited = (self.get_clock().now() - self.server_ready_time_).nanoseconds * 1e-9
            if waited >= self.delay_:
                self.send_next_goal()
            return
        if self.goal_active_ and not self.timed_out_ and \
                self.now_s() - self.metrics_.start_time > self.goal_timeout_:
            # Un objetivo que no termina no debe colgar el experimento: lo
            # cancelamos y lo contamos como fallo (TIMEOUT).
            self.timed_out_ = True
            self.get_logger().warning(
                f'Objetivo {self.goal_index_} sin terminar tras {self.goal_timeout_:.0f} s: '
                'se cancela')
            assert self.goal_handle_ is not None
            self.goal_handle_.cancel_goal_async()

    def send_next_goal(self) -> None:
        """Envía el objetivo actual de la ruta."""
        x, y, yaw = self.waypoints_[self.goal_index_]
        goal = NavigateToPose.Goal()
        goal.pose = PoseStamped()
        goal.pose.header.frame_id = self.global_frame_
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x = float(x)
        goal.pose.pose.position.y = float(y)
        # Cuaternio de una rotación yaw alrededor de Z.
        goal.pose.pose.orientation.z = math.sin(yaw / 2.0)
        goal.pose.pose.orientation.w = math.cos(yaw / 2.0)
        # behavior_tree vacío: el servidor usa su árbol por defecto (en EasyNav
        # el puente lo ignora).
        self.waiting_ = True
        self.get_logger().info(
            f'[run {self.run_}] objetivo {self.goal_index_}: ({x:.2f}, {y:.2f}, {yaw:.2f})')
        # send_goal_async devuelve un futuro; NO usamos send_goal() (síncrono),
        # que bloquearía este callback y con él el executor de un solo hilo.
        # ERROR TÍPICO: llamar a send_goal() o spin_until_future_complete() dentro
        # de un callback: el nodo se queda bloqueado esperándose a sí mismo (2.5).
        future = self.client_.send_goal_async(goal)
        future.add_done_callback(self.on_goal_response)

    def on_goal_response(self, future: Future) -> None:
        """Recibe la aceptación o el rechazo del objetivo."""
        self.waiting_ = False
        handle = future.result()
        if (handle is None or not handle.accepted) and not self.accepted_any_:
            # La acción existe antes de que el stack esté listo: bt_navigator de
            # Nav2 la crea al configurarse pero rechaza objetivos hasta activarse.
            # Un rechazo antes del primer objetivo aceptado no cuenta: se reintenta.
            # ERROR TÍPICO: suponer que server_is_ready() == «el stack está listo».
            self.get_logger().info(
                'Objetivo rechazado: el stack aún no está activo; reintento en 2 s')
            self.server_ready_time_ = self.get_clock().now()
            self.delay_ = 2.0
            return
        if handle is None or not handle.accepted:
            self.metrics_.reset(self.now_s())
            self.finish_trial('REJECTED', success=False)
            return
        self.goal_handle_ = handle
        self.accepted_any_ = True
        self.goal_active_ = True
        self.timed_out_ = False
        # El intento empieza al aceptarse: así no medimos el tiempo de envío.
        self.metrics_.reset(self.now_s())
        handle.get_result_async().add_done_callback(self.on_result)

    def on_result(self, future: Future) -> None:
        """Recibe el resultado final de la acción."""
        result = future.result()
        # El futuro de get_result_async siempre trae un resultado cuando se
        # completa; la comprobación es para mypy (future.result() es opcional).
        if result is None:
            return
        status = STATUS_NAMES.get(result.status, f'STATUS_{result.status}')
        if self.timed_out_:
            status = 'TIMEOUT'
        self.finish_trial(status, success=(result.status == GoalStatus.STATUS_SUCCEEDED))

    # ------------------------------------------------------------------------
    def on_cmd(self, msg: TwistStamped) -> None:
        """Acumula suavidad, regularidad y latencia de reacción."""
        if not self.goal_active_:
            return
        # Usamos la marca de tiempo del mensaje si la trae (Nav2 y EasyNav la
        # ponen); si viene a cero, el instante de llegada.
        stamp = Time.from_msg(msg.header.stamp).nanoseconds * 1e-9
        t = stamp if stamp > 0.0 else self.now_s()
        self.metrics_.add_cmd(t, msg.twist.linear.x, msg.twist.angular.z)

    def on_odom(self, msg: Odometry) -> None:
        """Acumula la distancia recorrida."""
        if self.goal_active_:
            p = msg.pose.pose.position
            self.metrics_.add_odom(p.x, p.y)

    # ------------------------------------------------------------------------
    def finish_trial(self, status: str, success: bool) -> None:
        """Publica el NavTrial del objetivo actual y pasa al siguiente."""
        self.goal_active_ = False
        self.goal_handle_ = None
        x, y, yaw = self.waypoints_[self.goal_index_]
        m = self.metrics_

        trial = NavTrial()
        trial.header.stamp = self.get_clock().now().to_msg()
        trial.header.frame_id = self.global_frame_
        trial.stack = self.stack_
        trial.language = 'py'
        trial.run = self.run_
        trial.goal_index = self.goal_index_
        trial.goal_x, trial.goal_y, trial.goal_yaw = float(x), float(y), float(yaw)
        trial.success = success
        trial.status = status
        trial.duration = self.now_s() - m.start_time
        trial.reaction_latency = m.reaction_time if m.reaction_time is not None else -1.0
        trial.path_length = m.path_length
        trial.final_error, trial.final_yaw_error = self.final_errors(x, y, yaw)
        trial.mean_abs_linear_acc = m.mean_abs_linear_acc
        trial.mean_abs_angular_acc = m.mean_abs_angular_acc
        trial.cmd_period_mean = m.cmd_period_mean
        trial.cmd_period_max = m.cmd_period_max
        trial.cmd_count = m.cmd_count
        self.trial_pub_.publish(trial)
        self.results_.append(trial)

        self.get_logger().info(
            f'[run {trial.run}] objetivo {trial.goal_index}: {status} en {trial.duration:.1f} s, '
            f'{trial.path_length:.2f} m, error {trial.final_error:.2f} m, '
            f'reacción {trial.reaction_latency:.2f} s, '
            f'periodo cmd {trial.cmd_period_mean * 1000:.0f}/{trial.cmd_period_max * 1000:.0f} ms')

        # Siguiente objetivo (o siguiente repetición).
        self.goal_index_ += 1
        if self.goal_index_ >= len(self.waypoints_):
            self.goal_index_ = 0
            self.run_ += 1
        if self.run_ >= self.runs_:
            self.print_summary()
            self.done = True
        else:
            # Pausa breve antes del siguiente objetivo: da tiempo al stack a
            # asentarse (y al bag a recibir el resultado).
            self.server_ready_time_ = self.get_clock().now()
            self.delay_ = self.inter_goal_delay_

    def final_errors(self, x: float, y: float, yaw: float) -> tuple[float, float]:
        """Devuelve el error final de posición [m] y de orientación [rad] en map."""
        try:
            # Time() = «la transformada más reciente disponible».
            tf = self.tf_buffer_.lookup_transform(
                self.global_frame_, self.robot_frame_, Time())
        except TransformException as ex:
            self.get_logger().warning(f'Sin TF para el error final: {ex}')
            return -1.0, -1.0
        t, q = tf.transform.translation, tf.transform.rotation
        robot_yaw = yaw_from_quaternion(q.x, q.y, q.z, q.w)
        return math.hypot(x - t.x, y - t.y), abs(angle_diff(yaw, robot_yaw))

    def print_summary(self) -> None:
        """Escribe un resumen del experimento en el log."""
        ok = [r for r in self.results_ if r.success]
        n = len(self.results_)
        mean_t = sum(r.duration for r in ok) / len(ok) if ok else 0.0
        self.get_logger().info(
            f'Fin [{self.stack_}]: {len(ok)}/{n} objetivos alcanzados '
            f'({100.0 * len(ok) / n:.0f} %), duración media {mean_t:.1f} s')


def main(args: list[str] | None = None) -> None:
    """Arranca el benchmark y gira hasta que termina la ruta."""
    try:
        with rclpy.init(args=args):
            node = NavBenchmark()
            try:
                # spin_once en bucle en lugar de spin(): así el proceso termina
                # solo cuando el experimento acaba (y el launch puede cerrarse).
                while rclpy.ok() and not node.done:
                    rclpy.spin_once(node, timeout_sec=0.1)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
