"""
Gestor de ciclo de vida propio (solución del reto, ejercicio 3 del módulo 2.6).

Qué hace
--------
``lifecycle_manager`` lleva a active, en orden, una lista de nodos lifecycle:

1. Espera a que cada nodo ofrezca su servicio ``<nodo>/change_state``.
2. Configura TODOS los nodos, uno detrás de otro, en el orden de la lista.
3. Activa TODOS los nodos, en el mismo orden.

Si una transición falla (o no responde a tiempo), se detiene y lo dice en el
log: no tiene sentido activar el planificador si el lidar no se ha
configurado. Es la idea del ``lifecycle_manager`` de Nav2, en pequeño.

Parámetros
----------
``node_names`` (lista de nombres, ``['front_lidar', 'rear_lidar']``) y
``service_timeout`` (segundos, 10.0).

Conceptos de ROS 2 que demuestra
--------------------------------
- Servicios ``lifecycle_msgs/srv/ChangeState`` y ``GetState`` que crea cada
  nodo gestionado.
- Orquestación ordenada de varios nodos desde código (lo mismo que hace
  ``ros2 lifecycle set`` a mano).
- Llamadas asíncronas esperadas desde ``main`` con ``spin_until_future_complete``
  (fuera de cualquier callback, así que no hay interbloqueo; ver módulo 2.5).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-up-to m2_6_ej3_lifecycle_manager_py
    ros2 launch m2_6_ej3_lifecycle_manager_py two_lidars.launch.py

Documentación oficial
---------------------
- Nodos gestionados: https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html
- Diseño (servicios del ciclo de vida): https://design.ros2.org/articles/node_lifecycle.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

from typing import Any

from lifecycle_msgs.msg import Transition
from lifecycle_msgs.srv import ChangeState, GetState
import rclpy
from rclpy.client import Client
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


class LifecycleManager(Node):
    """Configura y activa una lista de nodos lifecycle, en orden."""

    def __init__(self) -> None:
        super().__init__('lifecycle_manager')
        self.declare_parameter('node_names', ['front_lidar', 'rear_lidar'])
        self.declare_parameter('service_timeout', 10.0)
        self.node_names_: list[str] = list(self.get_parameter('node_names').value)
        self.timeout_: float = self.get_parameter('service_timeout').value

        # Un cliente de change_state y otro de get_state por nodo gestionado.
        # Los servicios cuelgan del nombre completo del nodo:
        # /front_lidar/change_state, /front_lidar/get_state...
        self.change_clients_: dict[str, Client[Any, Any]] = {}
        self.get_clients_: dict[str, Client[Any, Any]] = {}
        for name in self.node_names_:
            base = '/' + name.lstrip('/')
            self.change_clients_[name] = self.create_client(ChangeState, f'{base}/change_state')
            self.get_clients_[name] = self.create_client(GetState, f'{base}/get_state')

    def call(self, client: Client[Any, Any], request: Any) -> Any | None:
        """Llama a un servicio y espera la respuesta como mucho ``service_timeout`` s."""
        future = client.call_async(request)
        # spin_until_future_complete hace girar el nodo hasta que llega la
        # respuesta. Se llama desde main(), NO desde un callback: dentro de un
        # callback con el executor de un hilo nos quedaríamos bloqueados.
        rclpy.spin_until_future_complete(self, future, timeout_sec=self.timeout_)
        if not future.done():
            client.remove_pending_request(future)
            return None
        return future.result()

    def get_state(self, name: str) -> str:
        """Devuelve la etiqueta del estado actual de un nodo ('?' si no responde)."""
        response = self.call(self.get_clients_[name], GetState.Request())
        return response.current_state.label if response is not None else '?'

    def change_state(self, name: str, transition_id: int, label: str) -> bool:
        """Pide una transición a un nodo y comprueba el resultado."""
        request = ChangeState.Request()
        request.transition.id = transition_id
        response = self.call(self.change_clients_[name], request)
        if response is None:
            self.get_logger().error(f'{name}: sin respuesta a "{label}"')
            return False
        if not response.success:
            # success=False: el nodo rechazó la transición (no existe desde su
            # estado actual) o su callback devolvió FAILURE.
            self.get_logger().error(
                f'{name}: "{label}" ha fallado; el nodo sigue en {self.get_state(name)}')
            return False
        self.get_logger().info(f'{name}: {label} -> {self.get_state(name)}')
        return True

    def startup(self) -> bool:
        """Espera a los nodos, los configura todos y luego los activa todos."""
        for name in self.node_names_:
            # ERROR TÍPICO: llamar al servicio sin esperar a que exista. Si el
            # nodo aún está arrancando, la petición no llega a nadie.
            if not self.change_clients_[name].wait_for_service(timeout_sec=self.timeout_):
                self.get_logger().error(f'{name}: no ofrece change_state; ¿está lanzado?')
                return False
        self.get_logger().info(f'Nodos encontrados: {", ".join(self.node_names_)}')

        # Primero se configuran todos y después se activan todos: así ningún
        # nodo empieza a publicar mientras otro aún no está listo para leer.
        steps = ((Transition.TRANSITION_CONFIGURE, 'configure'),
                 (Transition.TRANSITION_ACTIVATE, 'activate'))
        for transition_id, label in steps:
            for name in self.node_names_:
                if not self.change_state(name, transition_id, label):
                    self.get_logger().error('Arranque abortado')
                    return False
        self.get_logger().info('Todos los nodos están activos')
        return True


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: hace el arranque y termina."""
    try:
        with rclpy.init(args=args):
            node = LifecycleManager()
            try:
                node.startup()
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
