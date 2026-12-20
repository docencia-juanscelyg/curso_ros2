"""
Servidor auxiliar /get_status (solución del ejercicio 3 del módulo 1.5, Python).

Qué hace
--------
Ofrece ``/get_status`` (``std_srvs/srv/Trigger``) y responde siempre
``success = True`` con un mensaje numerado. Sirve de "otro extremo" para
demostrar el bloqueo de ``blocking_client`` y la solución de ``nonblocking_client``.

Conceptos de ROS 2 que demuestra
--------------------------------
- Servicio sin datos de petición: ``std_srvs/srv/Trigger``.

Cómo compilarlo y ejecutarlo
----------------------------
    ros2 run m1_5_ej3_deadlock_py status_server

Documentación oficial
---------------------
https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Services.html
"""

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_srvs.srv import Trigger


class StatusServer(Node):
    """Responde a /get_status con un mensaje numerado."""

    def __init__(self) -> None:
        super().__init__('status_server')
        self.count_: int = 0
        self.srv_ = self.create_service(Trigger, '/get_status', self.handle_request)
        self.get_logger().info('Servicio /get_status listo.')

    def handle_request(
        self, request: Trigger.Request, response: Trigger.Response
    ) -> Trigger.Response:
        """Trigger no tiene campos de petición: solo rellenamos la respuesta."""
        # ERROR TÍPICO: llamar a este método "handle". Node ya tiene un atributo
        # interno self.handle y lo sobrescribiríamos: el nodo falla al crearse con
        # "TypeError: 'method' object does not support the context manager protocol".
        # Evita nombres como handle, context, executor o clock en tus nodos.
        self.count_ += 1
        response.success = True
        response.message = f'todo en orden (respuesta {self.count_})'
        return response


def main(args: list[str] | None = None) -> None:
    """Punto de entrada."""
    try:
        with rclpy.init(args=args):
            node = StatusServer()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
