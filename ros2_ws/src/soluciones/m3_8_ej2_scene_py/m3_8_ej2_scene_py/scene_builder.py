"""
Añade obstáculos a la planning scene de move_group (solución del ejercicio 2, 3.8).

Qué hace:
  Construye un PlanningScene «diferencial» con una mesa y una pared (y, con
  block_goal:=true, un bloque justo en el objetivo cartesiano de la demo) y lo
  envía al servicio /apply_planning_scene de move_group. Espera la respuesta
  y termina.

Conceptos de ROS 2 / MoveIt que demuestra:
  - La planning scene es estado de move_group que se modifica con un servicio
    normal de ROS 2: no hace falta ninguna biblioteca de MoveIt para usarla.
  - PlanningScene con is_diff=True: solo se envían los cambios.
  - Cliente de servicio síncrono desde main (fuera de un callback).

Cómo ejecutarlo (con move_group en marcha):
  ros2 launch m3_8_moveit_cpp prbt_moveit.launch.py rviz:=true
  ros2 run m3_8_ej2_scene_py scene_builder --ros-args -p block_goal:=true

Documentación oficial:
  https://moveit.picknik.ai/main/doc/examples/planning_scene_ros_api/planning_scene_ros_api_tutorial.html
"""

from geometry_msgs.msg import Pose
from moveit_msgs.msg import CollisionObject, PlanningScene
from moveit_msgs.srv import ApplyPlanningScene
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from shape_msgs.msg import SolidPrimitive


def make_box(object_id: str, size: tuple[float, float, float],
             center: tuple[float, float, float]) -> CollisionObject:
    """Crea una caja en el marco world con su tamaño y su centro (en metros)."""
    box = CollisionObject()
    box.header.frame_id = 'world'
    box.id = object_id
    primitive = SolidPrimitive()
    primitive.type = SolidPrimitive.BOX
    primitive.dimensions = list(size)
    pose = Pose()
    pose.position.x, pose.position.y, pose.position.z = center
    pose.orientation.w = 1.0
    box.primitives.append(primitive)
    box.primitive_poses.append(pose)
    box.operation = CollisionObject.ADD
    return box


class SceneBuilder(Node):
    """Nodo que envía los obstáculos a move_group."""

    def __init__(self) -> None:
        super().__init__('scene_builder')
        self.block_goal = self.declare_parameter('block_goal', False).value
        self.client = self.create_client(ApplyPlanningScene, '/apply_planning_scene')

    def build_scene(self) -> PlanningScene:
        """Devuelve el PlanningScene diferencial con los obstáculos."""
        scene = PlanningScene()
        # is_diff=True: move_group AÑADE estos objetos a su escena.
        # ERROR TÍPICO: dejarlo en False. Entonces el mensaje sustituye la
        # escena COMPLETA, incluido el estado del robot, por la que enviamos
        # (casi vacía), y el brazo «salta» a la posición cero en RViz.
        scene.is_diff = True
        # Mesa: su cara superior queda 1 cm por debajo de la base del brazo.
        # ERROR TÍPICO: ponerla justo en z = 0. La base del robot la toca, el
        # estado inicial queda en colisión y TODOS los planes fallan.
        objects = [
            make_box('mesa', (1.2, 1.2, 0.04), (0.0, 0.0, -0.03)),
            # Pared detrás de la zona de trabajo.
            make_box('pared', (1.2, 0.04, 1.0), (0.0, -0.65, 0.5)),
        ]
        if self.block_goal:
            # Bloque centrado en el objetivo cartesiano de la demo (prbt_tcp en
            # (-0.22, 0.34, 0.45)): ninguna solución de la IK estará libre.
            objects.append(make_box('bloqueo', (0.12, 0.12, 0.12), (-0.22, 0.34, 0.45)))
        scene.world.collision_objects = objects
        return scene

    def apply(self) -> bool:
        """Llama al servicio y espera la respuesta (máximo 5 s)."""
        if not self.client.wait_for_service(timeout_sec=10.0):
            self.get_logger().error('No está /apply_planning_scene: ¿está move_group en marcha?')
            return False
        request = ApplyPlanningScene.Request()
        request.scene = self.build_scene()
        future = self.client.call_async(request)
        # spin_until_future_complete procesa la respuesta sin bloquear el nodo.
        rclpy.spin_until_future_complete(self, future, timeout_sec=5.0)
        response = future.result()
        if response is None or not response.success:
            self.get_logger().error('move_group no aplicó la escena')
            return False
        names = ', '.join(obj.id for obj in request.scene.world.collision_objects)
        self.get_logger().info(f'Escena aplicada: {names}')
        return True


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: aplica la escena una vez y termina."""
    with rclpy.init(args=args):
        node = SceneBuilder()
        try:
            node.apply()
        except (KeyboardInterrupt, ExternalShutdownException):
            pass
        finally:
            node.destroy_node()


if __name__ == '__main__':
    main()
