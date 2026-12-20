"""
Servidor del servicio /get_waypoint (módulo 1.5, versión Python).

Qué hace
--------
Ofrece el servicio ``/get_waypoint`` (tipo ``curso_interfaces/srv/GetWaypoint``).
Cuando otro nodo le pregunta por un punto de interés con nombre ("kitchen",
"door", "charger"), responde con su posición en el mapa. Si el nombre no existe,
responde ``found = false`` y un mensaje explicativo.

Conceptos de ROS 2 que demuestra
--------------------------------
- Servidor de servicio: ``create_service(tipo, nombre, callback)``.
- Callback de servicio: recibe la petición, rellena la respuesta y la devuelve.
- Uso de una interfaz propia (.srv) definida en ``curso_interfaces``.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-up-to m1_5_services_py
    source install/setup.bash
    ros2 run m1_5_services_py waypoint_server
    # En otra terminal:
    ros2 service call /get_waypoint curso_interfaces/srv/GetWaypoint "{name: kitchen}"

Documentación oficial
---------------------
- Servicios (conceptos): https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Services.html
- Tutorial: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Py-Service-And-Client.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

# --- Importaciones -----------------------------------------------------------
# GetWaypoint es la clase generada por rosidl a partir de srv/GetWaypoint.srv.
# Contiene dos clases anidadas: GetWaypoint.Request y GetWaypoint.Response.
from curso_interfaces.srv import GetWaypoint
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

# --- Datos del "mapa" ----------------------------------------------------------
# Un diccionario fijo nombre -> (x, y) en metros. En un robot real vendría de
# un archivo o de una base de datos; aquí lo simplificamos para centrarnos en
# el servicio.
WAYPOINTS: dict[str, tuple[float, float]] = {
    'kitchen': (2.0, 1.5),
    'door': (5.0, 0.0),
    'charger': (0.0, 0.0),
}


class WaypointServer(Node):
    """Nodo que responde a peticiones de posición de puntos con nombre."""

    def __init__(self) -> None:
        super().__init__('waypoint_server')

        # --- Servidor de servicio ---------------------------------------------
        # create_service(tipo, nombre, callback):
        #  - el nombre '/get_waypoint' empieza por '/', así que es absoluto:
        #    no le afecta el namespace del nodo (lo verás en el módulo 1.7);
        #  - el callback se ejecuta UNA vez por cada petición que llega.
        # Guardamos la referencia en self.srv_: si el objeto se destruyera, el
        # servicio desaparecería del grafo.
        self.srv_ = self.create_service(GetWaypoint, '/get_waypoint', self.handle_request)
        names = ', '.join(sorted(WAYPOINTS))
        self.get_logger().info(f'Servicio /get_waypoint listo. Puntos conocidos: {names}')

    def handle_request(
        self, request: GetWaypoint.Request, response: GetWaypoint.Response
    ) -> GetWaypoint.Response:
        """Rellena la respuesta a partir del nombre pedido."""
        # rclpy nos pasa una respuesta ya creada (con valores por defecto):
        # solo hay que rellenarla y devolverla.
        # ERROR TÍPICO: olvidar el "return response". El cliente recibe
        # entonces una respuesta vacía y no entiende por qué.
        name = request.name.strip().lower()
        if name in WAYPOINTS:
            x, y = WAYPOINTS[name]
            response.found = True
            response.position.x = x
            response.position.y = y
            response.message = f'{name} está en ({x:.2f}, {y:.2f})'
        else:
            response.found = False
            response.message = f'punto desconocido: "{request.name}"'
        self.get_logger().info(f'Petición "{request.name}" -> {response.message}')
        # ERROR TÍPICO: hacer aquí un trabajo largo (segundos). Mientras el
        # callback no termina, el nodo no atiende nada más. Para tareas largas
        # se usan acciones (módulo 1.6).
        return response


def main(args: list[str] | None = None) -> None:
    """Punto de entrada (console_scripts de setup.py)."""
    try:
        with rclpy.init(args=args):
            node = WaypointServer()
            try:
                # spin() atiende las peticiones a medida que llegan.
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
