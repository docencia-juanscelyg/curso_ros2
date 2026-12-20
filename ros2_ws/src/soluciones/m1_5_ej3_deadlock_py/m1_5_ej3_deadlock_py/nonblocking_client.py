"""
Cliente que NO se bloquea (solución del ejercicio 3 del módulo 1.5, Python).

Qué hace
--------
Igual que ``blocking_client``, pero usa ``call_async`` y un callback de
finalización (``add_done_callback``). El callback del timer solo ENVÍA la
petición y termina enseguida; cuando llega la respuesta, el executor (que está
libre) ejecuta el callback de finalización.

Conceptos de ROS 2 que demuestra
--------------------------------
- ``call_async`` + ``Future.add_done_callback``: la forma correcta de llamar a un
  servicio desde un callback.
- Evitar peticiones solapadas con un indicador "petición en curso".

Cómo compilarlo y ejecutarlo
----------------------------
    ros2 run m1_5_ej3_deadlock_py status_server       # terminal 1
    ros2 run m1_5_ej3_deadlock_py nonblocking_client  # terminal 2

Documentación oficial
---------------------
https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html
"""

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.task import Future
from std_srvs.srv import Trigger


class NonBlockingClient(Node):
    """Cliente que llama de forma asíncrona desde un callback (BIEN)."""

    def __init__(self) -> None:
        super().__init__('nonblocking_client')
        self.client_ = self.create_client(Trigger, '/get_status')
        # Si el servidor tardara más de 1 s, no queremos acumular peticiones.
        self.pending_: bool = False
        self.timer_ = self.create_timer(1.0, self.timer_callback)

    def timer_callback(self) -> None:
        """Envía la petición y vuelve inmediatamente."""
        if not self.client_.service_is_ready():
            self.get_logger().info('Esperando a /get_status...')
            return
        if self.pending_:
            return
        self.get_logger().info('Llamando a /get_status de forma asíncrona...')
        self.pending_ = True
        future = self.client_.call_async(Trigger.Request())
        # El callback de finalización se ejecutará en el executor cuando llegue
        # la respuesta. Aquí no esperamos: el callback del timer termina ya.
        future.add_done_callback(self.response_callback)

    def response_callback(self, future: Future) -> None:
        """Se ejecuta cuando la respuesta ha llegado."""
        self.pending_ = False
        response = future.result()
        if response is not None:
            self.get_logger().info(f'Respuesta: {response.message}')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada."""
    try:
        with rclpy.init(args=args):
            node = NonBlockingClient()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
