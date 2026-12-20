// Implementación del planificador en línea recta (módulo 3.4, ejercicio 2).
// Ver la cabecera para la descripción completa.
//
// Comprobar que EasyNav lo ve:
//   ros2 easynav plugins --planner --grep straight
//
// Documentación oficial:
//   Plugins de EasyNav: https://easynavigation.github.io/latest/plugins/index.html
//   pluginlib: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Pluginlib.html

#include "m3_4_ej2_straight_planner_cpp/straight_line_planner.hpp"

#include <algorithm>
#include <cmath>
#include <string>

#include "easynav_common/Parameters.hpp"
#include "easynav_costmap_common/cost_values.hpp"
#include "nav_msgs/msg/goals.hpp"
#include "nav_msgs/msg/odometry.hpp"

namespace m3_4_ej2_straight_planner_cpp
{

void StraightLinePlanner::on_initialize()
{
  auto node = get_node();
  const std::string & name = get_plugin_name();

  // Igual que en el CarrotController: declare_parameter_if_absent porque
  // on_initialize() se repite en cada reconfiguración del sistema.
  easynav::declare_parameter_if_absent<int>(*node, name + ".blocking_cost", blocking_cost_);
  node->get_parameter(name + ".blocking_cost", blocking_cost_);

  // Mismo nombre de topic que los planificadores de EasyNav
  // (<nodo>/<alias del plugin>/path): las vistas de RViz siguen valiendo.
  path_pub_ = node->create_publisher<nav_msgs::msg::Path>(
    node->get_node_base_interface()->get_fully_qualified_name() + std::string("/") + name +
    "/path", 10);

  RCLCPP_INFO(
    node->get_logger(), "[%s] StraightLinePlanner: celdas con coste >= %d bloquean la recta",
    name.c_str(), blocking_cost_);
}

nav_msgs::msg::Path StraightLinePlanner::straight_path(
  const geometry_msgs::msg::Pose & start, const geometry_msgs::msg::Pose & goal, double step)
{
  nav_msgs::msg::Path path;
  const double dx = goal.position.x - start.position.x;
  const double dy = goal.position.y - start.position.y;
  const double length = std::hypot(dx, dy);
  const double heading = std::atan2(dy, dx);
  // Al menos un tramo, aunque el objetivo esté encima del robot.
  const int n = std::max(1, static_cast<int>(std::ceil(length / step)));

  for (int i = 0; i <= n; ++i) {
    const double t = static_cast<double>(i) / n;
    geometry_msgs::msg::PoseStamped p;
    p.pose.position.x = start.position.x + t * dx;
    p.pose.position.y = start.position.y + t * dy;
    // Cuaternión de un giro «heading» alrededor de Z (sin tf2: basta así).
    p.pose.orientation.z = std::sin(heading / 2.0);
    p.pose.orientation.w = std::cos(heading / 2.0);
    path.poses.push_back(p);
  }
  // La última pose lleva la orientación pedida en el objetivo: el controlador
  // la usa para el giro final.
  path.poses.back().pose.orientation = goal.orientation;
  return path;
}

std::optional<std::pair<double, double>> StraightLinePlanner::first_blocked(
  const nav_msgs::msg::Path & path, const easynav::Costmap2D & map, unsigned char max_cost)
{
  for (const auto & p : path.poses) {
    unsigned int mx = 0;
    unsigned int my = 0;
    const double x = p.pose.position.x;
    const double y = p.pose.position.y;
    // Fuera del mapa cuenta como bloqueado: no sabemos qué hay.
    if (!map.worldToMap(x, y, mx, my)) {
      return std::make_pair(x, y);
    }
    const unsigned char cost = map.getCost(mx, my);
    // ERROR TÍPICO: tratar NO_INFORMATION (255) como libre. Es mayor que
    // cualquier umbral razonable, así que aquí ya cuenta como bloqueado.
    if (cost >= max_cost) {
      return std::make_pair(x, y);
    }
  }
  return std::nullopt;
}

void StraightLinePlanner::update(easynav::NavState & nav_state)
{
  // Sin objetivo, pose o mapa no hay nada que planificar. Ocurre en los primeros
  // ciclos, antes de que los otros módulos escriban sus claves.
  // ERROR TÍPICO: llamar a get<T>() sin comprobar has() antes; lanza una
  // excepción y el ciclo de planificación se interrumpe.
  if (!nav_state.has("goals") || !nav_state.has("robot_pose") || !nav_state.has("map")) {
    return;
  }
  const auto & goals = nav_state.get<nav_msgs::msg::Goals>("goals");
  if (goals.goals.empty()) {
    set_path(nav_state, nav_msgs::msg::Path());
    return;
  }

  // get_safe() devuelve una COPIA protegida por mutex: robot_pose lo escribe el
  // localizador desde el ciclo de tiempo real mientras nosotros leemos.
  const auto robot_pose = nav_state.get_safe<nav_msgs::msg::Odometry>("robot_pose");
  const auto & map = nav_state.get<easynav::Costmap2D>("map");

  auto path = straight_path(robot_pose.pose.pose, goals.goals.front().pose, map.getResolution());
  path.header.frame_id = goals.header.frame_id;
  path.header.stamp = get_node()->now();
  for (auto & p : path.poses) {
    p.header = path.header;
  }

  const auto blocked = first_blocked(path, map, static_cast<unsigned char>(blocking_cost_));
  if (blocked) {
    // Ruta vacía = «no hay ruta». El evaluador no_path del DiagnosticRecoveryManager
    // lo detecta y decide qué hacer (reintentar, cancelar la misión...).
    if (!was_blocked_) {
      RCLCPP_WARN(
        get_node()->get_logger(), "Línea recta bloqueada en (%.2f, %.2f): no hay ruta",
        blocked->first, blocked->second);
    }
    was_blocked_ = true;
    nav_state.set("straight_line.blocked_at", std::vector<double>{blocked->first, blocked->second});
    set_path(nav_state, nav_msgs::msg::Path());
    return;
  }
  was_blocked_ = false;
  set_path(nav_state, path);
}

void StraightLinePlanner::set_path(easynav::NavState & nav_state, const nav_msgs::msg::Path & path)
{
  if (path_pub_->get_subscription_count() > 0) {
    path_pub_->publish(path);
  }
  nav_state.set("path", path);
}

}  // namespace m3_4_ej2_straight_planner_cpp

#include "pluginlib/class_list_macros.hpp"
// Registra la clase para pluginlib: (clase concreta, clase base).
PLUGINLIB_EXPORT_CLASS(
  m3_4_ej2_straight_planner_cpp::StraightLinePlanner, easynav::PlannerMethodBase)
