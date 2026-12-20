"""
Tortuga perseguidora con tf2 (solución del módulo 2.1, ejercicio 2, Python).

Qué hace
--------
Crea el nodo ``turtle_chaser``:

1. Al arrancar, pide a turtlesim (servicio ``/spawn``) una segunda tortuga,
   ``chaser`` (``turtle2`` por defecto).
2. Diez veces por segundo pregunta a tf2 dónde está ``target_frame`` visto
   desde ``chaser`` (``lookup_transform(chaser, target_frame, ...)``). El
   resultado es directamente el vector "de mí al objetivo" en mis ejes.
3. Con ese vector calcula una velocidad (control proporcional) y la publica
   en ``/<chaser>/cmd_vel`` (``geometry_msgs/msg/Twist``, el tipo que usa turtlesim).

Parámetros
----------
- ``target_frame`` (string, turtle1): frame que se persigue. El reto usa ``carrot1``.
- ``chaser`` (string, turtle2): nombre de la tortuga perseguidora.
- ``linear_gain`` (double, 0.5) y ``angular_gain`` (double, 4.0): ganancias.

Conceptos de ROS 2 que demuestra
--------------------------------
- ``lookup_transform`` entre dos frames hermanos (world -> turtle1 y
  world -> turtle2): tf2 recorre el árbol y compone las transformaciones.
- Cliente de servicio asíncrono dentro de un timer (sin bloquear el executor).

Cómo ejecutarlo
---------------
    ros2 launch m2_1_ej2_turtle_chaser_py turtle_chase.launch.py
    ros2 run turtlesim turtle_teleop_key                # en otra terminal

Documentación oficial
---------------------
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Listener-Py.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import math

from geometry_msgs.msg import Twist
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.task import Future
from rclpy.time import Time
from tf2_ros import TransformException
from tf2_ros.buffer import Buffer
from tf2_ros.transform_listener import TransformListener
from turtlesim_msgs.srv import Spawn


class TurtleChaser(Node):
    """Mueve la tortuga chaser hacia target_frame usando tf2."""

    def __init__(self) -> None:
        super().__init__('turtle_chaser')
        self.target_frame_: str = self.declare_parameter('target_frame', 'turtle1').value
        self.chaser_: str = self.declare_parameter('chaser', 'turtle2').value
        self.linear_gain_: float = self.declare_parameter('linear_gain', 0.5).value
        self.angular_gain_: float = self.declare_parameter('angular_gain', 4.0).value

        self.tf_buffer_ = Buffer()
        self.tf_listener_ = TransformListener(self.tf_buffer_, self)

        # Estado del spawn: None = sin pedir, Future = pedido, True = listo.
        self.spawn_client_ = self.create_client(Spawn, '/spawn')
        self.spawn_future_: Future | None = None
        self.spawned_ = False

        self.publisher_ = self.create_publisher(Twist, f'/{self.chaser_}/cmd_vel', 10)
        self.timer_ = self.create_timer(0.1, self.timer_callback)
        self.get_logger().info(f'{self.chaser_} perseguirá a {self.target_frame_}')

    def request_spawn(self) -> None:
        """Pide la tortuga perseguidora sin bloquear (una sola vez)."""
        # ERROR TÍPICO: llamar a wait_for_service() o a spin_until_future_complete()
        # dentro de un callback. Bloquea el executor y el nodo deja de procesar
        # mensajes (en el módulo 1.5 se vio este interbloqueo).
        if not self.spawn_client_.service_is_ready():
            return
        request = Spawn.Request()
        request.x, request.y, request.theta = 4.0, 2.0, 0.0
        request.name = self.chaser_
        self.spawn_future_ = self.spawn_client_.call_async(request)

    def timer_callback(self) -> None:
        """Gestiona el spawn y, cuando la tortuga existe, la persigue."""
        if not self.spawned_:
            if self.spawn_future_ is None:
                self.request_spawn()
            elif self.spawn_future_.done():
                # Si la tortuga ya existía (segunda ejecución), turtlesim
                # responde con el nombre vacío: lo aceptamos y seguimos.
                response = self.spawn_future_.result()
                if response is not None and response.name:
                    self.get_logger().info(f'Tortuga {self.chaser_} creada')
                else:
                    self.get_logger().info(f'Uso la tortuga {self.chaser_} ya existente')
                self.spawned_ = True
            return

        # lookup_transform(DESTINO=chaser, ORIGEN=target): la traslación es la
        # posición del objetivo expresada en los ejes de la perseguidora.
        try:
            t = self.tf_buffer_.lookup_transform(self.chaser_, self.target_frame_, Time())
        except TransformException as ex:
            self.get_logger().info(
                f'Esperando la TF {self.chaser_} -> {self.target_frame_}: {ex}',
                throttle_duration_sec=2.0)
            return

        dx = t.transform.translation.x
        dy = t.transform.translation.y
        distance = math.hypot(dx, dy)
        cmd = Twist()
        # Control proporcional: girar hacia el objetivo y avanzar más rápido
        # cuanto más lejos esté. Muy cerca, parar para no "temblar".
        if distance > 0.2:
            cmd.angular.z = self.angular_gain_ * math.atan2(dy, dx)
            cmd.linear.x = self.linear_gain_ * distance
        self.publisher_.publish(cmd)
        self.get_logger().info(
            f'Distancia a {self.target_frame_}: {distance:.2f} m', throttle_duration_sec=2.0)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada declarado en setup.py."""
    try:
        with rclpy.init(args=args):
            node = TurtleChaser()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
