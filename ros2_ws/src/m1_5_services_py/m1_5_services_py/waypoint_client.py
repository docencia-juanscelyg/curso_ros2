"""
Cliente del servicio /get_waypoint (módulo 1.5, versión Python).

Qué hace
--------
Recibe el nombre de un punto de interés como argumento, espera a que el
servicio ``/get_waypoint`` esté disponible, le envía la petición de forma
ASÍNCRONA y escribe la respuesta. Después termina.

Conceptos de ROS 2 que demuestra
--------------------------------
- Cliente de servicio: ``create_client`` y ``wait_for_service``.
- Llamada asíncrona: ``call_async`` devuelve un *future* (un "resultado que
  llegará más tarde").
- ``rclpy.spin_until_future_complete``: procesa callbacks hasta que el future
  se completa.
- Separar los argumentos propios de los argumentos de ROS (``remove_ros_args``).

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-up-to m1_5_services_py
    source install/setup.bash
    ros2 run m1_5_services_py waypoint_server        # terminal 1
    ros2 run m1_5_services_py waypoint_client kitchen   # terminal 2

Documentación oficial
---------------------
- Tutorial: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Py-Service-And-Client.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import sys

from curso_interfaces.srv import GetWaypoint
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.utilities import remove_ros_args


class WaypointClient(Node):
    """Nodo que pregunta por la posición de un punto con nombre."""

    def __init__(self) -> None:
        super().__init__('waypoint_client')
        # --- Cliente ----------------------------------------------------------
        # El tipo y el nombre deben coincidir EXACTAMENTE con los del servidor.
        # ERROR TÍPICO: escribir 'get_waypoints' o usar otro tipo de servicio:
        # wait_for_service() nunca termina porque ese servicio no existe.
        self.client_ = self.create_client(GetWaypoint, '/get_waypoint')

    def wait_for_server(self) -> bool:
        """Espera a que el servidor aparezca en el grafo (máx. 5 intentos)."""
        # wait_for_service(timeout_sec) devuelve False si vence el tiempo.
        # Esperar en un bucle con mensajes es más amable que bloquear sin
        # avisar: quien ejecuta el cliente sabe qué está pasando.
        for _ in range(5):
            if self.client_.wait_for_service(timeout_sec=1.0):
                return True
            self.get_logger().info('Esperando al servicio /get_waypoint...')
        return False

    def request_waypoint(self, name: str) -> GetWaypoint.Response | None:
        """Envía la petición de forma asíncrona y espera la respuesta."""
        request = GetWaypoint.Request()
        request.name = name
        # --- Llamada ASÍNCRONA ------------------------------------------------
        # call_async() envía la petición y vuelve INMEDIATAMENTE con un future.
        # La respuesta la recibe el executor mientras hacemos spin; por eso
        # usamos spin_until_future_complete, que hace spin hasta que el future
        # tiene resultado (o vence el timeout).
        future = self.client_.call_async(request)
        rclpy.spin_until_future_complete(self, future, timeout_sec=5.0)
        if not future.done():
            self.get_logger().error('El servidor no respondió en 5 s')
            return None
        return future.result()


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: ros2 run m1_5_services_py waypoint_client <nombre>."""
    # remove_ros_args() quita de la lista los argumentos de ROS (--ros-args ...)
    # y deja solo los nuestros: [programa, nombre].
    user_args = remove_ros_args(args if args is not None else sys.argv)
    name = user_args[1] if len(user_args) > 1 else 'kitchen'
    try:
        with rclpy.init(args=args):
            node = WaypointClient()
            try:
                if not node.wait_for_server():
                    node.get_logger().error('El servicio /get_waypoint no está disponible')
                    return
                response = node.request_waypoint(name)
                if response is None:
                    return
                if response.found:
                    node.get_logger().info(
                        f'{name}: x={response.position.x:.2f}, y={response.position.y:.2f}')
                else:
                    node.get_logger().warning(f'No encontrado: {response.message}')
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
