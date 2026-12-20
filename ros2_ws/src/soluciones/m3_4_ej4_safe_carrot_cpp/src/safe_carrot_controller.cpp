// Implementación del controlador «zanahoria prudente» (módulo 3.4, reto 4).
// Ver la cabecera para la descripción completa.
//
// Documentación oficial:
//   Plugins de EasyNav: https://easynavigation.github.io/latest/plugins/index.html
//   pluginlib: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Pluginlib.html

#include "m3_4_ej4_safe_carrot_cpp/safe_carrot_controller.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <string>

#include "easynav_common/Parameters.hpp"
#include "easynav_common/RTTFBuffer.hpp"
#include "easynav_sensors/types/PointPerception.hpp"
#include "geometry_msgs/msg/twist_stamped.hpp"

namespace m3_4_ej4_safe_carrot_cpp
{

void SafeCarrotController::on_initialize()
{
  // Primero los parámetros de la zanahoria (lookahead, ganancias...): mismos
  // nombres, con el prefijo del alias del plugin en el YAML.
  CarrotController::on_initialize();

  auto node = get_node();
  const std::string & name = get_plugin_name();
  easynav::declare_parameter_if_absent<double>(*node, name + ".stop_dist", stop_dist_);
  easynav::declare_parameter_if_absent<double>(*node, name + ".slow_dist", slow_dist_);
  easynav::declare_parameter_if_absent<double>(*node, name + ".lookahead_box", lookahead_box_);
  node->get_parameter(name + ".stop_dist", stop_dist_);
  node->get_parameter(name + ".slow_dist", slow_dist_);
  node->get_parameter(name + ".lookahead_box", lookahead_box_);

  // El radio del robot no es del plugin: lo da la geometría común del sistema.
  robot_radius_ = get_robot_geometry().radius;

  RCLCPP_INFO(
    node->get_logger(), "[%s] SafeCarrotController: frena desde %.2f m, se para a %.2f m "
    "(radio del robot %.2f m)", name.c_str(), slow_dist_, stop_dist_, robot_radius_);
}

double SafeCarrotController::speed_factor(double dist, double stop_dist, double slow_dist)
{
  if (dist <= stop_dist) {return 0.0;}
  if (dist >= slow_dist) {return 1.0;}
  return (dist - stop_dist) / (slow_dist - stop_dist);
}

double SafeCarrotController::min_obstacle_distance(easynav::NavState & nav_state) const
{
  // Todas las percepciones de puntos del NavState (aquí, el láser "laser1").
  const auto & perceptions = nav_state.get_by_type<easynav::PointPerception>();
  if (perceptions.empty()) {
    return std::numeric_limits<double>::infinity();
  }
  // La vista fusiona los sensores en el frame del robot (base_link) y filtra
  // una caja: de 0 a lookahead_box + radio por delante, y el ancho del robot.
  // ERROR TÍPICO: filtrar en el frame del sensor; el láser puede estar girado
  // o desplazado respecto a base_link y la caja quedaría mal colocada.
  const auto & robot_frame = easynav::RTTFBuffer::getInstance()->get_tf_info().robot_frame;
  auto view = easynav::PointPerceptionsOpsView(perceptions);
  view.fuse(robot_frame).filter(
    {0.0, -robot_radius_, 0.02},
    {lookahead_box_ + robot_radius_, robot_radius_, 2.0});

  double min_dist = std::numeric_limits<double>::infinity();
  for (const auto & p : view.as_points().points) {
    if (!std::isfinite(p.x) || !std::isfinite(p.y)) {continue;}
    // Distancia al borde (aprox.) del robot, no a su centro.
    min_dist = std::min(min_dist, static_cast<double>(p.x) - robot_radius_);
  }
  return min_dist;
}

void SafeCarrotController::update_rt(easynav::NavState & nav_state)
{
  // 1. La zanahoria calcula su mando y lo deja en "cmd_vel".
  CarrotController::update_rt(nav_state);
  if (!nav_state.has("cmd_vel")) {
    return;
  }

  // 2. Lo limitamos. Solo la velocidad LINEAL hacia delante: girar sin avanzar
  // no acerca el robot al obstáculo, y así puede encarar otra dirección.
  const double dist = min_obstacle_distance(nav_state);
  const double factor = speed_factor(dist, stop_dist_, slow_dist_);
  auto cmd = nav_state.get<geometry_msgs::msg::TwistStamped>("cmd_vel");
  if (cmd.twist.linear.x > 0.0) {
    cmd.twist.linear.x *= factor;
  }
  nav_state.set("cmd_vel", cmd);
  nav_state.set("safe_carrot.obstacle_dist", dist);

  // Log solo al entrar o salir de la zona de frenado: en el ciclo de tiempo
  // real (30 Hz) un log por ciclo saturaría la consola.
  const bool slowing = factor < 1.0;
  if (slowing != was_slowing_) {
    was_slowing_ = slowing;
    if (slowing) {
      RCLCPP_INFO(
        get_node()->get_logger(), "Obstáculo a %.2f m: velocidad al %.0f %%", dist,
        100.0 * factor);
    } else {
      RCLCPP_INFO(get_node()->get_logger(), "Vía libre: velocidad normal");
    }
  }
}

}  // namespace m3_4_ej4_safe_carrot_cpp

#include "pluginlib/class_list_macros.hpp"
PLUGINLIB_EXPORT_CLASS(
  m3_4_ej4_safe_carrot_cpp::SafeCarrotController, easynav::ControllerMethodBase)
