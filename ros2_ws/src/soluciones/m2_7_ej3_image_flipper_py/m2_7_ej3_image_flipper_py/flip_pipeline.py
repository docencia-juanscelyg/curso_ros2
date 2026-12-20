"""
Cadena cámara → volteo → procesado en un solo proceso (solución 2.7, ej. 3).

Qué hace
    Crea camera_sim e image_processor (de m2_7_components_py) e
    image_flipper (de este paquete) en el mismo proceso y los atiende con un
    executor. El procesador se remapea para escuchar image_flipped.

Conceptos de ROS 2 que demuestra
    - Varios nodos en un proceso con un executor (lo más parecido a un
      contenedor de componentes en rclpy).
    - Remapeo dirigido a UN nodo: ``image_processor:image_raw:=image_flipped``
      solo afecta al nodo llamado image_processor.

Cómo compilarlo y ejecutarlo
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-up-to m2_7_ej3_image_flipper_py
    source install/setup.bash
    ros2 run m2_7_ej3_image_flipper_py flip_pipeline

Documentación oficial
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Node-arguments.html
"""

import sys

from m2_7_components_py.camera_sim import CameraSim
from m2_7_components_py.image_processor import ImageProcessor
from m2_7_ej3_image_flipper_py.image_flipper import ImageFlipper
import rclpy
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor

# Remapeo solo para el nodo image_processor. Los demás nodos del proceso
# siguen usando image_raw tal cual.
# ERROR TÍPICO: escribir '-r image_raw:=image_flipped' sin el prefijo del
# nodo; se aplicaría a TODOS los nodos del proceso y el volteador acabaría
# escuchando su propia salida.
PROCESSOR_REMAP = ['--ros-args', '-r', 'image_processor:image_raw:=image_flipped']


def main(args: list[str] | None = None) -> None:
    """Crea los tres nodos y los atiende con un executor."""
    argv = list(sys.argv if args is None else args) + PROCESSOR_REMAP
    try:
        with rclpy.init(args=argv):
            nodes = [CameraSim(), ImageFlipper(), ImageProcessor()]
            executor = SingleThreadedExecutor()
            for node in nodes:
                executor.add_node(node)
            try:
                executor.spin()
            finally:
                executor.shutdown()
                for node in nodes:
                    node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
