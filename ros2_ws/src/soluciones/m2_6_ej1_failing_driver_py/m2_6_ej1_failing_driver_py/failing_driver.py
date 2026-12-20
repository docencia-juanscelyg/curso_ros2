"""
Driver gestionado que falla a propósito (solución del ejercicio 1 del módulo 2.6).

Qué hace
--------
``failing_driver`` es un lidar simulado como nodo lifecycle, igual que
``lidar_driver``, pero con dos fallos que se activan por parámetro:

- ``connect_failures`` (int, 2): número de veces que ``on_configure`` devuelve
  FAILURE («el lidar no responde») antes de conectar. Simula un sensor que
  tarda en arrancar. Una transición que devuelve FAILURE **no cambia** el
  estado: el nodo sigue en unconfigured y se puede volver a intentar.
- ``crash_on_activate`` (bool, False): ``on_activate`` lanza una excepción
  (cable desconectado). Una excepción no es un FAILURE: el nodo pasa por el
  estado de transición ErrorProcessing y se llama a ``on_error``. Si
  ``on_error`` devuelve SUCCESS, el nodo vuelve a unconfigured; si devuelve
  FAILURE, termina en finalized.

Cuando conecta, publica en ``/scan`` (``sensor_msgs/msg/LaserScan``) un barrido
de una sala circular de 2 m a 10 Hz.

Conceptos de ROS 2 que demuestra
--------------------------------
- Diferencia entre FAILURE (la transición se rechaza) y ERROR/excepción
  (``on_error`` decide si el nodo se recupera o se finaliza).
- Reintentos de ``configure`` sin reiniciar el proceso.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m2_6_ej1_failing_driver_py
    ros2 run m2_6_ej1_failing_driver_py failing_driver
    # En otra terminal, varias veces hasta que conecte:
    ros2 lifecycle set /failing_driver configure
    ros2 lifecycle get /failing_driver
    # Con el fallo en activate:
    ros2 run m2_6_ej1_failing_driver_py failing_driver --ros-args -p crash_on_activate:=true

Documentación oficial
---------------------
- Nodos gestionados: https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html
- Diseño (estados y ErrorProcessing): https://design.ros2.org/articles/node_lifecycle.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import math

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.lifecycle import LifecycleNode, LifecyclePublisher, LifecycleState
from rclpy.lifecycle import TransitionCallbackReturn
from rclpy.timer import Timer
from sensor_msgs.msg import LaserScan


class FailingDriver(LifecycleNode):
    """Lidar simulado que falla al configurar y, si se pide, al activar."""

    def __init__(self) -> None:
        super().__init__('failing_driver')
        self.declare_parameter('connect_failures', 2)
        self.declare_parameter('crash_on_activate', False)
        # Cuántos configure se han intentado: vive en el nodo, no en los
        # parámetros, porque es estado interno del «hardware» simulado.
        self.attempts_ = 0
        self.scan_pub_: LifecyclePublisher[LaserScan] | None = None
        self.timer_: Timer | None = None
        self.finalized_ = False

    def on_configure(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Intenta «conectar» con el lidar; falla las primeras veces."""
        self.attempts_ += 1
        failures: int = self.get_parameter('connect_failures').value
        if self.attempts_ <= failures:
            # FAILURE = «no he podido, pero no ha pasado nada grave». El nodo
            # se queda en unconfigured, sin recursos a medio crear.
            # ERROR TÍPICO: crear el publicador ANTES de comprobar el hardware
            # y devolver FAILURE sin liberarlo: el siguiente configure crearía
            # un segundo publicador.
            self.get_logger().warning(
                f'on_configure: el lidar no responde (intento {self.attempts_}); '
                'devuelvo FAILURE')
            return TransitionCallbackReturn.FAILURE
        self.scan_pub_ = self.create_lifecycle_publisher(LaserScan, 'scan', 10)
        self.get_logger().info(f'on_configure: lidar conectado al intento {self.attempts_}')
        return TransitionCallbackReturn.SUCCESS

    def on_activate(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Activa la publicación; puede «perder el cable» si se pide."""
        if self.get_parameter('crash_on_activate').value:
            # Una excepción NO es un FAILURE: rclpy la captura, la escribe en el
            # log y lleva el nodo a ErrorProcessing, donde se llama a on_error.
            raise RuntimeError('cable del lidar desconectado')
        result = super().on_activate(state)
        self.timer_ = self.create_timer(0.1, self.publish_scan)
        self.get_logger().info('on_activate: publicando en /scan')
        return result

    def on_deactivate(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Para el timer (no es una entidad gestionada)."""
        if self.timer_ is not None:
            self.destroy_timer(self.timer_)
            self.timer_ = None
        self.get_logger().info('on_deactivate: publicación detenida')
        return super().on_deactivate(state)

    def on_cleanup(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Libera el publicador."""
        self.release()
        self.get_logger().info('on_cleanup: recursos liberados')
        return TransitionCallbackReturn.SUCCESS

    def on_shutdown(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Libera todo antes de terminar."""
        self.release()
        self.finalized_ = True
        self.get_logger().info(f'on_shutdown: apagado desde el estado "{state.label}"')
        return TransitionCallbackReturn.SUCCESS

    def on_error(self, state: LifecycleState) -> TransitionCallbackReturn:
        """Recupera el nodo tras una excepción en una transición."""
        # Dejamos el nodo limpio (sin publicador ni timer) y devolvemos SUCCESS:
        # vuelve a unconfigured y se puede reintentar desde configure.
        # Con FAILURE iría a finalized y habría que reiniciar el proceso.
        self.release()
        self.get_logger().error(
            f'on_error: falló una transición desde "{state.label}"; '
            'recursos liberados, vuelvo a unconfigured')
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
        """Publica una sala circular de 2 m, 360 muestras."""
        if self.scan_pub_ is None:
            return
        msg = LaserScan()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'laser_link'
        msg.angle_min = -math.pi
        msg.angle_increment = 2.0 * math.pi / 360
        msg.angle_max = msg.angle_min + msg.angle_increment * 359
        msg.range_min = 0.12
        msg.range_max = 10.0
        msg.ranges = [2.0] * 360
        self.scan_pub_.publish(msg)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada."""
    try:
        with rclpy.init(args=args):
            node = FailingDriver()
            try:
                rclpy.spin(node)
            finally:
                # Igual que en lidar_driver: con Ctrl+C el contexto ya está
                # apagado y no se puede pedir shutdown; liberamos a mano.
                if not node.finalized_:
                    node.release()
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
