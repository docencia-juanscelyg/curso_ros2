"""
Cliente de EasyNav que recorre una secuencia de objetivos (módulo 3.3, Python).

Qué hace
--------
``easynav_goal_client`` manda a EasyNav, uno tras otro, los objetivos del
parámetro ``goals`` usando el protocolo del topic ``/easynav_control``
(``easynav_interfaces/msg/NavigationControl``) a través de la clase
``GoalManagerClient`` de EasyNav, e informa de cada paso del protocolo:

    REQUEST (nosotros) -> ACCEPT -> FEEDBACK ... FEEDBACK -> FINISHED
                                                     (o bien) -> FAILED / ERROR

Tras un estado final hay que llamar a ``reset()`` antes de mandar otro objetivo.

Parámetros
----------
``goals`` (lista plana x, y, yaw; por defecto ``[3.5, -0.5, 0.0, -3.0, 0.0, 3.14]``:
ir a la sala este y volver), ``frame_id`` (``map``) y ``feedback_period``
(segundos entre dos mensajes de progreso en el log, 2.0).

Conceptos que demuestra
-----------------------
- El protocolo de mando de EasyNav sobre un topic (no una acción): petición,
  aceptación, feedback periódico y resultado son mensajes del mismo topic.
- ``GoalManagerClient`` (Python, paquete ``easynav_support_py``), equivalente al
  de C++ (``easynav_system``): oculta la máquina de estados del protocolo.
- Un nodo dirigido por un timer que consulta el estado del cliente, sin bloquear
  el executor.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_3_easynav_py
    ros2 launch curso_navigation easynav.launch.py          # terminal 1
    ros2 run m3_3_easynav_py easynav_goal_client            # terminal 2
    ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[0.0, 2.5, 1.57]"

Documentación oficial
---------------------
- Mandar objetivos a EasyNav:
  https://easynavigation.github.io/latest/developer_guide/commanding.html
"""

import math

from easynav_goalmanager_py.goal_manager_client import ClientState
from easynav_goalmanager_py.goal_manager_client import GoalManagerClient
from geometry_msgs.msg import Pose, PoseStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

# Topic del protocolo de EasyNav (relativo: respeta el namespace del nodo).
CONTROL_TOPIC = 'easynav_control'


def yaw_to_quaternion_zw(yaw: float) -> tuple[float, float]:
    """Devuelve (z, w) del cuaternio de un giro yaw alrededor de Z."""
    return math.sin(yaw / 2.0), math.cos(yaw / 2.0)


class EasyNavGoalClient(Node):
    """Recorre una lista de objetivos con el protocolo /easynav_control."""

    def __init__(self) -> None:
        super().__init__('easynav_goal_client')
        self.declare_parameter('goals', [3.5, -0.5, 0.0, -3.0, 0.0, 3.14])
        self.declare_parameter('frame_id', 'map')
        self.declare_parameter('feedback_period', 2.0)

        flat = list(self.get_parameter('goals').value)
        self.frame_id_: str = self.get_parameter('frame_id').value
        self.feedback_period_: float = self.get_parameter('feedback_period').value
        # ERROR TÍPICO: dar un número de valores que no es múltiplo de 3.
        if len(flat) == 0 or len(flat) % 3 != 0:
            raise ValueError('El parámetro goals debe ser una lista x, y, yaw, x, y, yaw...')
        self.goals_ = [(flat[i], flat[i + 1], flat[i + 2]) for i in range(0, len(flat), 3)]

        # GoalManagerClient crea su publicador y su suscriptor en /easynav_control
        # usando ESTE nodo: sus callbacks los atiende nuestro mismo spin.
        self.client_ = GoalManagerClient(self)

        self.current_ = -1           # índice del objetivo en curso (-1: ninguno)
        self.accepted_logged_ = False
        self.last_feedback_log_ = 0.0
        self.last_pose_: Pose | None = None
        self.covered_ = 0.0          # distancia recorrida en el objetivo actual [m]
        self.finished_ = 0

        # Un timer a 10 Hz hace avanzar la misión consultando el estado del
        # cliente. Por qué un timer y no un bucle con sleep: el estado lo
        # actualizan los callbacks del suscriptor, que solo se ejecutan si el
        # executor está libre; un bucle bloqueante dentro de un callback los
        # dejaría sin ejecutar (el error de los servicios síncronos del módulo 1.5).
        self.timer_ = self.create_timer(0.1, self.step)
        self.get_logger().info(
            f'{len(self.goals_)} objetivos en el frame "{self.frame_id_}". '
            'Esperando a EasyNav en /easynav_control...')

    def connected(self) -> bool:
        """Indica si hay alguien más (EasyNav) suscrito a /easynav_control."""
        # Nuestro propio cliente ya es un suscriptor: hace falta MÁS de uno. Es la
        # misma comprobación que GoalManagerClient::is_connected() en C++.
        return self.count_subscribers(CONTROL_TOPIC) > 1

    def send_next(self) -> None:
        """Manda el siguiente objetivo de la lista."""
        self.current_ += 1
        x, y, yaw = self.goals_[self.current_]
        goal = PoseStamped()
        goal.header.frame_id = self.frame_id_
        goal.header.stamp = self.get_clock().now().to_msg()
        goal.pose.position.x = x
        goal.pose.position.y = y
        goal.pose.orientation.z, goal.pose.orientation.w = yaw_to_quaternion_zw(yaw)
        self.accepted_logged_ = False
        self.last_pose_ = None
        self.covered_ = 0.0
        self.client_.send_goal(goal)
        self.get_logger().info(
            f'[{self.current_ + 1}/{len(self.goals_)}] REQUEST -> ({x:.2f}, {y:.2f}, '
            f'yaw {yaw:.2f})')

    def step(self) -> None:
        """Avanza la misión según el estado del cliente (cada 0.1 s)."""
        if self.current_ < 0:
            # Todavía no se ha mandado nada: esperamos a que EasyNav escuche.
            # ERROR TÍPICO: publicar el objetivo nada más arrancar; si EasyNav
            # aún no está suscrito, el mensaje se pierde y nadie responde.
            if self.connected():
                self.send_next()
            return

        state = self.client_.get_state()
        if state == ClientState.ACCEPTED_AND_NAVIGATING:
            if not self.accepted_logged_:
                self.accepted_logged_ = True
                self.get_logger().info('ACCEPT: EasyNav acepta el objetivo y empieza a navegar')
            self.log_feedback()
        elif state == ClientState.NAVIGATION_FINISHED:
            result = self.client_.get_result()
            secs = result.navigation_time.sec + result.navigation_time.nanosec * 1e-9
            self.finished_ += 1
            self.get_logger().info(
                f'FINISHED: "{result.status_message}" en {secs:.1f} s, '
                f'{self.covered_:.2f} m recorridos, '
                f'a {result.distance_to_goal:.2f} m del objetivo')
            self.next_or_finish()
        elif state in (ClientState.NAVIGATION_FAILED, ClientState.NAVIGATION_REJECTED,
                       ClientState.NAVIGATION_CANCELLED, ClientState.ERROR):
            result = self.client_.get_result()
            self.get_logger().error(
                f'Navegación terminada sin éxito: "{result.status_message}"')
            self.next_or_finish()

    def log_feedback(self) -> None:
        """Integra la distancia recorrida y muestra el progreso cada feedback_period."""
        fb = self.client_.get_feedback()
        pose = fb.current_pose.pose
        # EasyNav aún no rellena distance_covered (ToDo en GoalManager.cpp): la
        # calculamos sumando los desplazamientos entre feedbacks sucesivos.
        if self.last_pose_ is not None:
            self.covered_ += math.hypot(pose.position.x - self.last_pose_.position.x,
                                        pose.position.y - self.last_pose_.position.y)
        self.last_pose_ = pose
        now = self.get_clock().now().nanoseconds * 1e-9
        if now - self.last_feedback_log_ >= self.feedback_period_:
            self.last_feedback_log_ = now
            secs = fb.navigation_time.sec + fb.navigation_time.nanosec * 1e-9
            self.get_logger().info(
                f'FEEDBACK: t={secs:5.1f} s  pose=({pose.position.x:5.2f}, '
                f'{pose.position.y:5.2f})  quedan {fb.distance_to_goal:.2f} m  '
                f'recorridos {self.covered_:.2f} m')

    def next_or_finish(self) -> None:
        """Tras un estado final: reset() y siguiente objetivo, o fin de la misión."""
        # ERROR TÍPICO: olvidar reset(). En un estado final, el cliente ignora
        # cualquier send_goal() («Trying to send new goals in state ...»).
        self.client_.reset()
        if self.current_ + 1 < len(self.goals_):
            self.send_next()
        else:
            self.timer_.cancel()
            self.get_logger().info(
                f'Misión terminada: {self.finished_}/{len(self.goals_)} objetivos alcanzados. '
                'Ctrl+C para salir.')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: crea el nodo y lo hace girar hasta Ctrl+C."""
    try:
        with rclpy.init(args=args):
            node = EasyNavGoalClient()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
