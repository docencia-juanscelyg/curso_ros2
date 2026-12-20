// moveit_demo.cpp — Planifica y ejecuta con MoveIt 2 desde C++ (MoveGroupInterface).
//
// Qué hace (lo mismo que moveit_demo.py de m3_8_moveit_py):
//   1. Objetivo ARTICULAR: lleva el brazo PRBT a una configuración de juntas.
//   2. Objetivo CARTESIANO: lleva la herramienta (prbt_tcp) a una pose; MoveIt
//      resuelve la cinemática inversa (IK) con el plugin IKFast del PRBT.
//   3. Planifica la vuelta al objetivo articular SIN ejecutarla.
//   4. Añade una caja a la planning scene en medio de ese camino, REPLANIFICA
//      y ejecuta: el nuevo plan rodea la caja y es más largo.
//
// Conceptos de ROS 2 / MoveIt que demuestra:
//   - MoveGroupInterface: cliente C++ de las acciones y servicios de move_group.
//   - PlanningSceneInterface: añadir objetos de colisión a la escena.
//   - Planificar (plan) y ejecutar (execute) por separado.
//   - Un executor en un hilo aparte: MoveGroupInterface necesita que el nodo
//     reciba /joint_states mientras el hilo principal espera al planificador.
//
// Cómo compilarlo y ejecutarlo:
//   colcon build --symlink-install --packages-select m3_8_moveit_cpp
//   source install/setup.bash
//   ros2 launch m3_8_moveit_cpp demo.launch.py          # añade rviz:=true para verlo
//
// Documentación oficial:
//   https://moveit.picknik.ai/main/doc/examples/move_group_interface/move_group_interface_tutorial.html

#include <cmath>
#include <cstddef>
#include <memory>
#include <string>
#include <thread>
#include <vector>

#include "geometry_msgs/msg/pose.hpp"
#include "moveit/move_group_interface/move_group_interface.hpp"
#include "moveit/planning_scene_interface/planning_scene_interface.hpp"
#include "moveit_msgs/msg/collision_object.hpp"
#include "rclcpp/rclcpp.hpp"
#include "shape_msgs/msg/solid_primitive.hpp"

using moveit::planning_interface::MoveGroupInterface;

namespace
{
// Grupo de planificación definido en el SRDF del PRBT (cadena base → brida).
const char kGroup[] = "manipulator";
// Enlace cuya pose fijamos en el objetivo cartesiano: el punto de trabajo de
// la herramienta (Tool Center Point).
const char kTcp[] = "prbt_tcp";
// Objetivo articular (rad), en el orden prbt_joint_1 ... prbt_joint_6.
const std::vector<double> kJointGoal {1.0, -0.3, 1.5, 0.0, 1.3, 0.0};
// Intentos de planificación antes de dar el objetivo por imposible.
constexpr int kPlanAttempts = 3;

// Longitud del camino en el espacio de juntas: suma de las distancias entre
// puntos consecutivos. Sirve para comparar el plan con y sin obstáculo.
double joint_path_length(const MoveGroupInterface::Plan & plan)
{
  const auto & points = plan.trajectory.joint_trajectory.points;
  double length = 0.0;
  for (std::size_t i = 1; i < points.size(); ++i) {
    double squared = 0.0;
    for (std::size_t j = 0; j < points[i].positions.size(); ++j) {
      const double delta = points[i].positions[j] - points[i - 1].positions[j];
      squared += delta * delta;
    }
    length += std::sqrt(squared);
  }
  return length;
}

// Planifica hacia el objetivo ya fijado en move_group y resume el resultado.
bool plan_and_report(
  MoveGroupInterface & move_group, MoveGroupInterface::Plan & plan,
  const rclcpp::Logger & logger)
{
  // plan() envía la petición a move_group y espera la respuesta. Devuelve un
  // MoveItErrorCode, que se convierte a bool: true solo si es SUCCESS.
  // OMPL es aleatorio: un intento puede fallar y el siguiente no. Por eso se
  // reintenta hasta kPlanAttempts veces antes de rendirse.
  bool found = false;
  for (int attempt = 1; attempt <= kPlanAttempts && !found; ++attempt) {
    found = static_cast<bool>(move_group.plan(plan));
    if (!found) {
      RCLCPP_WARN(logger, "Intento %d de %d sin plan válido", attempt, kPlanAttempts);
    }
  }
  if (!found) {
    RCLCPP_ERROR(logger, "No se encontró un plan");
    return false;
  }
  const auto & points = plan.trajectory.joint_trajectory.points;
  const double duration = rclcpp::Duration(points.back().time_from_start).seconds();
  RCLCPP_INFO(
    logger, "Plan OK: %zu puntos, %.2f s, longitud articular %.2f rad",
    points.size(), duration, joint_path_length(plan));
  return true;
}

bool execute_and_report(
  MoveGroupInterface & move_group, const MoveGroupInterface::Plan & plan,
  const rclcpp::Logger & logger)
{
  // execute() envía la trayectoria a move_group, que la pasa al controlador
  // de ros2_control (acción follow_joint_trajectory) y espera a que termine.
  if (!static_cast<bool>(move_group.execute(plan))) {
    RCLCPP_ERROR(logger, "Falló la ejecución");
    return false;
  }
  RCLCPP_INFO(logger, "Ejecutado");
  return true;
}
}  // namespace

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);

  // MoveGroupInterface lee robot_description, robot_description_semantic y
  // robot_description_kinematics de los parámetros DE ESTE NODO (el launch se
  // los pasa). automatically_declare_parameters_from_overrides los declara
  // todos sin tener que enumerarlos uno a uno.
  // ERROR TÍPICO: no pasar el URDF/SRDF a este nodo. Falla con «Unable to
  // parse SRDF» o «Robot model not loaded» aunque move_group sí los tenga.
  auto node = std::make_shared<rclcpp::Node>(
    "moveit_demo",
    rclcpp::NodeOptions().automatically_declare_parameters_from_overrides(true));
  const auto logger = node->get_logger();

  // El nodo tiene que procesar callbacks (estado de las juntas, respuestas de
  // las acciones) mientras main() espera dentro de plan() o execute(). Por eso
  // se hace spin en otro hilo.
  // ERROR TÍPICO: llamar a plan() sin ningún executor en marcha: se queda
  // esperando el estado actual del robot y acaba en «Failed to fetch current
  // robot state».
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  std::thread spinner([&executor]() {executor.spin();});

  MoveGroupInterface move_group(node, kGroup);
  moveit::planning_interface::PlanningSceneInterface scene;
  // Por defecto, OMPL con RRTConnect: planificador por muestreo, rápido y que
  // esquiva obstáculos. Los parámetros pipeline y planner_id permiten probar
  // otros (por ejemplo pipeline:=pilz planner_id:=LIN, ejercicio 1).
  // get_parameter_or devuelve el valor por defecto si el launch no lo pasa.
  const auto pipeline = node->get_parameter_or<std::string>("pipeline", "ompl");
  const auto planner_id =
    node->get_parameter_or<std::string>("planner_id", "RRTConnectkConfigDefault");
  move_group.setPlanningPipelineId(pipeline);
  move_group.setPlannerId(planner_id);
  // Escalamos velocidad y aceleración al 50 % para ir con calma.
  move_group.setPlanningTime(5.0);
  move_group.setMaxVelocityScalingFactor(0.5);
  move_group.setMaxAccelerationScalingFactor(0.5);
  RCLCPP_INFO(
    logger, "Brazo listo: grupo %s, marco de planificación %s, planificador %s/%s",
    kGroup, move_group.getPlanningFrame().c_str(), pipeline.c_str(), planner_id.c_str());

  MoveGroupInterface::Plan plan;
  bool ok = true;

  // --- 1) Objetivo articular -------------------------------------------------
  RCLCPP_INFO(logger, "[1/4] Objetivo articular: [1.00, -0.30, 1.50, 0.00, 1.30, 0.00] rad");
  move_group.setStartStateToCurrentState();
  move_group.setJointValueTarget(kJointGoal);
  ok = ok && plan_and_report(move_group, plan, logger) &&
    execute_and_report(move_group, plan, logger);

  // --- 2) Objetivo cartesiano ------------------------------------------------
  // Posición en el marco de planificación (world) y orientación con la
  // herramienta apuntando hacia abajo (giro de 180° sobre un eje horizontal).
  geometry_msgs::msg::Pose target;
  target.position.x = -0.22;
  target.position.y = 0.34;
  target.position.z = 0.45;
  target.orientation.x = 0.4794;
  target.orientation.y = 0.8776;
  target.orientation.z = 0.0;
  target.orientation.w = 0.0;
  if (ok) {
    RCLCPP_INFO(
      logger, "[2/4] Objetivo cartesiano: %s en (-0.22, 0.34, 0.45) m apuntando hacia abajo",
      kTcp);
    move_group.setStartStateToCurrentState();
    // ERROR TÍPICO: olvidar el segundo argumento. Sin él, MoveIt usa el último
    // enlace del grupo (prbt_flange) y la herramienta acaba desplazada.
    move_group.setPoseTarget(target, kTcp);
    ok = plan_and_report(move_group, plan, logger) &&
      execute_and_report(move_group, plan, logger);
  }

  // --- 3) Vuelta sin obstáculos: solo planificar ------------------------------
  if (ok) {
    RCLCPP_INFO(logger, "[3/4] Plan de vuelta al objetivo articular, sin obstáculos");
    move_group.setStartStateToCurrentState();
    move_group.setJointValueTarget(kJointGoal);
    ok = plan_and_report(move_group, plan, logger);
  }

  // --- 4) Obstáculo y replanificación ----------------------------------------
  if (ok) {
    moveit_msgs::msg::CollisionObject box;
    box.header.frame_id = move_group.getPlanningFrame();
    box.id = "caja";
    shape_msgs::msg::SolidPrimitive primitive;
    primitive.type = shape_msgs::msg::SolidPrimitive::BOX;
    primitive.dimensions = {0.15, 0.15, 0.30};  // x, y, z en metros
    geometry_msgs::msg::Pose box_pose;
    box_pose.position.x = -0.40;
    box_pose.position.y = 0.0;
    box_pose.position.z = 0.45;
    box_pose.orientation.w = 1.0;
    box.primitives.push_back(primitive);
    box.primitive_poses.push_back(box_pose);
    box.operation = moveit_msgs::msg::CollisionObject::ADD;
    // applyCollisionObject usa el servicio /apply_planning_scene de move_group
    // y espera la confirmación: al volver, la caja ya está en la escena.
    // ERROR TÍPICO: usar addCollisionObjects() y planificar enseguida. Ese
    // método solo publica en un topic y el plan puede salir antes de que
    // move_group se entere de la caja.
    scene.applyCollisionObject(box);
    RCLCPP_INFO(logger, "[4/4] Caja añadida en (-0.40, 0.00, 0.45) m; se replanifica");
    move_group.setStartStateToCurrentState();
    move_group.setJointValueTarget(kJointGoal);
    ok = plan_and_report(move_group, plan, logger) &&
      execute_and_report(move_group, plan, logger);
    // Dejamos la escena como estaba para poder repetir la demo.
    scene.removeCollisionObjects({"caja"});
  }

  RCLCPP_INFO(logger, ok ? "Demo terminada" : "Demo interrumpida por un error");
  executor.cancel();
  spinner.join();
  rclcpp::shutdown();
  return ok ? 0 : 1;
}
