"""
Nodo que muestra cómo encuentra ROS 2 los paquetes (módulo 1.1, versión Python).

Qué hace
--------
Al arrancar, el nodo ``workspace_info`` escribe en el log:

1. El *share directory* de su propio paquete (``m1_1_workspace_py``), que está en el
   overlay (``ros2_ws/install``).
2. El *share directory* de ``std_msgs``, que está en el underlay (``/opt/ros/rolling``).
3. Las capas de ``AMENT_PREFIX_PATH`` en el orden en que se consultan. La primera
   capa que contiene un paquete «gana»: por eso el overlay aparece antes que el underlay.

Después termina: no necesita ``spin`` porque no tiene callbacks.

Conceptos de ROS 2 que demuestra
--------------------------------
- Workspace, underlay y overlay.
- El índice de recursos de ament (*ament index*), que usan ``ros2 run``, ``ros2 launch``
  y los propios nodos para localizar paquetes y archivos instalados.
- Variable de entorno ``AMENT_PREFIX_PATH``, que rellenan los ``setup.bash``.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m1_1_workspace_py
    source install/setup.bash
    ros2 run m1_1_workspace_py workspace_info

Documentación oficial
---------------------
- Workspace: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Creating-A-Workspace/Creating-A-Workspace.html
- colcon: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Colcon-Tutorial.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

# --- Importaciones -----------------------------------------------------------
# ament_index_python consulta el índice de recursos de ament. Usamos las funciones
# actuales que devuelven objetos pathlib.Path (get_package_share_path) en lugar de
# cadenas (get_package_share_directory): las rutas son más cómodas de manipular.
from ament_index_python.packages import get_package_share_path
from ament_index_python.packages import PackageNotFoundError
# get_search_paths() devuelve las capas de AMENT_PREFIX_PATH que existen en disco.
from ament_index_python.search_paths import get_search_paths
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


class WorkspaceInfo(Node):
    """Nodo que informa de dónde están instalados los paquetes."""

    def __init__(self) -> None:
        # Mismo nombre de nodo que en la versión C++, para poder comparar.
        super().__init__('workspace_info')

    def report(self) -> None:
        """Escribe en el log la información del entorno y vuelve."""
        logger = self.get_logger()

        # --- 1 y 2: share directory de un paquete del overlay y de otro del underlay ---
        # El share directory contiene package.xml, launch files, configuración...
        # Es lo que un nodo usa para encontrar SUS archivos instalados sin escribir
        # rutas absolutas.
        # ERROR TÍPICO: escribir rutas como '/home/yo/ros2_ws/src/mi_paquete/config'.
        # Funcionan en tu equipo y fallan en cualquier otro (o tras instalar).
        for package in ('m1_1_workspace_py', 'std_msgs'):
            try:
                share = get_package_share_path(package)
                logger.info(f'share de {package}: {share}')
            except PackageNotFoundError:
                # Ocurre si el paquete no está en ninguna capa activada.
                logger.error(f'No encuentro el paquete {package}: ¿hiciste source?')

        # --- 3: capas del entorno, en orden de búsqueda ---------------------------
        # Cada `source .../setup.bash` añade su capa DELANTE de las anteriores; por
        # eso la última que activas (tu overlay) es la primera que se consulta.
        layers = get_search_paths()
        logger.info(f'AMENT_PREFIX_PATH tiene {len(layers)} capas (se buscan en este orden):')
        for index, layer in enumerate(layers, start=1):
            logger.info(f'  {index}. {layer}')


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: crea el nodo, informa y termina."""
    try:
        with rclpy.init(args=args):
            node = WorkspaceInfo()
            try:
                # No llamamos a rclpy.spin(): el nodo no tiene timers ni
                # suscripciones, así que hace su trabajo y termina.
                node.report()
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
