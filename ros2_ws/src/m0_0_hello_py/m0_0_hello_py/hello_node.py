"""
Nodo mínimo de comprobación del entorno (módulo 0, versión Python).

Qué hace
--------
Crea un nodo llamado ``hello_node`` que, una vez por segundo, escribe en el log
un saludo con un contador. No publica ni se suscribe a nada: su único objetivo es
comprobar que el entorno (ROS 2 Rolling + colcon + VS Code) compila, se ejecuta y
se puede depurar con puntos de ruptura.

Conceptos de ROS 2 que demuestra
--------------------------------
- Ciclo de vida de un programa rclpy: ``rclpy.init`` -> crear nodo -> ``rclpy.spin``
  -> ``destroy_node`` -> apagado del contexto.
- Clase que hereda de ``rclpy.node.Node``.
- Timers (``create_timer``) y callbacks.
- Logging con ``get_logger()``.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    rosdep install --from-paths src --ignore-src -r -y
    colcon build --symlink-install --packages-select m0_0_hello_py
    source install/setup.bash
    ros2 run m0_0_hello_py hello_node

Documentación oficial
---------------------
- Crear un paquete: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Creating-Your-First-ROS2-Package.html
- Depurar con VS Code: https://docs.ros.org/en/rolling/Developer-Tools/Debugging/ROS-2-IDEs.html
- API de rclpy: https://docs.ros.org/en/rolling/p/rclpy/
"""  # noqa: E501  (las URLs largas no se pueden partir)

# --- Importaciones -----------------------------------------------------------
# rclpy es la biblioteca cliente de ROS 2 para Python. Todo programa rclpy la
# necesita para inicializar el middleware y crear nodos.
import rclpy
# ExternalShutdownException se lanza cuando "alguien de fuera" apaga el contexto
# (por ejemplo, ros2 launch al cerrar el sistema). La capturamos para salir limpio.
from rclpy.executors import ExternalShutdownException
# Node es la clase base de todos los nodos. Heredar de ella nos da timers,
# publicadores, parámetros, logger, etc.
from rclpy.node import Node


class HelloNode(Node):
    """Nodo que saluda periódicamente para verificar el entorno."""

    def __init__(self) -> None:
        # --- Constructor de la clase base -------------------------------------
        # El nombre que pasamos aquí ('hello_node') es el nombre del nodo en el
        # grafo de ROS: es el que verás con `ros2 node list`. Debe ser igual en
        # la versión C++ para poder comparar ambas.
        # ERROR TÍPICO: olvidar llamar a super().__init__(...). Sin esa llamada
        # el nodo no existe en el grafo y cualquier create_* falla.
        super().__init__('hello_node')

        # --- Estado interno ---------------------------------------------------
        # Un simple contador. Es útil para practicar la depuración: pon un punto
        # de ruptura en el callback y observa cómo cambia su valor.
        self.count_: int = 0

        # --- Timer --------------------------------------------------------------
        # create_timer(periodo_en_segundos, callback) programa una llamada
        # periódica. El callback NO se ejecuta en un hilo aparte: lo ejecuta el
        # executor cuando hacemos rclpy.spin(). Por eso, si nadie llama a spin,
        # el timer nunca dispara.
        # Guardamos la referencia en self.timer_ para que el timer viva tanto
        # como el nodo (y para poder cancelarlo si hiciera falta).
        self.timer_ = self.create_timer(1.0, self.timer_callback)

        self.get_logger().info('hello_node arrancado: saludaré una vez por segundo.')

    def timer_callback(self) -> None:
        """Se ejecuta cada vez que vence el timer (1 Hz)."""
        self.count_ += 1
        # get_logger().info() escribe en la terminal y en /rosout, de modo que
        # el mensaje también se ve en rqt_console. Es preferible a print().
        # ERROR TÍPICO: usar print(). La salida de print() puede quedar en el
        # buffer y no verse a tiempo, y no llega a /rosout.
        self.get_logger().info(f'¡Hola, ROS 2 Rolling! Saludo número {self.count_}')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada declarado en setup.py (console_scripts)."""
    # --- Inicialización y bucle principal ------------------------------------
    # `with rclpy.init(...)` inicializa el contexto de ROS 2 (lee los argumentos
    # de línea de comandos como --ros-args, arranca el middleware) y garantiza
    # que al salir del bloque se llama a rclpy.shutdown(), incluso si hay una
    # excepción. Es el patrón que usan los ejemplos oficiales de Rolling.
    try:
        with rclpy.init(args=args):
            node = HelloNode()
            try:
                # rclpy.spin() bloquea y procesa callbacks (timers, mensajes,
                # servicios...) hasta que se pulsa Ctrl+C o se apaga el contexto.
                rclpy.spin(node)
            finally:
                # destroy_node() libera explícitamente los recursos del nodo
                # (timers, publicadores...) antes de apagar el contexto. Hacerlo
                # en un finally asegura que se ejecuta también tras Ctrl+C.
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        # Ctrl+C no es un error: salimos sin mostrar una traza.
        pass


# Permite también ejecutar el archivo directamente con `python3 hello_node.py`
# (útil para depurar con F5 en VS Code).
if __name__ == '__main__':
    main()
