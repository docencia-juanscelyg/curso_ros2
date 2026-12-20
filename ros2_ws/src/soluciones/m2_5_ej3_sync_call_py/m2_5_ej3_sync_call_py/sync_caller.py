"""
Solución del ejercicio 3 del módulo 2.5: llamada síncrona dentro de un callback.

Qué hace
--------
El nodo ``sync_caller`` ofrece el servicio ``/get_status`` (``std_srvs/srv/Trigger``)
y, cada segundo, desde el callback de un timer, se llama a sí mismo de forma
SÍNCRONA (``client.call``) y espera la respuesta como mucho ``timeout`` segundos.

- Con el executor de un hilo, o con varios hilos pero todo en el grupo por
  defecto, la respuesta nunca se procesa: ``call`` agota el tiempo (interbloqueo).
- Con ``executor:=multi`` y ``callback_groups:=separate`` el timer va en su
  propio grupo; otro hilo atiende el servicio y la respuesta, y la llamada funciona.

Parámetros: ``executor`` (``single``/``multi``), ``callback_groups``
(``none``/``separate``) y ``timeout`` (s, 2.0).

Conceptos de ROS 2 que demuestra
--------------------------------
- Por qué ``Client.call()`` dentro de un callback bloquea (módulo 1.5, ejercicio 3).
- Cómo lo evita un MultiThreadedExecutor con callback groups separados.

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m2_5_ej3_sync_call_py
    ros2 run m2_5_ej3_sync_call_py sync_caller
    ros2 run m2_5_ej3_sync_call_py sync_caller --ros-args -p executor:=multi -p callback_groups:=separate

Documentación oficial
---------------------
- https://docs.ros.org/en/rolling/ROS-Framework/interfaces/services/Working-with-services/Sync-Vs-Async.html
- https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import time

import rclpy
from rclpy.callback_groups import CallbackGroup, MutuallyExclusiveCallbackGroup
from rclpy.executors import (Executor, ExternalShutdownException, MultiThreadedExecutor,
                             SingleThreadedExecutor)
from rclpy.node import Node
from std_srvs.srv import Trigger


class SyncCaller(Node):
    """Servidor y cliente de /get_status en el mismo nodo."""

    def __init__(self) -> None:
        super().__init__('sync_caller')
        self.executor_kind_: str = self.declare_parameter('executor', 'single').value
        self.group_mode_: str = self.declare_parameter('callback_groups', 'none').value
        self.timeout_: float = self.declare_parameter('timeout', 2.0).value
        self.requests_ = 0

        # El servidor y el cliente quedan en el grupo por defecto del nodo.
        # El timer es el que puede ir aparte: así, mientras su callback espera,
        # otro hilo puede ejecutar el servidor y entregar la respuesta.
        timer_group: CallbackGroup | None = None
        if self.group_mode_ == 'separate':
            timer_group = MutuallyExclusiveCallbackGroup()
        self.timer_group_ = timer_group

        self.srv_ = self.create_service(Trigger, '/get_status', self.handle_status)
        self.client_ = self.create_client(Trigger, '/get_status')
        self.timer_ = self.create_timer(1.0, self.timer_callback, callback_group=timer_group)

    def handle_status(
        self, request: Trigger.Request, response: Trigger.Response
    ) -> Trigger.Response:
        """Responde siempre que todo va bien."""
        self.requests_ += 1
        response.success = True
        response.message = f'todo en orden (petición #{self.requests_})'
        return response

    def timer_callback(self) -> None:
        """Llama a /get_status y espera la respuesta DENTRO del callback."""
        self.get_logger().info('Llamando a /get_status de forma síncrona...')
        start = time.monotonic()
        try:
            # ERROR TÍPICO: client.call() dentro de un callback con el executor
            # de un solo hilo. call() espera a que el executor procese la
            # respuesta, pero el único hilo está aquí, esperando: nunca llega.
            response = self.client_.call(Trigger.Request(), timeout_sec=self.timeout_)
        except TimeoutError:
            self.get_logger().error(
                f'Sin respuesta en {self.timeout_:.1f} s: interbloqueo (nadie puede '
                'atender el servicio ni la respuesta)')
            return
        elapsed_ms = (time.monotonic() - start) * 1000.0
        if response is not None:
            self.get_logger().info(f'Respuesta en {elapsed_ms:.1f} ms: {response.message}')


def main(args: list[str] | None = None) -> None:
    """Crea el nodo y el executor pedido."""
    try:
        with rclpy.init(args=args):
            node = SyncCaller()
            executor: Executor = (MultiThreadedExecutor(num_threads=4)
                                  if node.executor_kind_ == 'multi'
                                  else SingleThreadedExecutor())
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
