"""
Driver de un lidar simulado como nodo gestionado (módulo 2.6, Python).

Qué hace
--------
``lidar_driver`` es un nodo lifecycle que simula un lidar 2D. No publica nada
hasta que alguien lo lleva por sus estados:

- ``configure`` (unconfigured -> inactive): lee los parámetros y crea el
  publicador de ``/scan`` (``sensor_msgs/msg/LaserScan``). Es el momento de
  abrir el puerto serie de un lidar real y comprobar que responde.
- ``activate`` (inactive -> active): activa el publicador y arranca el timer
  que publica los barridos.
- ``deactivate`` (active -> inactive): para el timer; el hardware sigue listo.
- ``cleanup`` (inactive -> unconfigured): libera el publicador.
- ``shutdown`` (cualquiera -> finalized): libera todo antes de terminar.
- ``on_error``: se ejecuta si un callback de transición lanza una excepción.

Parámetros (se leen en configure)
---------------------------------
``frame_id`` (``laser_link``), ``rate_hz`` (10.0), ``num_samples`` (360),
``range_min`` (0.12), ``range_max`` (10.0) y ``room_radius`` (2.0, distancia
media a las «paredes» simuladas).

Conceptos de ROS 2 que demuestra
--------------------------------
- ``rclpy.lifecycle.LifecycleNode`` y sus callbacks ``on_<transición>``.
- Publicador lifecycle: solo entrega mensajes cuando el nodo está activo.
- Servicios y topics que el nodo crea solo: ``~/change_state``, ``~/get_state``,
  ``~/transition_event``...

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m2_6_lifecycle_py
    ros2 run m2_6_lifecycle_py lidar_driver
    # En otra terminal:
    ros2 lifecycle set /lidar_driver configure
    ros2 lifecycle set /lidar_driver activate
    # O todo de una vez, con un launch que hace las transiciones:
    ros2 launch m2_6_lifecycle_py lidar_driver.launch.py

Documentación oficial
---------------------
- Nodos gestionados: https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html
- Diseño: https://design.ros2.org/articles/node_lifecycle.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import math

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.lifecycle import LifecycleNode, LifecyclePublisher, LifecycleState
from rclpy.lifecycle import TransitionCallbackReturn
from rclpy.timer import Timer
from sensor_msgs.msg import LaserScan


class LidarDriver(LifecycleNode):
    """Lidar simulado con ciclo de vida gestionado."""

    def __init__(self) -> None:
        super().__init__('lidar_driver')
        # Los parámetros se DECLARAN en el constructor (así se pueden dar desde
        # la línea de comandos o un launch), pero se LEEN en on_configure: un
        # cleanup + configure vuelve a leerlos sin reiniciar el proceso.
        self.declare_parameter('frame_id', 'laser_link')
        self.declare_parameter('rate_hz', 10.0)
        self.declare_parameter('num_samples', 360)
        self.declare_parameter('range_min', 0.12)
        self.declare_parameter('range_max', 10.0)
        self.declare_parameter('room_radius', 2.0)

        # Recursos que se crean en las transiciones. None = todavía no existen.
        self.scan_pub_: LifecyclePublisher[LaserScan] | None = None
        self.timer_: Timer | None = None
        self.phase_ = 0.0
        # True cuando el nodo llega a finalized (lo usa main() al pulsar Ctrl+C).
        self.finalized_ = False
        self.get_logger().info('Creado en estado unconfigured: esperando "configure"')

    # --- unconfigured -> inactive -------------------------------------------
    def on_configure(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Lee los parámetros y crea el publicador (todavía desactivado)."""
        self.frame_id_: str = self.get_parameter('frame_id').value
        self.rate_hz_: float = self.get_parameter('rate_hz').value
        self.num_samples_: int = self.get_parameter('num_samples').value
        self.range_min_: float = self.get_parameter('range_min').value
        self.range_max_: float = self.get_parameter('range_max').value
        self.room_radius_: float = self.get_parameter('room_radius').value
        if self.rate_hz_ <= 0.0 or self.num_samples_ < 2:
            # FAILURE: la transición no se hace y el nodo vuelve a unconfigured.
            self.get_logger().error('rate_hz debe ser > 0 y num_samples >= 2')
            return TransitionCallbackReturn.FAILURE

        # create_lifecycle_publisher: igual que create_publisher, pero el
        # publicador queda ligado al ciclo de vida. Mientras el nodo no esté
        # activo, publish() no envía nada (y avisa en el log).
        # QoS: profundidad 10 y fiable, como el resto de sensores del curso
        # (en el módulo 2.4 verás el perfil SensorDataQoS).
        self.scan_pub_ = self.create_lifecycle_publisher(LaserScan, 'scan', 10)
        self.get_logger().info(
            # topic_name es el nombre ya resuelto (con remapeos y namespace).
            f'on_configure: publicador {self.scan_pub_.topic_name} creado '
            f'(frame {self.frame_id_}, {self.rate_hz_:.1f} Hz, {self.num_samples_} muestras)')
        return TransitionCallbackReturn.SUCCESS

    # --- inactive -> active ---------------------------------------------------
    def on_activate(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Activa el publicador y arranca el timer de publicación."""
        # ERROR TÍPICO: no llamar a super().on_activate(). La implementación base
        # activa las entidades gestionadas (el publicador lifecycle); sin ella,
        # el nodo dice estar activo, pero /scan no publica nada.
        result = super().on_activate(state)
        self.timer_ = self.create_timer(1.0 / self.rate_hz_, self.publish_scan)
        assert self.scan_pub_ is not None  # lo creó on_configure (y mypy lo exige)
        self.get_logger().info(f'on_activate: publicando en {self.scan_pub_.topic_name}')
        return result

    # --- active -> inactive ---------------------------------------------------
    def on_deactivate(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Para la publicación, pero conserva la configuración."""
        # Los timers NO son entidades gestionadas: hay que pararlos a mano.
        if self.timer_ is not None:
            self.destroy_timer(self.timer_)
            self.timer_ = None
        self.get_logger().info('on_deactivate: publicación detenida')
        return super().on_deactivate(state)

    # --- inactive -> unconfigured ---------------------------------------------
    def on_cleanup(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Libera lo creado en on_configure."""
        self.release()
        self.get_logger().info('on_cleanup: recursos liberados')
        return TransitionCallbackReturn.SUCCESS

    # --- cualquier estado primario -> finalized --------------------------------
    def on_shutdown(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Libera todo antes de terminar, venga del estado que venga."""
        self.release()
        self.finalized_ = True
        self.get_logger().info(f'on_shutdown: apagado desde el estado "{state.label}"')
        return TransitionCallbackReturn.SUCCESS

    # --- error en una transición --------------------------------------------------
    def on_error(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Se llama si un callback de transición lanza una excepción."""
        # SUCCESS -> el nodo vuelve a unconfigured y se puede reintentar.
        # FAILURE -> el nodo pasa a finalized (hay que reiniciar el proceso).
        self.release()
        self.get_logger().error(
            f'on_error: falló una transición desde "{state.label}"; vuelvo a unconfigured')
        return TransitionCallbackReturn.SUCCESS

    def release(self) -> None:
        """Destruye el timer y el publicador si existen."""
        if self.timer_ is not None:
            self.destroy_timer(self.timer_)
            self.timer_ = None
        if self.scan_pub_ is not None:
            self.destroy_lifecycle_publisher(self.scan_pub_)
            self.scan_pub_ = None

    def publish_scan(self) -> None:
        """Publica un barrido simulado: una sala de paredes onduladas que gira."""
        if self.scan_pub_ is None:
            return
        msg = LaserScan()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.frame_id_
        msg.angle_min = -math.pi
        msg.angle_increment = 2.0 * math.pi / self.num_samples_
        msg.angle_max = msg.angle_min + msg.angle_increment * (self.num_samples_ - 1)
        msg.scan_time = 1.0 / self.rate_hz_
        msg.range_min = self.range_min_
        msg.range_max = self.range_max_
        msg.ranges = [
            self.room_radius_ + 0.3 * math.sin(3.0 * (msg.angle_min + i * msg.angle_increment)
                                               + self.phase_)
            for i in range(self.num_samples_)
        ]
        self.phase_ += 0.05
        self.scan_pub_.publish(msg)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada."""
    try:
        with rclpy.init(args=args):
            node = LidarDriver()
            try:
                rclpy.spin(node)
            finally:
                # Ctrl+C detiene spin() pero NO pasa por on_shutdown: el «hardware»
                # quedaría sin liberar. El manejador de Ctrl+C de rclpy ya ha
                # apagado el contexto, así que no se puede pedir la transición
                # shutdown (C++ sí puede, con un callback pre-shutdown): al menos
                # liberamos los recursos a mano.
                # ERROR TÍPICO: confiar en que destroy_node() llama a on_shutdown.
                # No escribimos en el log aquí: con el contexto apagado, el log a
                # /rosout falla con "Failed to publish log message to rosout".
                if not node.finalized_:
                    node.release()
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
