// qos_utils.hpp — Construye un perfil de QoS a partir de parámetros (módulo 2.4, C++).
//
// Lo usan qos_talker y qos_listener: así los dos extremos se configuran igual
// desde la línea de órdenes, por ejemplo:
//   ros2 run m2_4_qos_cpp qos_talker --ros-args -p reliability:=best_effort
//
// Parámetros que declara en el nodo:
//   reliability: reliable | best_effort
//   durability:  volatile | transient_local
//   history:     keep_last | keep_all
//   depth:       entero >= 1 (solo cuenta con keep_last)
//   deadline_ms: plazo máximo entre mensajes en ms (0 = sin plazo)
//
// Documentación oficial:
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html

#pragma once

#include <chrono>
#include <cstdint>
#include <stdexcept>
#include <string>

#include "rclcpp/rclcpp.hpp"

namespace m2_4_qos_cpp
{

// Declara los parámetros de QoS en el nodo y devuelve el perfil.
// Es una función libre (no una clase base) para que talker y listener la usen
// igual que en Python, donde es una función del módulo qos_utils.
inline rclcpp::QoS qos_from_parameters(rclcpp::Node & node)
{
  const auto rel = node.declare_parameter<std::string>("reliability", "reliable");
  const auto dur = node.declare_parameter<std::string>("durability", "volatile");
  const auto hist = node.declare_parameter<std::string>("history", "keep_last");
  const auto depth = node.declare_parameter<int64_t>("depth", 10);
  const auto deadline_ms = node.declare_parameter<int64_t>("deadline_ms", 0);

  // Validamos antes de usar: un error claro al arrancar es mejor que un
  // comportamiento extraño en mitad de la ejecución.
  if (depth < 1) {
    throw std::invalid_argument("depth debe ser >= 1");
  }
  // rclcpp::QoS exige una política de historial en el constructor:
  // KeepLast(depth) o KeepAll().
  rclcpp::QoS qos = (hist == "keep_all") ?
    rclcpp::QoS(rclcpp::KeepAll()) :
    rclcpp::QoS(rclcpp::KeepLast(static_cast<size_t>(depth)));
  if (hist != "keep_last" && hist != "keep_all") {
    throw std::invalid_argument("history='" + hist + "' no es válido; usa keep_last o keep_all");
  }

  if (rel == "reliable") {
    qos.reliable();
  } else if (rel == "best_effort") {
    qos.best_effort();
  } else {
    throw std::invalid_argument(
            "reliability='" + rel + "' no es válido; usa reliable o best_effort");
  }

  if (dur == "volatile") {
    qos.durability_volatile();
  } else if (dur == "transient_local") {
    qos.transient_local();
  } else {
    throw std::invalid_argument(
            "durability='" + dur + "' no es válido; usa volatile o transient_local");
  }
  // Deadline: el publicador promete publicar al menos cada deadline_ms y el
  // suscriptor exige recibir al menos cada deadline_ms. 0 = "infinito".
  if (deadline_ms > 0) {
    qos.deadline(std::chrono::milliseconds(deadline_ms));
  }
  return qos;
}

// Texto corto con las políticas principales, p. ej. "RELIABLE, VOLATILE, KEEP_LAST(10)".
// Usa los mismos nombres que los enum de rclpy para que la salida sea idéntica.
inline std::string describe(const rclcpp::QoS & qos)
{
  const auto & p = qos.get_rmw_qos_profile();
  std::string text =
    (p.reliability == RMW_QOS_POLICY_RELIABILITY_BEST_EFFORT) ? "BEST_EFFORT" : "RELIABLE";
  text += (p.durability == RMW_QOS_POLICY_DURABILITY_TRANSIENT_LOCAL) ?
    ", TRANSIENT_LOCAL" : ", VOLATILE";
  if (p.history == RMW_QOS_POLICY_HISTORY_KEEP_ALL) {
    text += ", KEEP_ALL";
  } else {
    text += ", KEEP_LAST(" + std::to_string(p.depth) + ")";
  }
  // Un deadline de 0 significa "sin plazo" (es el valor por defecto).
  const uint64_t deadline_ns = p.deadline.sec * 1000000000ULL + p.deadline.nsec;
  if (deadline_ns > 0) {
    text += ", DEADLINE(" + std::to_string(deadline_ns / 1000000ULL) + " ms)";
  }
  return text;
}

// Nombre corto de una política (p. ej. "RELIABILITY"). rclcpp devuelve
// "RELIABILITY_QOS_POLICY"; quitamos el sufijo para que el texto coincida con el
// de rclpy (rclpy.qos.qos_policy_name_from_kind) y la salida de los dos lenguajes
// sea la misma.
inline std::string policy_name(rmw_qos_policy_kind_t kind)
{
  std::string name = rclcpp::qos_policy_name_from_kind(kind);
  const std::string suffix = "_QOS_POLICY";
  if (name.size() > suffix.size() && name.ends_with(suffix)) {
    name.erase(name.size() - suffix.size());
  }
  return name;
}

}  // namespace m2_4_qos_cpp
