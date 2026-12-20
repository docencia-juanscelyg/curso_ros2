// Cliente de la acción /charge_battery (módulo 1.6, versión C++).
//
// Qué hace
//   Envía un objetivo de carga (primer argumento, 80 por defecto), escribe el
//   feedback a medida que llega y, al final, el resultado. Si se pasa un segundo
//   argumento N, CANCELA el objetivo al cabo de N segundos.
//     ros2 run m1_6_actions_cpp charge_client          (carga hasta el 80 %)
//     ros2 run m1_6_actions_cpp charge_client 90 3     (cancela a los 3 s)
//
// Conceptos de ROS 2 que demuestra
//   - rclcpp_action::Client: wait_for_action_server, async_send_goal con callback de
//     feedback, async_get_result y async_cancel_goal.
//   - Futures y rclcpp::spin_until_future_complete con timeout.
//
// Cómo compilarlo y ejecutarlo
//   ros2 run m1_6_actions_cpp battery_charger        (terminal 1)
//   ros2 run m1_6_actions_cpp charge_client 60       (terminal 2)
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html

#include <chrono>
#include <cstdio>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "curso_interfaces/action/charge_battery.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"

using namespace std::chrono_literals;
using ChargeBattery = curso_interfaces::action::ChargeBattery;
using GoalHandle = rclcpp_action::ClientGoalHandle<ChargeBattery>;

// Traducción del código de resultado a texto (igual que en Python).
static const char * result_code_name(rclcpp_action::ResultCode code)
{
  switch (code) {
    case rclcpp_action::ResultCode::SUCCEEDED: return "SUCCEEDED";
    case rclcpp_action::ResultCode::CANCELED: return "CANCELED";
    case rclcpp_action::ResultCode::ABORTED: return "ABORTED";
    default: return "UNKNOWN";
  }
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // --- Argumentos ---------------------------------------------------------------
  std::vector<std::string> args = rclcpp::remove_ros_arguments(argc, argv);
  double target = 80.0;
  std::optional<double> cancel_after;
  try {
    if (args.size() > 1) {target = std::stod(args[1]);}
    if (args.size() > 2) {cancel_after = std::stod(args[2]);}
  } catch (const std::exception &) {
    std::printf("Uso: charge_client [objetivo_%%] [cancelar_tras_segundos]\n");
    rclcpp::shutdown();
    return 1;
  }

  auto node = rclcpp::Node::make_shared("charge_client");
  auto client = rclcpp_action::create_client<ChargeBattery>(node, "/charge_battery");
  if (!client->wait_for_action_server(5s)) {
    RCLCPP_ERROR(node->get_logger(), "El servidor /charge_battery no está disponible");
    rclcpp::shutdown();
    return 1;
  }

  // --- Fase 1: enviar el objetivo --------------------------------------------
  ChargeBattery::Goal goal;
  goal.target_percentage = static_cast<float>(target);
  rclcpp_action::Client<ChargeBattery>::SendGoalOptions options;
  // Callback de feedback: se ejecuta cada vez que el servidor publica progreso.
  options.feedback_callback =
    [node](GoalHandle::SharedPtr, const std::shared_ptr<const ChargeBattery::Feedback> fb) {
      RCLCPP_INFO(node->get_logger(), "Feedback: %.1f %%", fb->current_percentage);
    };
  RCLCPP_INFO(node->get_logger(), "Enviando objetivo: %.1f %%", target);
  auto goal_future = client->async_send_goal(goal, options);
  rclcpp::spin_until_future_complete(node, goal_future);
  GoalHandle::SharedPtr goal_handle = goal_future.get();
  // Si el servidor rechaza el objetivo, el goal handle es nullptr.
  if (!goal_handle) {
    RCLCPP_WARN(node->get_logger(), "Objetivo RECHAZADO por el servidor");
    rclcpp::shutdown();
    return 0;
  }
  RCLCPP_INFO(node->get_logger(), "Objetivo aceptado");

  // --- Fase 2: esperar el resultado (y cancelar si se pidió) ------------------
  auto result_future = client->async_get_result(goal_handle);
  if (cancel_after) {
    auto timeout = std::chrono::duration<double>(*cancel_after);
    if (rclcpp::spin_until_future_complete(node, result_future, timeout) ==
      rclcpp::FutureReturnCode::TIMEOUT)
    {
      RCLCPP_INFO(node->get_logger(), "Cancelando tras %.1f s...", *cancel_after);
      auto cancel_future = client->async_cancel_goal(goal_handle);
      rclcpp::spin_until_future_complete(node, cancel_future);
    }
  }
  // El resultado llega también tras una cancelación (con código CANCELED).
  rclcpp::spin_until_future_complete(node, result_future);

  // --- Fase 3: resultado -------------------------------------------------------
  auto wrapped = result_future.get();
  RCLCPP_INFO(
    node->get_logger(), "Resultado [%s]: %.1f %% en %.1f s", result_code_name(wrapped.code),
    wrapped.result->final_percentage, wrapped.result->elapsed_seconds);
  rclcpp::shutdown();
  return 0;
}
