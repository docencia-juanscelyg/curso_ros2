"""
Servidor del servicio /add_two_ints (solución del ejercicio 1 del módulo 1.5, Python).

Qué hace
--------
Ofrece ``/add_two_ints`` (``example_interfaces/srv/AddTwoInts``): recibe dos
enteros ``a`` y ``b`` y responde con ``sum = a + b``.

Conceptos de ROS 2 que demuestra
--------------------------------
- Servidor de servicio con una interfaz estándar (``example_interfaces``).
- Callback de servicio (petición -> respuesta).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m1_5_ej1_add_two_ints_py
    source install/setup.bash
    ros2 run m1_5_ej1_add_two_ints_py add_two_ints_server

Documentación oficial
---------------------
https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Py-Service-And-Client.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

# example_interfaces contiene interfaces de ejemplo pensadas para tutoriales.
# En un proyecto real conviene definir las tuyas (módulo 1.4).
from example_interfaces.srv import AddTwoInts
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


class AddTwoIntsServer(Node):
    """Nodo que suma dos enteros bajo petición."""

    def __init__(self) -> None:
        super().__init__('add_two_ints_server')
        # Servicio con nombre absoluto: no le afecta el namespace del nodo.
        self.srv_ = self.create_service(AddTwoInts, '/add_two_ints', self.add_callback)
        self.get_logger().info('Servicio /add_two_ints listo.')

    def add_callback(
        self, request: AddTwoInts.Request, response: AddTwoInts.Response
    ) -> AddTwoInts.Response:
        """Calcula la suma y la devuelve en la respuesta."""
        # Los campos son int64: Python no desborda, pero el mensaje sí tiene
        # límite (±9.2e18). rclpy lanza una excepción si se supera.
        response.sum = request.a + request.b
        self.get_logger().info(f'{request.a} + {request.b} = {response.sum}')
        return response


def main(args: list[str] | None = None) -> None:
    """Punto de entrada."""
    try:
        with rclpy.init(args=args):
            node = AddTwoIntsServer()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
