"""
Explorador del grafo de ROS 2 (módulo 1.2, versión Python).

Qué hace
--------
El nodo ``graph_explorer`` consulta cada 2 segundos la lista de nodos que ha
descubierto en el grafo (con su nombre completo ``/namespace/nombre``) y escribe en
el log qué nodos han **aparecido** y cuáles han **desaparecido** desde la consulta
anterior. Lanza y cierra otros nodos mientras se ejecuta y verás cómo los detecta.

Conceptos de ROS 2 que demuestra
--------------------------------
- Nodo: nombre, namespace y nombre completo (*fully qualified name*).
- Descubrimiento: los nodos se encuentran solos a través del middleware (RMW/DDS),
  sin un servidor central.
- API del grafo: ``get_node_names_and_namespaces()``.
- Logger del nodo y timers.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m1_2_nodes_py
    source install/setup.bash
    ros2 run m1_2_nodes_py graph_explorer
    # En otra terminal: ros2 run turtlesim turtlesim_node

Documentación oficial
---------------------
- Nodos: https://docs.ros.org/en/rolling/ROS-Framework/About-Nodes.html
- Entender los nodos: https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Understanding-ROS2-Nodes/Understanding-ROS2-Nodes.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


def full_name(namespace: str, name: str) -> str:
    """Une namespace y nombre en un nombre completo: ('/', 'a') -> '/a'."""
    # El namespace raíz es '/'; los demás no terminan en '/'. Así evitamos '//a'.
    return f'{namespace.rstrip("/")}/{name}'


class GraphExplorer(Node):
    """Nodo que detecta qué nodos aparecen y desaparecen del grafo."""

    def __init__(self) -> None:
        # --- Nombre del nodo ---------------------------------------------------
        # 'graph_explorer' es el nombre por defecto. Se puede cambiar al lanzar
        # el nodo, sin tocar el código: --ros-args -r __node:=otro_nombre
        super().__init__('graph_explorer')

        # Nombres vistos en la consulta anterior. Empezamos con un conjunto vacío
        # para que la primera consulta muestre todos los nodos como "nuevos".
        self.known_nodes_: set[str] = set()

        # get_name() y get_namespace() devuelven el nombre y el namespace REALES
        # (después de aplicar remapeos). get_fully_qualified_name() los une.
        self.get_logger().info(
            f'Soy {self.get_fully_qualified_name()} '
            f'(nombre: {self.get_name()}, namespace: {self.get_namespace()})')

        # --- Timer de exploración ---------------------------------------------
        # 2 s es suficiente: el descubrimiento tarda del orden de cientos de ms
        # y no tiene sentido saturar el log.
        self.timer_ = self.create_timer(2.0, self.explore)

    def explore(self) -> None:
        """Compara los nodos actuales del grafo con los de la consulta anterior."""
        # get_node_names_and_namespaces() devuelve [(nombre, namespace), ...] con
        # todos los nodos que ESTE nodo ha descubierto, incluido él mismo.
        # ERROR TÍPICO: esperar ver un nodo justo después de arrancarlo. El
        # descubrimiento es asíncrono y tarda un poco; por eso consultamos
        # periódicamente en lugar de una sola vez.
        current = {full_name(ns, name) for name, ns in self.get_node_names_and_namespaces()}

        # Diferencias de conjuntos: lo que hay ahora y no antes, y al revés.
        appeared = sorted(current - self.known_nodes_)
        disappeared = sorted(self.known_nodes_ - current)

        for node_name in appeared:
            self.get_logger().info(f'+ aparece    {node_name}')
        for node_name in disappeared:
            self.get_logger().info(f'- desaparece {node_name}')
        if appeared or disappeared:
            self.get_logger().info(f'Nodos en el grafo ({len(current)}): {sorted(current)}')

        self.known_nodes_ = current


def main(args: list[str] | None = None) -> None:
    """Punto de entrada declarado en setup.py."""
    try:
        with rclpy.init(args=args):
            node = GraphExplorer()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
