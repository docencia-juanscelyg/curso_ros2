"""
Cliente que SE BLOQUEA (solución del ejercicio 3 del módulo 1.5, Python).

Qué hace
--------
Cada segundo, dentro del callback de un timer, llama a ``/get_status`` con la
llamada SÍNCRONA ``client.call()``. Con el executor por defecto (un solo hilo)
el nodo se queda bloqueado para siempre en la primera llamada. Este archivo es
un ejemplo de lo que NO hay que hacer: compáralo con ``nonblocking_client.py``.

Por qué se bloquea
------------------
1. El executor (un solo hilo) ejecuta el callback del timer.
2. ``client.call()`` envía la petición y espera a que el future se complete.
3. Pero el future solo se completa cuando el executor procesa la respuesta...
   y el executor está ocupado esperando dentro de nuestro callback.
4. Nadie puede avanzar: es un interbloqueo (deadlock).

Conceptos de ROS 2 que demuestra
--------------------------------
- Llamada síncrona frente a asíncrona.
- Los callbacks comparten el hilo del executor (más detalles en el módulo 2.5).

Cómo compilarlo y ejecutarlo
----------------------------
    ros2 run m1_5_ej3_deadlock_py status_server      # terminal 1
    ros2 run m1_5_ej3_deadlock_py blocking_client    # terminal 2: se queda colgado

Documentación oficial
---------------------
https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html
"""

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_srvs.srv import Trigger


class BlockingClient(Node):
    """Cliente que llama de forma síncrona desde un callback (MAL)."""

    def __init__(self) -> None:
        super().__init__('blocking_client')
        self.client_ = self.create_client(Trigger, '/get_status')
        self.timer_ = self.create_timer(1.0, self.timer_callback)

    def timer_callback(self) -> None:
        """Llama al servicio de forma síncrona: aquí se produce el bloqueo."""
        if not self.client_.service_is_ready():
            self.get_logger().info('Esperando a /get_status...')
            return
        self.get_logger().info('Llamando a /get_status de forma síncrona...')
        # ERROR TÍPICO: client.call() dentro de un callback con un executor de un
        # solo hilo. La línea siguiente no termina nunca.
        response = self.client_.call(Trigger.Request())
        # Nunca se llega aquí. (call() devuelve None solo si se le pasa timeout_sec
        # y vence; poner un timeout oculta el síntoma, pero no arregla el diseño).
        if response is not None:
            self.get_logger().info(f'Respuesta: {response.message}')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada."""
    try:
        with rclpy.init(args=args):
            node = BlockingClient()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
