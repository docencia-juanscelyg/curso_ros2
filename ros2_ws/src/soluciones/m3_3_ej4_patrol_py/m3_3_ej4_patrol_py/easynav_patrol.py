"""
Patrulla con pausa sobre EasyNav (módulo 3.3, reto 4, Python).

Qué hace
--------
``easynav_patrol`` recorre en bucle los puntos de ``waypoints`` mandándolos uno
a uno a EasyNav por ``/easynav_control`` (con ``GoalManagerClient``), ``laps``
vueltas (0 = sin fin). Ofrece dos servicios ``std_srvs/srv/Trigger``:

- ``~/pause``: pausa la navegación en curso (el robot se para y conserva el
  objetivo).
- ``~/resume``: la reanuda.

Si un punto falla (no hay ruta, misión cancelada por la recuperación...), lo
anota y sigue con el siguiente: una patrulla no debe quedarse parada.

Conceptos que demuestra
-----------------------
- Las órdenes PAUSE y RESUME del protocolo de EasyNav. Cualquier cliente puede
  pausar la navegación activa, aunque no la haya pedido él.
- Exponer una funcionalidad de EasyNav como servicios ROS 2 propios: quien los
  llama no necesita saber nada del protocolo de EasyNav.
- Una máquina de estados dirigida por un timer, sin bloquear el executor.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_3_ej4_patrol_py
    ros2 launch curso_navigation easynav.launch.py               # terminal 1
    ros2 run m3_3_ej4_patrol_py easynav_patrol                   # terminal 2
    ros2 service call /easynav_patrol/pause std_srvs/srv/Trigger   # terminal 3
    ros2 service call /easynav_patrol/resume std_srvs/srv/Trigger

Documentación oficial
---------------------
- Mandar objetivos a EasyNav:
  https://easynavigation.github.io/latest/developer_guide/commanding.html
"""

import math

from easynav_goalmanager_py.goal_manager_client import ClientState
from easynav_goalmanager_py.goal_manager_client import GoalManagerClient
from geometry_msgs.msg import PoseStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_srvs.srv import Trigger

CONTROL_TOPIC = 'easynav_control'
# Estados finales del protocolo: tras ellos hay que llamar a reset().
FAILED_STATES = (ClientState.NAVIGATION_FAILED, ClientState.NAVIGATION_REJECTED,
                 ClientState.NAVIGATION_CANCELLED, ClientState.ERROR)


def vueltas(n: int) -> str:
    """Devuelve '1 vuelta' o 'n vueltas'."""
    return f'{n} vuelta' if n == 1 else f'{n} vueltas'


class EasyNavPatrol(Node):
    """Patrulla en bucle por una lista de puntos, con servicios de pausa."""

    def __init__(self) -> None:
        super().__init__('easynav_patrol')
        self.declare_parameter('waypoints', [3.0, -1.0, 0.0, -3.0, 0.0, 3.14])
        self.declare_parameter('laps', 2)
        self.declare_parameter('frame_id', 'map')

        flat = list(self.get_parameter('waypoints').value)
        if len(flat) == 0 or len(flat) % 3 != 0:
            raise ValueError('waypoints debe ser una lista x, y, yaw, x, y, yaw...')
        self.waypoints_ = [(flat[i], flat[i + 1], flat[i + 2]) for i in range(0, len(flat), 3)]
        self.laps_: int = self.get_parameter('laps').value
        self.frame_id_: str = self.get_parameter('frame_id').value

        self.client_ = GoalManagerClient(self)
        self.index_ = -1        # punto en curso (-1: aún no se ha mandado nada)
        self.lap_ = 1
        self.reached_ = 0
        self.failed_ = 0
        self.was_paused_ = False

        # Nombres privados (~/): quedan bajo el nombre del nodo,
        # /easynav_patrol/pause, y no chocan con otros nodos.
        self.create_service(Trigger, '~/pause', self.on_pause)
        self.create_service(Trigger, '~/resume', self.on_resume)

        self.timer_ = self.create_timer(0.1, self.step)
        laps = 'sin fin' if self.laps_ <= 0 else vueltas(self.laps_)
        self.get_logger().info(
            f'Patrulla de {len(self.waypoints_)} puntos, {laps}. Esperando a EasyNav...')

    # --- Servicios -----------------------------------------------------------
    def navigating(self) -> bool:
        """Indica si hay una navegación aceptada en curso."""
        return self.client_.get_state() == ClientState.ACCEPTED_AND_NAVIGATING

    def on_pause(self, request: Trigger.Request, response: Trigger.Response
                 ) -> Trigger.Response:
        """Pide a EasyNav que pause la navegación en curso."""
        # ERROR TÍPICO: pausar sin comprobar el estado. Sin navegación activa,
        # EasyNav responde REJECT y el cliente pasa a un estado de error.
        if not self.navigating():
            response.success, response.message = False, 'No hay ninguna navegación en curso'
        elif self.client_.is_paused():
            response.success, response.message = False, 'La patrulla ya está en pausa'
        else:
            # La confirmación (PAUSED) llega después por /easynav_control; aquí solo
            # se pide. No esperamos dentro del callback: bloquearía el executor.
            self.client_.pause()
            response.success, response.message = True, 'Pausa pedida'
        return response

    def on_resume(self, request: Trigger.Request, response: Trigger.Response
                  ) -> Trigger.Response:
        """Pide a EasyNav que reanude la navegación pausada."""
        if not self.navigating() or not self.client_.is_paused():
            response.success, response.message = False, 'La patrulla no está en pausa'
        else:
            self.client_.resume()
            response.success, response.message = True, 'Reanudación pedida'
        return response

    # --- Máquina de estados --------------------------------------------------
    def send_next(self) -> None:
        """Manda el siguiente punto; al pasar del último empieza otra vuelta."""
        self.index_ += 1
        if self.index_ == len(self.waypoints_):
            self.index_ = 0
            self.lap_ += 1
        x, y, yaw = self.waypoints_[self.index_]
        goal = PoseStamped()
        goal.header.frame_id = self.frame_id_
        goal.header.stamp = self.get_clock().now().to_msg()
        goal.pose.position.x = x
        goal.pose.position.y = y
        goal.pose.orientation.z = math.sin(yaw / 2.0)
        goal.pose.orientation.w = math.cos(yaw / 2.0)
        self.client_.send_goal(goal)
        self.get_logger().info(
            f'Vuelta {self.lap_}, punto {self.index_ + 1}/{len(self.waypoints_)}: '
            f'({x:.2f}, {y:.2f})')

    def step(self) -> None:
        """Avanza la patrulla según el estado del cliente (cada 0.1 s)."""
        if self.index_ < 0:
            if self.count_subscribers(CONTROL_TOPIC) > 1:
                self.send_next()
            return

        state = self.client_.get_state()
        if state == ClientState.ACCEPTED_AND_NAVIGATING:
            paused = self.client_.is_paused()
            if paused != self.was_paused_:
                self.was_paused_ = paused
                self.get_logger().info('PAUSED: robot parado' if paused else 'RESUMED: seguimos')
            return
        if state == ClientState.NAVIGATION_FINISHED:
            self.reached_ += 1
            secs = self.client_.get_result().navigation_time.sec
            self.get_logger().info(f'Punto alcanzado en {secs} s')
        elif state in FAILED_STATES:
            self.failed_ += 1
            self.get_logger().warning(
                f'Punto fallido: "{self.client_.get_result().status_message}". Paso al siguiente')
        else:
            return  # SENT_GOAL: esperando la aceptación

        self.client_.reset()
        self.was_paused_ = False
        last_of_lap = self.index_ == len(self.waypoints_) - 1
        if last_of_lap and self.laps_ > 0 and self.lap_ >= self.laps_:
            self.timer_.cancel()
            self.get_logger().info(
                f'Patrulla terminada: {vueltas(self.lap_)}, {self.reached_} puntos alcanzados, '
                f'{self.failed_} fallidos. Ctrl+C para salir.')
        else:
            self.send_next()


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: crea el nodo y lo hace girar hasta Ctrl+C."""
    try:
        with rclpy.init(args=args):
            node = EasyNavPatrol()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
