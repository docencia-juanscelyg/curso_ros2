"""
Cliente del controller_manager: lista los controladores y activa o desactiva uno (módulo 3.6, Python).

Qué hace
--------
Habla con el controller_manager de ros2_control a través de sus servicios:

- ``/controller_manager/list_controllers`` (``controller_manager_msgs/srv/ListControllers``)
- ``/controller_manager/switch_controller`` (``controller_manager_msgs/srv/SwitchController``)

Según el parámetro ``command``:

- ``list``: muestra cada controlador con su estado y su tipo.
- ``activate``: activa el controlador del parámetro ``controller`` y lista.
- ``deactivate``: lo desactiva y lista.

Después termina. Es lo mismo que ``ros2 control list_controllers`` y
``ros2 control switch_controllers``, pero desde tu propio código.

El hardware (plugin de pluginlib) solo puede escribirse en C++; este cliente
es la parte de ros2_control que sí se programa igual en Python.

Conceptos de ROS 2 que demuestra
--------------------------------
- ros2_control visto «desde fuera»: los controladores son plugins con ciclo de
  vida (unconfigured, inactive, active) que se gestionan por servicios.
- Clientes de servicio asíncronos y ``rclpy.spin_until_future_complete``.
- Un nodo que hace un trabajo y termina (no se queda en ``spin``).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_6_ros2_control_py
    source install/setup.bash
    ros2 launch m3_6_ros2_control_cpp diffbot_sim.launch.py      # en otra terminal
    ros2 run m3_6_ros2_control_py controller_client
    ros2 run m3_6_ros2_control_py controller_client --ros-args -p command:=deactivate

Documentación oficial
---------------------
- controller_manager:
  https://control.ros.org/rolling/doc/ros2_control/controller_manager/doc/userdoc.html
- Servicios en Python:
  https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Py-Service-And-Client.html
"""  # noqa: E501

import sys

from builtin_interfaces.msg import Duration
from controller_manager_msgs.srv import ListControllers, SwitchController
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


class ControllerClient(Node):
    """Lista, activa o desactiva controladores de ros2_control."""

    def __init__(self) -> None:
        super().__init__('controller_client')
        # Qué hacer, sobre qué controlador y con qué controller_manager. El
        # nombre del controller_manager es un parámetro porque, con varios
        # robots, cada uno tiene el suyo (/robot1/controller_manager...).
        self.command_: str = self.declare_parameter('command', 'list').value
        self.controller_: str = self.declare_parameter(
            'controller', 'diff_drive_controller').value
        self.manager_: str = self.declare_parameter(
            'controller_manager', '/controller_manager').value

        self.list_client_ = self.create_client(
            ListControllers, f'{self.manager_}/list_controllers')
        self.switch_client_ = self.create_client(
            SwitchController, f'{self.manager_}/switch_controller')

    def run(self) -> bool:
        """Ejecuta la orden. Devuelve True si todo fue bien."""
        if self.command_ not in ('list', 'activate', 'deactivate'):
            self.get_logger().error(
                f"command debe ser list, activate o deactivate (recibido: '{self.command_}')")
            return False
        if self.command_ != 'list' and not self.switch_controller():
            return False
        return self.list_controllers()

    # ------------------------------------------------------------------------
    def switch_controller(self) -> bool:
        """Activa o desactiva self.controller_ con SwitchController."""
        if not self.switch_client_.wait_for_service(timeout_sec=5.0):
            self.get_logger().error(f'No responde {self.manager_}/switch_controller')
            return False
        request = SwitchController.Request()
        if self.command_ == 'activate':
            request.activate_controllers = [self.controller_]
        else:
            request.deactivate_controllers = [self.controller_]
        # STRICT: si algo no se puede hacer (controlador inexistente, interfaces
        # ocupadas por otro), no se hace NADA y se devuelve ok = False.
        # BEST_EFFORT haría lo que pudiera en silencio.
        request.strictness = SwitchController.Request.STRICT
        request.timeout = Duration(sec=2)

        verb = 'Activando' if self.command_ == 'activate' else 'Desactivando'
        self.get_logger().info(f'{verb} {self.controller_}...')
        future = self.switch_client_.call_async(request)
        # spin_until_future_complete atiende los callbacks del nodo hasta que
        # llega la respuesta.
        # ERROR TÍPICO: usar el cliente síncrono call() dentro de un callback
        # (módulo 1.5): con el executor de un hilo se bloquea para siempre.
        rclpy.spin_until_future_complete(self, future, timeout_sec=5.0)
        response = future.result()
        if response is None:
            self.get_logger().error('Sin respuesta de switch_controller')
            return False
        if not response.ok:
            self.get_logger().error(f'El cambio falló: {response.message}')
            return False
        self.get_logger().info('Hecho')
        return True

    def list_controllers(self) -> bool:
        """Muestra los controladores con su estado y su tipo."""
        if not self.list_client_.wait_for_service(timeout_sec=5.0):
            self.get_logger().error(f'No responde {self.manager_}/list_controllers')
            return False
        future = self.list_client_.call_async(ListControllers.Request())
        rclpy.spin_until_future_complete(self, future, timeout_sec=5.0)
        response = future.result()
        if response is None:
            self.get_logger().error('Sin respuesta de list_controllers')
            return False
        self.get_logger().info(f'Controladores en {self.manager_}:')
        for c in response.controller:
            # Columnas alineadas, como en `ros2 control list_controllers`.
            self.get_logger().info(f'  {c.name:<24} {c.state:<9} {c.type}')
        return True


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, ejecuta la orden y limpia al salir."""
    ok = False
    try:
        with rclpy.init(args=args):
            node = ControllerClient()
            try:
                ok = node.run()
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    # Código de salida distinto de 0 si algo falló: útil en scripts y en CI.
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
