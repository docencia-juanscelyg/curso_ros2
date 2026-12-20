"""
Primer nodo de un paquete Python creado con ``ros2 pkg create`` (solución 1.1, ejercicio 2).

Qué hace
--------
El nodo ``my_first_node`` saluda una vez y termina. Es el contenido mínimo de un
paquete ``ament_python`` que se puede compilar con colcon y ejecutar con ``ros2 run``.

Conceptos de ROS 2 que demuestra
--------------------------------
- Paquete ``ament_python`` generado con ``ros2 pkg create --build-type ament_python --node-name``.
- ``entry_points`` de ``setup.py``.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m1_1_ej2_my_first_py
    source install/setup.bash
    ros2 run m1_1_ej2_my_first_py my_first_node

Documentación oficial
---------------------
- Crear un paquete: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Creating-Your-First-ROS2-Package.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


def main(args: list[str] | None = None) -> None:
    """Crea un nodo, saluda y termina."""
    try:
        with rclpy.init(args=args):
            # Para un nodo tan simple no hace falta una clase: basta con crear
            # una instancia de Node. En cuanto haya timers o suscripciones,
            # conviene una clase propia (ver módulo 1.2).
            node = Node('my_first_node')
            try:
                node.get_logger().info('¡Hola desde mi primer paquete Python!')
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
