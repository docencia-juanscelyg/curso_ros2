"""
Sensor de distancia simulado que publica en un topic (módulo 1.3, Python).

Qué hace
--------
Publica un mensaje ``sensor_msgs/msg/Range`` en el topic ``/range`` cinco veces
por segundo. La distancia simula un objeto que se acerca y se aleja siguiendo una
sinusoide entre 0.2 m y 2.0 m (periodo de 10 s).

Conceptos de ROS 2 que demuestra
--------------------------------
- Publicador (``create_publisher``) con un tipo de mensaje estándar.
- Profundidad de la cola (QoS básico: ``10``).
- Rellenar la cabecera (``header.stamp`` y ``header.frame_id``).
- Timer como fuente de publicaciones periódicas.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m1_3_topics_py
    source install/setup.bash
    ros2 run m1_3_topics_py range_sensor

Documentación oficial
---------------------
- Topics: https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html
- Publicador y suscriptor en Python:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html
"""  # noqa: E501

import math

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
# Range es un mensaje estándar: usarlo (en vez de inventar uno) hace que RViz,
# rqt_plot y cualquier otro paquete de ROS sepan interpretar nuestros datos.
from sensor_msgs.msg import Range

# --- Constantes de la simulación ---------------------------------------------
PUBLISH_RATE_HZ = 5.0        # frecuencia de publicación
MIN_DISTANCE = 0.2           # distancia mínima simulada [m]
MAX_DISTANCE = 2.0           # distancia máxima simulada [m]
OSCILLATION_PERIOD = 10.0    # segundos que tarda el objeto en ir y volver


class RangeSensor(Node):
    """Nodo que simula un sensor de distancia y publica sus lecturas."""

    def __init__(self) -> None:
        super().__init__('range_sensor')

        # --- Publicador ----------------------------------------------------
        # create_publisher(tipo, topic, qos). El último argumento es la
        # profundidad de la cola (history depth): si el middleware no puede
        # enviar a tiempo, guarda hasta 10 mensajes y descarta los más viejos.
        # 10 es el valor habitual para sensores; en el módulo 2.4 verás el QoS
        # completo (fiabilidad, durabilidad...).
        # Usamos un topic absoluto ('/range') para que coincida con el de los
        # suscriptores aunque el nodo se lance dentro de un namespace.
        # ERROR TÍPICO: escribir el nombre del topic distinto en publicador y
        # suscriptor ('/range' frente a '/ranges'): no hay error, simplemente
        # no llega ningún mensaje.
        self.publisher_ = self.create_publisher(Range, '/range', 10)

        # Instante de arranque: la distancia simulada depende del tiempo
        # transcurrido desde aquí.
        self.start_time_ = self.get_clock().now()

        # --- Timer ---------------------------------------------------------
        # El timer marca el ritmo de publicación. Publicar desde un timer (y
        # no desde un bucle while con sleep) deja al executor libre para
        # atender otros callbacks entre publicación y publicación.
        self.timer_ = self.create_timer(1.0 / PUBLISH_RATE_HZ, self.timer_callback)

        self.get_logger().info(f'Publicando sensor_msgs/Range en /range a {PUBLISH_RATE_HZ} Hz')

    def timer_callback(self) -> None:
        """Construye y publica una lectura simulada."""
        now = self.get_clock().now()
        elapsed = (now - self.start_time_).nanoseconds * 1e-9

        # Sinusoide entre MIN y MAX: centro + amplitud * sin(2*pi*t/T).
        center = (MAX_DISTANCE + MIN_DISTANCE) / 2.0
        amplitude = (MAX_DISTANCE - MIN_DISTANCE) / 2.0
        distance = center + amplitude * math.sin(2.0 * math.pi * elapsed / OSCILLATION_PERIOD)

        # --- Construcción del mensaje --------------------------------------
        msg = Range()
        # La cabecera dice CUÁNDO se midió y EN QUÉ sistema de referencia
        # (frame). Sin stamp, otros nodos no pueden sincronizar datos; sin
        # frame_id, RViz no sabe dónde dibujarlo (lo verás en el módulo 2.1).
        msg.header.stamp = now.to_msg()
        msg.header.frame_id = 'range_link'
        msg.radiation_type = Range.ULTRASOUND
        msg.field_of_view = 0.5          # apertura del cono [rad]
        msg.min_range = MIN_DISTANCE
        msg.max_range = MAX_DISTANCE
        msg.range = distance

        # publish() no bloquea: entrega el mensaje al middleware y vuelve.
        # El publicador no sabe (ni le importa) cuántos suscriptores hay.
        self.publisher_.publish(msg)
        self.get_logger().debug(f'range = {distance:.2f} m')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = RangeSensor()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
