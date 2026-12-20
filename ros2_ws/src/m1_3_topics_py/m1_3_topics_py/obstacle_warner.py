"""
Suscriptor que avisa cuando hay un obstáculo cerca (módulo 1.3, Python).

Qué hace
--------
Se suscribe al topic ``/range`` (``sensor_msgs/msg/Range``) y escribe un aviso
(nivel WARN) cada vez que la distancia medida es menor que 0.5 m.

Conceptos de ROS 2 que demuestra
--------------------------------
- Suscriptor (``create_subscription``) y su callback.
- Varios suscriptores independientes del mismo topic (junto con ``range_stats``).
- Niveles de log (``info`` frente a ``warn``).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m1_3_topics_py
    source install/setup.bash
    ros2 run m1_3_topics_py range_sensor        # en otra terminal
    ros2 run m1_3_topics_py obstacle_warner

Documentación oficial
---------------------
- Publicador y suscriptor en Python:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html
"""  # noqa: E501

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Range

# Distancia por debajo de la cual avisamos [m].
WARNING_DISTANCE = 0.5


class ObstacleWarner(Node):
    """Nodo que vigila /range y avisa de obstáculos cercanos."""

    def __init__(self) -> None:
        super().__init__('obstacle_warner')

        # --- Suscripción ---------------------------------------------------
        # create_subscription(tipo, topic, callback, qos). El tipo y el topic
        # deben coincidir con los del publicador; la profundidad (10) debe ser
        # compatible (con los valores por defecto siempre lo es).
        # Guardamos la suscripción en un atributo: si se destruyera el objeto,
        # dejaríamos de recibir mensajes.
        # ERROR TÍPICO: no guardar la referencia (llamar a create_subscription
        # sin asignar el resultado). En Python el nodo mantiene una referencia
        # interna, pero en C++ la suscripción se destruiría al momento.
        self.subscription_ = self.create_subscription(
            Range, '/range', self.range_callback, 10)
        self.get_logger().info(f'Vigilando /range: avisaré por debajo de {WARNING_DISTANCE} m')

    def range_callback(self, msg: Range) -> None:
        """Se ejecuta (dentro de spin) cada vez que llega un mensaje."""
        # El callback debe ser rápido: mientras se ejecuta, este nodo no
        # procesa otros mensajes (executor de un solo hilo, módulo 2.5).
        if msg.range < WARNING_DISTANCE:
            # warning() aparece en amarillo en la terminal y se puede filtrar
            # por nivel en rqt_console.
            # ERROR TÍPICO: copiar get_logger().warn(...) de tutoriales
            # antiguos. En el rclpy de Rolling el método se llama warning();
            # warn() ya no existe y lanza AttributeError al ejecutarse.
            self.get_logger().warning(f'¡Obstáculo cerca! {msg.range:.2f} m')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = ObstacleWarner()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
