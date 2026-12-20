"""
Demostración de un callback lento que bloquea a los demás (módulo 2.5, Python).

Qué hace
--------
El nodo ``blocking_demo`` tiene dos timers:

- ``heartbeat`` (10 Hz): debería ejecutarse cada 100 ms. Mide el hueco real
  entre dos ejecuciones, avisa si se retrasa y publica un contador en
  ``/heartbeat`` (``std_msgs/msg/UInt32``) para poder medirlo con
  ``ros2 topic hz``.
- ``slow_work`` (cada 3 s): simula un procesamiento pesado que tarda 2 s.

Con los parámetros eliges el executor y los callback groups, y ves en la salida
cuándo el trabajo lento bloquea al heartbeat y cuándo no.

Parámetros
----------
- ``executor`` (string, ``single``): ``single`` (SingleThreadedExecutor) o
  ``multi`` (MultiThreadedExecutor). Se lee al arrancar.
- ``num_threads`` (int, 4): hilos del executor multihilo.
- ``callback_groups`` (string, ``none``): ``none`` (los dos timers en el grupo
  por defecto del nodo, que es mutuamente excluyente), ``separate`` (un grupo
  MutuallyExclusive para cada timer) o ``reentrant`` (los dos en un único grupo
  Reentrant).
- ``heartbeat_hz`` (double, 10.0), ``slow_period`` (double, 3.0) y
  ``slow_duration`` (double, 2.0).

Conceptos de ROS 2 que demuestra
--------------------------------
- SingleThreadedExecutor frente a MultiThreadedExecutor.
- Callback groups: MutuallyExclusiveCallbackGroup y ReentrantCallbackGroup.
- Crear el executor a mano en lugar de usar ``rclpy.spin()``.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m2_5_executors_py
    source install/setup.bash
    ros2 run m2_5_executors_py blocking_demo                      # bloqueo
    # arreglado:
    ros2 run m2_5_executors_py blocking_demo --ros-args -p executor:=multi -p callback_groups:=separate

Documentación oficial
---------------------
- Executors: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html
- Callback groups: https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import time

import rclpy
from rclpy.callback_groups import (CallbackGroup, MutuallyExclusiveCallbackGroup,
                                   ReentrantCallbackGroup)
from rclpy.executors import (Executor, ExternalShutdownException, MultiThreadedExecutor,
                             SingleThreadedExecutor)
from rclpy.node import Node
from std_msgs.msg import UInt32

EXECUTOR_KINDS = ('single', 'multi')
GROUP_MODES = ('none', 'separate', 'reentrant')


class BlockingDemo(Node):
    """Nodo con un timer rápido (heartbeat) y otro lento (slow_work)."""

    def __init__(self) -> None:
        super().__init__('blocking_demo')

        # --- Parámetros ------------------------------------------------------
        # 'executor' y 'num_threads' no los usa el nodo, sino main(), que crea
        # el executor. Los declaramos aquí para poder darlos con --ros-args -p.
        # ERROR TÍPICO: llamar al atributo self.executor; ese nombre ya existe en
        # rclpy.node.Node (es el executor al que está añadido el nodo).
        self.executor_kind_: str = self.declare_parameter('executor', 'single').value
        self.num_threads_: int = self.declare_parameter('num_threads', 4).value
        self.group_mode_: str = self.declare_parameter('callback_groups', 'none').value
        heartbeat_hz: float = self.declare_parameter('heartbeat_hz', 10.0).value
        slow_period: float = self.declare_parameter('slow_period', 3.0).value
        self.slow_duration_: float = self.declare_parameter('slow_duration', 2.0).value

        if self.executor_kind_ not in EXECUTOR_KINDS:
            raise ValueError(f'executor debe ser uno de {EXECUTOR_KINDS}')
        if self.group_mode_ not in GROUP_MODES:
            raise ValueError(f'callback_groups debe ser uno de {GROUP_MODES}')

        # --- Callback groups -------------------------------------------------
        # Un callback group dice al executor qué callbacks pueden ejecutarse a la
        # vez:
        #  - MutuallyExclusive: como mucho uno del grupo en cada momento.
        #  - Reentrant: cualquier número a la vez (incluso el mismo callback).
        # Si no indicas grupo, el callback va al grupo por defecto del nodo, que
        # es MutuallyExclusive: aunque haya varios hilos, los timers del nodo se
        # ejecutarían de uno en uno.
        # Guardamos los grupos como atributos: si se destruyeran, el executor
        # dejaría de ver sus callbacks.
        heartbeat_group: CallbackGroup | None = None
        slow_group: CallbackGroup | None = None
        if self.group_mode_ == 'separate':
            heartbeat_group = MutuallyExclusiveCallbackGroup()
            slow_group = MutuallyExclusiveCallbackGroup()
        elif self.group_mode_ == 'reentrant':
            heartbeat_group = slow_group = ReentrantCallbackGroup()
        self.groups_ = (heartbeat_group, slow_group)

        # --- Publicador y timers ---------------------------------------------
        self.heartbeat_pub_ = self.create_publisher(UInt32, 'heartbeat', 10)
        self.period_ms_ = 1000.0 / heartbeat_hz
        self.beats_ = 0
        self.max_gap_ms_ = 0.0
        # time.monotonic(): reloj del sistema que nunca va hacia atrás. Medimos
        # tiempo real de CPU/pared, no el tiempo de ROS (que podría ser simulado).
        self.last_beat_ = time.monotonic()
        self.heartbeat_timer_ = self.create_timer(
            1.0 / heartbeat_hz, self.heartbeat_callback, callback_group=heartbeat_group)
        self.slow_timer_ = self.create_timer(
            slow_period, self.slow_callback, callback_group=slow_group)

    def heartbeat_callback(self) -> None:
        """Mide el hueco desde el último latido y lo publica."""
        now = time.monotonic()
        gap_ms = (now - self.last_beat_) * 1000.0
        self.last_beat_ = now
        self.beats_ += 1
        self.max_gap_ms_ = max(self.max_gap_ms_, gap_ms)

        # Un retraso de más del 50 % del periodo es anómalo: lo contamos al momento.
        if gap_ms > 1.5 * self.period_ms_:
            self.get_logger().warning(
                f'heartbeat #{self.beats_} con retraso: {gap_ms:.0f} ms '
                f'(esperado {self.period_ms_:.0f} ms)')

        # Resumen una vez por segundo (cada 10 latidos a 10 Hz).
        if self.beats_ % round(1000.0 / self.period_ms_) == 0:
            self.get_logger().info(
                f'heartbeat #{self.beats_}: hueco máximo en el último segundo = '
                f'{self.max_gap_ms_:.0f} ms')
            self.max_gap_ms_ = 0.0

        self.heartbeat_pub_.publish(UInt32(data=self.beats_))

    def slow_callback(self) -> None:
        """Simula un procesamiento pesado (p. ej., planificar una ruta)."""
        self.get_logger().info(f'slow_work: empieza ({self.slow_duration_:.1f} s)')
        # time.sleep libera el GIL de Python, así que otro hilo del executor puede
        # trabajar mientras tanto. Con cálculo puro en Python (bucles), el GIL
        # impediría el paralelismo real aunque hubiera varios hilos.
        # ERROR TÍPICO: hacer trabajo largo en un callback con el executor de un
        # solo hilo; todos los demás callbacks del nodo se quedan esperando.
        time.sleep(self.slow_duration_)
        self.get_logger().info('slow_work: termina')


def make_executor(kind: str, num_threads: int) -> Executor:
    """Crea el executor pedido."""
    # SingleThreadedExecutor: un único hilo ejecuta los callbacks listos, de uno
    # en uno. Es lo que usa rclpy.spin() por dentro.
    # MultiThreadedExecutor: un conjunto de hilos; la concurrencia real la
    # limitan los callback groups.
    if kind == 'multi':
        return MultiThreadedExecutor(num_threads=num_threads)
    return SingleThreadedExecutor()


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: crea el nodo y el executor elegido y hace spin."""
    try:
        with rclpy.init(args=args):
            node = BlockingDemo()
            # En lugar de rclpy.spin(node) creamos el executor a mano para poder
            # elegir su tipo. add_node() le entrega los callbacks del nodo.
            executor = make_executor(node.executor_kind_, node.num_threads_)
            executor.add_node(node)
            node.get_logger().info(
                f'executor={node.executor_kind_}, callback_groups={node.group_mode_}')
            try:
                executor.spin()
            finally:
                executor.shutdown()
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
