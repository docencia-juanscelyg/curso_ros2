"""
Planifica y ejecuta con MoveIt 2 desde Python (moveit_py).

Qué hace (lo mismo que moveit_demo.cpp de m3_8_moveit_cpp):
  1. Objetivo ARTICULAR: lleva el brazo PRBT a una configuración de juntas.
  2. Objetivo CARTESIANO: lleva la herramienta (prbt_tcp) a una pose; MoveIt
     resuelve la cinemática inversa (IK) con el plugin IKFast del PRBT.
  3. Planifica la vuelta al objetivo articular SIN ejecutarla.
  4. Añade una caja a la planning scene en medio de ese camino, REPLANIFICA y
     ejecuta: el nuevo plan rodea la caja y es más largo.

Conceptos de ROS 2 / MoveIt que demuestra:
  - MoveItPy: enlaces de Python de MoveItCpp. Planifica en el propio proceso,
    sin move_group (la versión C++ usa move_group a través de acciones).
  - PlanningComponent: objetivo, plan() y resultado.
  - PlanningSceneMonitor.read_write(): modificar la escena con un bloqueo.
  - rclpy.init() antes de crear MoveItPy y shutdown() al acabar.

Cómo compilarlo y ejecutarlo:
  colcon build --symlink-install --packages-select m3_8_moveit_py
  source install/setup.bash
  ros2 launch m3_8_moveit_py demo.launch.py          # añade rviz:=true para verlo

Documentación oficial:
  https://moveit.picknik.ai/main/doc/examples/motion_planning_python_api/motion_planning_python_api_tutorial.html
"""

import math
from typing import Any

from geometry_msgs.msg import Pose, PoseStamped
from moveit.core.robot_state import RobotState  # type: ignore[import-untyped]
from moveit.planning import MoveItPy, PlanRequestParameters  # type: ignore[import-untyped]
from moveit_msgs.msg import CollisionObject
import numpy as np
import rclpy
from rclpy.logging import get_logger
from shape_msgs.msg import SolidPrimitive

# Grupo de planificación definido en el SRDF del PRBT (cadena base → brida).
GROUP = 'manipulator'
# Enlace cuya pose fijamos en el objetivo cartesiano (Tool Center Point).
TCP = 'prbt_tcp'
# Objetivo articular (rad), en el orden prbt_joint_1 ... prbt_joint_6.
JOINT_GOAL = [1.0, -0.3, 1.5, 0.0, 1.3, 0.0]
# Intentos de planificación antes de dar el objetivo por imposible.
PLAN_ATTEMPTS = 3


def joint_path_length(trajectory: Any) -> float:
    """
    Calcula la longitud del camino en el espacio de juntas.

    Suma las distancias entre puntos consecutivos. Sirve para comparar el plan
    con y sin obstáculo.
    """
    points = trajectory.get_robot_trajectory_msg().joint_trajectory.points
    return sum(
        math.dist(points[i - 1].positions, points[i].positions)
        for i in range(1, len(points)))


def plan_and_report(component: Any, request: Any, logger: Any) -> Any:
    """Planifica hacia el objetivo ya fijado y resume el resultado (None si falla)."""
    # request contiene la petición de moveit_py.yaml (demo.plan_request_params):
    # por defecto OMPL, RRTConnect, 5 s y velocidad y aceleración al 50 %.
    # OMPL es aleatorio: un intento puede fallar y el siguiente no. Por eso
    # se reintenta hasta PLAN_ATTEMPTS veces antes de rendirse.
    result = None
    for attempt in range(1, PLAN_ATTEMPTS + 1):
        result = component.plan(single_plan_parameters=request)
        if result:
            break
        logger.warning(f'Intento {attempt} de {PLAN_ATTEMPTS} sin plan válido')
    if not result:
        logger.error('No se encontró un plan')
        return None
    trajectory = result.trajectory
    logger.info(
        f'Plan OK: {len(trajectory)} puntos, {trajectory.duration:.2f} s, '
        f'longitud articular {joint_path_length(trajectory):.2f} rad')
    return trajectory


def execute_and_report(robot: MoveItPy, trajectory: Any, logger: Any) -> bool:
    """Ejecuta la trayectoria con el controlador de ros2_control."""
    # controllers=[] deja que MoveIt elija el controlador que maneja esas
    # juntas (prbt_arm_controller, declarado en prbt_controllers.yaml).
    status = robot.execute(trajectory, controllers=[])
    if not status:
        logger.error('Falló la ejecución')
        return False
    logger.info('Ejecutado')
    return True


def make_box() -> CollisionObject:
    """Crea la caja que se interpone en el camino de vuelta."""
    box = CollisionObject()
    box.header.frame_id = 'world'
    box.id = 'caja'
    primitive = SolidPrimitive()
    primitive.type = SolidPrimitive.BOX
    primitive.dimensions = [0.15, 0.15, 0.30]  # x, y, z en metros
    pose = Pose()
    pose.position.x = -0.40
    pose.position.y = 0.0
    pose.position.z = 0.45
    pose.orientation.w = 1.0
    box.primitives.append(primitive)
    box.primitive_poses.append(pose)
    box.operation = CollisionObject.ADD
    return box


def run_demo(robot: MoveItPy, logger: Any) -> bool:
    """Ejecuta los cuatro pasos de la demo; devuelve False al primer fallo."""
    arm = robot.get_planning_component(GROUP)
    model = robot.get_robot_model()
    scene_monitor = robot.get_planning_scene_monitor()
    # Lee del nodo los parámetros demo.plan_request_params.* (pipeline,
    # planificador, tiempo y escalados) que el launch tomó de moveit_py.yaml.
    request = PlanRequestParameters(robot, 'demo')
    logger.info(
        f'Brazo listo: grupo {GROUP}, marco de planificación {model.model_frame}, '
        f'planificador {request.planning_pipeline}/{request.planner_id}')

    # El objetivo articular se expresa como un RobotState completo.
    joint_goal = RobotState(model)
    joint_goal.set_joint_group_positions(GROUP, np.array(JOINT_GOAL))

    # --- 1) Objetivo articular ---------------------------------------------
    logger.info('[1/4] Objetivo articular: [1.00, -0.30, 1.50, 0.00, 1.30, 0.00] rad')
    # ERROR TÍPICO: no fijar el estado inicial. Sin esta llamada, el plan
    # arranca del último estado usado y la ejecución falla porque el brazo
    # real (o simulado) no está ahí.
    arm.set_start_state_to_current_state()
    arm.set_goal_state(robot_state=joint_goal)
    trajectory = plan_and_report(arm, request, logger)
    if trajectory is None or not execute_and_report(robot, trajectory, logger):
        return False

    # --- 2) Objetivo cartesiano --------------------------------------------
    logger.info(f'[2/4] Objetivo cartesiano: {TCP} en (-0.22, 0.34, 0.45) m apuntando hacia abajo')
    target = PoseStamped()
    target.header.frame_id = 'world'
    target.pose.position.x = -0.22
    target.pose.position.y = 0.34
    target.pose.position.z = 0.45
    target.pose.orientation.x = 0.4794
    target.pose.orientation.y = 0.8776
    target.pose.orientation.z = 0.0
    target.pose.orientation.w = 0.0
    arm.set_start_state_to_current_state()
    # ERROR TÍPICO: olvidar pose_link. Hay que decir QUÉ enlace va a esa pose.
    arm.set_goal_state(pose_stamped_msg=target, pose_link=TCP)
    trajectory = plan_and_report(arm, request, logger)
    if trajectory is None or not execute_and_report(robot, trajectory, logger):
        return False

    # --- 3) Vuelta sin obstáculos: solo planificar --------------------------
    logger.info('[3/4] Plan de vuelta al objetivo articular, sin obstáculos')
    arm.set_start_state_to_current_state()
    arm.set_goal_state(robot_state=joint_goal)
    if plan_and_report(arm, request, logger) is None:
        return False

    # --- 4) Obstáculo y replanificación ------------------------------------
    # read_write() bloquea la escena mientras la modificamos: nadie puede
    # planificar con una escena a medio cambiar.
    with scene_monitor.read_write() as scene:
        scene.apply_collision_object(make_box())
        # ERROR TÍPICO: no llamar a update() tras modificar la escena: el
        # estado interno queda «sucio» y la comprobación de colisiones puede
        # usar transformaciones antiguas.
        scene.current_state.update()
    logger.info('[4/4] Caja añadida en (-0.40, 0.00, 0.45) m; se replanifica')
    arm.set_start_state_to_current_state()
    arm.set_goal_state(robot_state=joint_goal)
    trajectory = plan_and_report(arm, request, logger)
    ok = trajectory is not None and execute_and_report(robot, trajectory, logger)
    # Dejamos la escena como estaba para poder repetir la demo.
    with scene_monitor.read_write() as scene:
        scene.remove_all_collision_objects()
        scene.current_state.update()
    return ok


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa rclpy, crea MoveItPy y ejecuta la demo."""
    # rclpy.init() debe ir ANTES de MoveItPy: MoveItPy crea su nodo de ROS 2
    # (en C++) dentro del contexto que inicializa rclpy.
    rclpy.init(args=args)
    logger = get_logger('moveit_demo')
    # node_name debe coincidir con el name del Node del launch: así MoveItPy
    # recibe los parámetros (URDF, SRDF, pipelines...) que el launch le pasa.
    robot = MoveItPy(node_name='moveit_demo')
    ok = False
    try:
        ok = run_demo(robot, logger)
    except KeyboardInterrupt:
        pass
    finally:
        logger.info('Demo terminada' if ok else 'Demo interrumpida por un error')
        # MoveItPy no es un nodo de rclpy: no hay destroy_node(). shutdown()
        # para sus hilos internos y libera el monitor de la escena.
        robot.shutdown()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
