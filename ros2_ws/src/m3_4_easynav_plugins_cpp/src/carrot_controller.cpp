// Implementación del controlador «zanahoria» (módulo 3.4). Ver la cabecera.
//
// Compilar y probar:
//   colcon build --symlink-install --packages-select m3_4_easynav_plugins_cpp
//   ros2 easynav plugins --controller --grep carrot      # ¿lo ve EasyNav?
//   ros2 launch m3_4_easynav_plugins_cpp carrot.launch.py   # EasyNav con este plugin
//
// Documentación oficial:
//   Plugins de EasyNav: https://easynavigation.github.io/latest/plugins/index.html
//   pluginlib: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Pluginlib.html

#include "m3_4_easynav_plugins_cpp/carrot_controller.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <string>

#include "easynav_common/Parameters.hpp"
#include "nav_msgs/msg/goals.hpp"
#include "nav_msgs/msg/odometry.hpp"

namespace m3_4_easynav_plugins_cpp
{

void CarrotController::on_initialize()
{
  auto node = get_node();
  // Los parámetros del plugin viven en el nodo controller_node, con el nombre
  // del plugin como prefijo («carrot.lookahead_dist»...): así dos plugins
  // pueden tener parámetros con el mismo nombre sin chocar.
  const std::string & name = get_plugin_name();

  // declare_parameter_if_absent y no declare_parameter: EasyNav vuelve a llamar
  // a on_initialize() en cada reconfiguración (cleanup + configure) y los
  // parámetros siguen declarados (rclcpp no permite «desdeclararlos»).
  // ERROR TÍPICO: usar declare_parameter a secas; la segunda configuración
  // falla con ParameterAlreadyDeclaredException.
  easynav::declare_parameter_if_absent<double>(*node, name + ".lookahead_dist", lookahead_dist_);
  easynav::declare_parameter_if_absent<double>(*node, name + ".k_angular", k_angular_);
  easynav::declare_parameter_if_absent<double>(*node, name + ".k_linear", k_linear_);
  easynav::declare_parameter_if_absent<double>(
    *node, name + ".rotate_in_place_angle", rotate_in_place_angle_);
  easynav::declare_parameter_if_absent<double>(*node, name + ".goal_tolerance", goal_tolerance_);
  easynav::declare_parameter_if_absent<double>(*node, name + ".yaw_tolerance", yaw_tolerance_);

  node->get_parameter(name + ".lookahead_dist", lookahead_dist_);
  node->get_parameter(name + ".k_angular", k_angular_);
  node->get_parameter(name + ".k_linear", k_linear_);
  node->get_parameter(name + ".rotate_in_place_angle", rotate_in_place_angle_);
  node->get_parameter(name + ".goal_tolerance", goal_tolerance_);
  node->get_parameter(name + ".yaw_tolerance", yaw_tolerance_);

  // Los límites de velocidad son del ROBOT, no del plugin: se configuran una
  // vez en controller_node.robot_limits y el suavizador de velocidad de EasyNav
  // los impone (también las aceleraciones) a todo lo que se publica.
  const auto limits = get_robot_limits();
  max_linear_vel_ = limits.max_linear_vel;
  max_angular_vel_ = limits.max_angular_vel;

  RCLCPP_INFO(
    node->get_logger(), "[%s] CarrotController: lookahead %.2f m, k_angular %.2f, "
    "k_linear %.2f, v_max %.2f m/s, w_max %.2f rad/s", name.c_str(), lookahead_dist_,
    k_angular_, k_linear_, max_linear_vel_, max_angular_vel_);
}

void CarrotController::set_stop(easynav::NavState & nav_state)
{
  cmd_.header.stamp = get_node()->now();
  cmd_.twist.linear.x = 0.0;
  cmd_.twist.angular.z = 0.0;
  nav_state.set("cmd_vel", cmd_);
}

void CarrotController::update_rt(easynav::NavState & nav_state)
{
  // 1. Entradas: SOLO del NavState. Si aún no hay ruta o pose, no hacemos nada.
  // ERROR TÍPICO: llamar a get<T>() sin comprobar has(): lanza una excepción.
  if (!nav_state.has("path") || !nav_state.has("robot_pose")) {
    return;
  }
  // get_safe() devuelve una copia: "path" lo escribe el planificador en el ciclo
  // NO de tiempo real (otro hilo) y una referencia podría quedar invalidada.
  const auto path = nav_state.get_safe<nav_msgs::msg::Path>("path");
  const auto odom = nav_state.get_safe<nav_msgs::msg::Odometry>("robot_pose");
  const auto & pose = odom.pose.pose;
  cmd_.header.frame_id = path.header.frame_id;

  // Sin ruta (objetivo alcanzado o cancelado): parar.
  if (path.poses.empty()) {
    set_stop(nav_state);
    return;
  }

  // 2. ¿Hemos llegado a la posición? Entonces solo falta la orientación: EasyNav
  //    (SystemNode) da el objetivo por alcanzado cuando se cumplen A LA VEZ
  //    position_tolerance y angle_tolerance. La orientación pedida está en el
  //    objetivo ("goals"); si no, en el último punto de la ruta.
  // ERROR TÍPICO: pararse al llegar a la posición sin girar a la orientación
  // final; el robot se queda quieto y la navegación nunca termina (FINISHED).
  const auto & last = path.poses.back().pose;
  const double dist_goal = std::hypot(
    last.position.x - pose.position.x, last.position.y - pose.position.y);
  if (dist_goal < goal_tolerance_) {
    geometry_msgs::msg::Quaternion goal_q = last.orientation;
    if (nav_state.has("goals")) {
      const auto goals = nav_state.get_safe<nav_msgs::msg::Goals>("goals");
      if (!goals.goals.empty()) {
        goal_q = goals.goals.front().pose.orientation;
      }
    }
    const double yaw_error = normalize(yaw_of(goal_q) - yaw_of(pose.orientation));
    if (std::abs(yaw_error) < yaw_tolerance_) {
      set_stop(nav_state);
      return;
    }
    cmd_.header.stamp = get_node()->now();
    cmd_.twist.linear.x = 0.0;
    cmd_.twist.angular.z = std::clamp(
      k_angular_ * yaw_error, -max_angular_vel_, max_angular_vel_);
    nav_state.set("cmd_vel", cmd_);
    nav_state.set("carrot.heading_error", yaw_error);
    return;
  }

  // 3. La zanahoria: un punto de la ruta a lookahead_dist por delante.
  const auto carrot = carrot_pose(path, closest_index(path, pose), lookahead_dist_);
  const double target_heading = std::atan2(
    carrot.position.y - pose.position.y, carrot.position.x - pose.position.x);
  const double error = normalize(target_heading - yaw_of(pose.orientation));

  // 4. Control proporcional, limitado por los límites del robot.
  const double w = std::clamp(k_angular_ * error, -max_angular_vel_, max_angular_vel_);
  double v = 0.0;
  if (std::abs(error) < rotate_in_place_angle_) {
    // cos(error) reduce la velocidad cuanto peor orientados estamos; k_linear *
    // dist_goal frena al acercarse a la meta.
    v = std::min(max_linear_vel_, k_linear_ * dist_goal) * std::cos(error);
  }

  // 5. Salidas: al NavState. El sello de tiempo debe ser NUEVO en cada ciclo:
  //    EasyNav descarta un mando con el mismo sello y valor que el anterior
  //    (lo considera «caducado») y acabaría parando el robot.
  cmd_.header.stamp = get_node()->now();
  cmd_.twist.linear.x = v;
  cmd_.twist.angular.z = w;
  nav_state.set("cmd_vel", cmd_);
  // Clave propia: cualquier otro módulo (o la herramienta nav_state) puede leerla.
  nav_state.set("carrot.heading_error", error);
}

std::size_t CarrotController::closest_index(
  const nav_msgs::msg::Path & path, const geometry_msgs::msg::Pose & pose)
{
  std::size_t best = 0;
  double best_d = std::numeric_limits<double>::max();
  for (std::size_t i = 0; i < path.poses.size(); ++i) {
    const auto & p = path.poses[i].pose.position;
    const double d = std::hypot(p.x - pose.position.x, p.y - pose.position.y);
    if (d < best_d) {
      best_d = d;
      best = i;
    }
  }
  return best;
}

geometry_msgs::msg::Pose CarrotController::carrot_pose(
  const nav_msgs::msg::Path & path, std::size_t from, double lookahead)
{
  double accumulated = 0.0;
  for (std::size_t i = from + 1; i < path.poses.size(); ++i) {
    const auto & a = path.poses[i - 1].pose.position;
    const auto & b = path.poses[i].pose.position;
    accumulated += std::hypot(b.x - a.x, b.y - a.y);
    if (accumulated >= lookahead) {
      return path.poses[i].pose;
    }
  }
  // La ruta restante es más corta que lookahead: la zanahoria es la meta.
  return path.poses.back().pose;
}

double CarrotController::yaw_of(const geometry_msgs::msg::Quaternion & q)
{
  // Yaw (giro alrededor de Z) de un cuaternio, sin depender de tf2.
  return std::atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z));
}

double CarrotController::normalize(double angle)
{
  return std::atan2(std::sin(angle), std::cos(angle));
}

}  // namespace m3_4_easynav_plugins_cpp

// Registro en pluginlib: (clase concreta, clase base). El nombre con el que se
// pide en el YAML ("m3_4_easynav_plugins_cpp/CarrotController") está en
// carrot_controller_plugins.xml.
// ERROR TÍPICO: olvidar esta macro; la biblioteca compila pero EasyNav no
// encuentra la clase («Failed to load library» / «class not found»).
#include "pluginlib/class_list_macros.hpp"
PLUGINLIB_EXPORT_CLASS(m3_4_easynav_plugins_cpp::CarrotController, easynav::ControllerMethodBase)
