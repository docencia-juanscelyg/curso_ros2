"""
Sensor de distancia simulado y configurable con parámetros (módulo 1.7, Python).

Qué hace
--------
Simula un sensor de ultrasonidos que ve un objeto acercarse y alejarse. Publica
``sensor_msgs/msg/Range`` en el topic relativo ``range`` (``/robot1/range`` si
el nodo se lanza en el namespace ``robot1``). Todo su comportamiento se
configura con parámetros, que se pueden cambiar en caliente con ``ros2 param set``.

Parámetros
----------
- ``rate_hz`` (double, 5.0): frecuencia de publicación. Rango 0-50 Hz; el valor 0
  se rechaza en el callback de validación.
- ``frame_id`` (string, ``range_link``): frame del sensor. SOLO LECTURA: se fija al
  arrancar (YAML, launch o línea de comandos) y no se puede cambiar después.
- ``min_distance`` / ``max_distance`` (double, 0.2 / 2.0 m): extremos del movimiento
  simulado del objeto. Debe cumplirse ``min_distance < max_distance``.
- ``noise_stddev`` (double, 0.01 m): desviación típica del ruido gaussiano.

Conceptos de ROS 2 que demuestra
--------------------------------
- Declarar parámetros con descriptores (descripción, rangos, solo lectura).
- Validar cambios con ``add_on_set_parameters_callback`` (sin efectos secundarios).
- Aplicar cambios con ``add_post_set_parameters_callback`` (recrear el timer).
- Nombres relativos de topics, para que namespaces y remapeos funcionen.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m1_7_params_launch_py
    source install/setup.bash
    ros2 run m1_7_params_launch_py range_sensor
    ros2 run m1_7_params_launch_py range_sensor --ros-args -p rate_hz:=2.0
    ros2 launch m1_7_params_launch_py sensors.launch.py

Documentación oficial
---------------------
- Parámetros: https://docs.ros.org/en/rolling/ROS-Framework/About-Parameters.html
- Callbacks de parámetros: https://docs.ros.org/en/rolling/ROS-Framework/parameters/Working-with-parameters.html
- Parámetros en una clase: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Using-Parameters-In-A-Class-Python.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import math
import random

from rcl_interfaces.msg import FloatingPointRange
from rcl_interfaces.msg import ParameterDescriptor
from rcl_interfaces.msg import SetParametersResult
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.parameter import Parameter
from sensor_msgs.msg import Range

# Límites físicos del sensor simulado (como un HC-SR04). No son parámetros porque
# dependen del hardware, no de la configuración.
SENSOR_MIN_RANGE = 0.02   # [m]
SENSOR_MAX_RANGE = 4.0    # [m]
# Periodo del movimiento simulado del objeto (se acerca y se aleja).
OBJECT_PERIOD_S = 10.0


class RangeSensor(Node):
    """Nodo que publica distancias simuladas, configurable con parámetros."""

    def __init__(self) -> None:
        super().__init__('range_sensor')

        # --- Declaración de parámetros -------------------------------------
        # En ROS 2 un nodo SOLO acepta los parámetros que declara. Declarar da
        # un valor por defecto, un tipo y (opcionalmente) un descriptor con
        # documentación y restricciones que muestra `ros2 param describe`.
        # ERROR TÍPICO: llamar a get_parameter('rate_hz') sin haberlo
        # declarado: lanza ParameterNotDeclaredException.
        self.declare_parameter(
            'rate_hz', 5.0,
            ParameterDescriptor(
                description='Frecuencia de publicación [Hz]',
                # El rango lo comprueba ROS 2 antes de llamar a nuestros
                # callbacks: un valor fuera de [0, 50] se rechaza solo.
                floating_point_range=[FloatingPointRange(
                    from_value=0.0, to_value=50.0, step=0.0)]))
        self.declare_parameter(
            'frame_id', 'range_link',
            ParameterDescriptor(
                description='Frame del sensor (solo lectura)',
                # read_only: solo se puede fijar al arrancar el nodo.
                read_only=True))
        self.declare_parameter(
            'min_distance', 0.2,
            ParameterDescriptor(description='Distancia mínima del objeto simulado [m]'))
        self.declare_parameter(
            'max_distance', 2.0,
            ParameterDescriptor(description='Distancia máxima del objeto simulado [m]'))
        self.declare_parameter(
            'noise_stddev', 0.01,
            ParameterDescriptor(
                description='Desviación típica del ruido [m]',
                floating_point_range=[FloatingPointRange(
                    from_value=0.0, to_value=0.5, step=0.0)]))

        # --- Lectura inicial ------------------------------------------------
        # Copiamos los valores a atributos para no consultar el servidor de
        # parámetros en cada mensaje. Los mantendrá al día el callback
        # post-set cuando alguien los cambie.
        self.rate_hz_: float = self.get_parameter('rate_hz').value
        self.frame_id_: str = self.get_parameter('frame_id').value
        self.min_distance_: float = self.get_parameter('min_distance').value
        self.max_distance_: float = self.get_parameter('max_distance').value
        self.noise_stddev_: float = self.get_parameter('noise_stddev').value

        # --- Callbacks de parámetros -----------------------------------------
        # 1) on_set: VALIDA. Recibe los cambios propuestos y decide si se
        #    aceptan. No debe modificar el estado del nodo: si hay varios
        #    callbacks encadenados, otro podría rechazar el cambio después.
        # 2) post_set: APLICA. Solo se llama si el cambio se aceptó.
        # En rclpy el nodo guarda los callbacks (no devuelven nada que haya que
        # conservar). En C++, en cambio, hay que guardar el "handle" devuelto.
        self.add_on_set_parameters_callback(self.validate_parameters)
        self.add_post_set_parameters_callback(self.apply_parameters)

        # --- Publicador ---------------------------------------------------------
        # 'range' es un nombre RELATIVO (sin '/' inicial): ROS le antepone el
        # namespace del nodo. Así el mismo código sirve para robot1, robot2...
        # ERROR TÍPICO: escribir '/range' (absoluto). Entonces el namespace
        # no tiene efecto y dos robots publicarían en el mismo topic.
        # Profundidad 10 con el QoS por defecto (fiable): suficiente aquí; los
        # perfiles de QoS se estudian en el módulo 2.4.
        self.publisher_ = self.create_publisher(Range, 'range', 10)

        self.start_time_ = self.get_clock().now()
        self.timer_ = self.create_timer(1.0 / self.rate_hz_, self.publish_range)

        self.get_logger().info(
            f'range_sensor publicando en {self.publisher_.topic_name} a '
            f'{self.rate_hz_:.1f} Hz (frame {self.frame_id_})')

    def validate_parameters(self, params: list[Parameter]) -> SetParametersResult:
        """Valida los cambios propuestos (callback on_set, sin efectos secundarios)."""
        # Valores candidatos: los actuales, sobrescritos por los propuestos.
        new_min = self.min_distance_
        new_max = self.max_distance_
        for param in params:
            if param.name == 'rate_hz' and param.value <= 0.0:
                return SetParametersResult(
                    successful=False, reason='rate_hz debe ser mayor que 0')
            if param.name == 'min_distance':
                new_min = param.value
            if param.name == 'max_distance':
                new_max = param.value
        if new_min >= new_max:
            return SetParametersResult(
                successful=False, reason='min_distance debe ser menor que max_distance')
        return SetParametersResult(successful=True)

    def apply_parameters(self, params: list[Parameter]) -> None:
        """Aplica los cambios ya aceptados (callback post_set)."""
        for param in params:
            if param.name == 'rate_hz':
                old = self.rate_hz_
                self.rate_hz_ = param.value
                # Para cambiar el periodo hay que sustituir el timer:
                # destruimos el antiguo y creamos uno nuevo.
                self.destroy_timer(self.timer_)
                self.timer_ = self.create_timer(1.0 / self.rate_hz_, self.publish_range)
                self.get_logger().info(
                    f'rate_hz cambiado: {old:.1f} -> {self.rate_hz_:.1f} Hz')
            elif param.name == 'min_distance':
                self.min_distance_ = param.value
            elif param.name == 'max_distance':
                self.max_distance_ = param.value
            elif param.name == 'noise_stddev':
                self.noise_stddev_ = param.value
            if param.name != 'rate_hz':
                self.get_logger().info(f'{param.name} cambiado a {param.value}')

    def publish_range(self) -> None:
        """Calcula la distancia simulada y la publica."""
        now = self.get_clock().now()
        t = (now - self.start_time_).nanoseconds * 1e-9
        # Objeto que oscila suavemente entre min_distance y max_distance.
        mid = 0.5 * (self.min_distance_ + self.max_distance_)
        amp = 0.5 * (self.max_distance_ - self.min_distance_)
        distance = mid + amp * math.sin(2.0 * math.pi * t / OBJECT_PERIOD_S)
        distance += random.gauss(0.0, self.noise_stddev_)

        msg = Range()
        msg.header.stamp = now.to_msg()
        msg.header.frame_id = self.frame_id_
        msg.radiation_type = Range.ULTRASOUND
        msg.field_of_view = 0.26   # ~15 grados [rad]
        msg.min_range = SENSOR_MIN_RANGE
        msg.max_range = SENSOR_MAX_RANGE
        # Recortamos al rango físico: un sensor real nunca da valores fuera.
        msg.range = float(min(max(distance, SENSOR_MIN_RANGE), SENSOR_MAX_RANGE))
        self.publisher_.publish(msg)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada del ejecutable range_sensor."""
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
