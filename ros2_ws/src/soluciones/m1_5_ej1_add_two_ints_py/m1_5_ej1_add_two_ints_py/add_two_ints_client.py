"""
Cliente del servicio /add_two_ints (solución del ejercicio 1 del módulo 1.5, Python).

Qué hace
--------
Lee dos enteros de la línea de comandos, llama de forma asíncrona a
``/add_two_ints`` y escribe el resultado.

Conceptos de ROS 2 que demuestra
--------------------------------
- Cliente de servicio, ``wait_for_service``, ``call_async`` y
  ``spin_until_future_complete``.
- Validación de argumentos de usuario con ``remove_ros_args``.

Cómo compilarlo y ejecutarlo
----------------------------
    ros2 run m1_5_ej1_add_two_ints_py add_two_ints_server       # terminal 1
    ros2 run m1_5_ej1_add_two_ints_py add_two_ints_client 3 4   # terminal 2

Documentación oficial
---------------------
https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Py-Service-And-Client.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import sys

from example_interfaces.srv import AddTwoInts
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.utilities import remove_ros_args


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: add_two_ints_client <a> <b>."""
    # --- Argumentos -------------------------------------------------------
    user_args = remove_ros_args(args if args is not None else sys.argv)
    if len(user_args) != 3:
        print('Uso: ros2 run m1_5_ej1_add_two_ints_py add_two_ints_client <a> <b>')
        return
    try:
        a, b = int(user_args[1]), int(user_args[2])
    except ValueError:
        print('Los dos argumentos deben ser números enteros')
        return

    try:
        with rclpy.init(args=args):
            # Para un cliente de "usar y tirar" no hace falta una clase:
            # basta con crear un nodo genérico.
            node = Node('add_two_ints_client')
            try:
                client = node.create_client(AddTwoInts, '/add_two_ints')
                if not client.wait_for_service(timeout_sec=5.0):
                    node.get_logger().error('El servicio /add_two_ints no está disponible')
                    return
                request = AddTwoInts.Request()
                request.a, request.b = a, b
                # Llamada asíncrona + spin hasta que llega la respuesta.
                future = client.call_async(request)
                rclpy.spin_until_future_complete(node, future, timeout_sec=5.0)
                response = future.result()
                if response is None:
                    node.get_logger().error('No llegó respuesta en 5 s')
                    return
                node.get_logger().info(f'Resultado: {a} + {b} = {response.sum}')
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
