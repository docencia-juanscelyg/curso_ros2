"""
Cámara y procesador en un solo proceso (módulo 2.7, Python).

Qué hace
    Crea los nodos camera_sim e image_processor dentro del mismo proceso y los
    atiende con un único executor. Es lo más parecido a un contenedor de
    componentes que ofrece rclpy.

Conceptos de ROS 2 que demuestra
    - Varios nodos en un proceso: executor.add_node() y executor.spin().
    - Limitación: rclpy NO tiene componentes cargables en tiempo de ejecución
      ni comunicación intra-proceso. Compartir proceso ahorra memoria y
      arranques, pero cada imagen se sigue serializando y copiando por el
      middleware. Para cero-copia hay que usar C++ (m2_7_components_cpp).

Cómo compilarlo y ejecutarlo
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-select m2_7_components_py
    source install/setup.bash
    ros2 run m2_7_components_py camera_pipeline

Documentación oficial
    https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html
"""

from m2_7_components_py.camera_sim import CameraSim
from m2_7_components_py.image_processor import ImageProcessor
import rclpy
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor


def main(args: list[str] | None = None) -> None:
    """Crea los dos nodos y los atiende con un executor."""
    try:
        with rclpy.init(args=args):
            camera = CameraSim()
            processor = ImageProcessor()
            # Un executor de un hilo basta: los dos callbacks son cortos. Ambos
            # nodos comparten el mismo contexto y el mismo participante DDS.
            # ERROR TÍPICO: llamar a rclpy.spin(camera) y después a
            # rclpy.spin(processor); el primer spin no vuelve nunca y el
            # segundo nodo no se atiende.
            executor = SingleThreadedExecutor()
            executor.add_node(camera)
            executor.add_node(processor)
            try:
                executor.spin()
            finally:
                executor.shutdown()
                camera.destroy_node()
                processor.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
