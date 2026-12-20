// Cliente de la acción /countdown (solución del ejercicio 1 del módulo 1.6, C++).
//
// Qué hace
//   countdown_client <desde> [periodo]: envía el objetivo, escribe cada feedback y el
//   resultado final.
//
// Conceptos de ROS 2 que demuestra
//   - rclcpp_action::Client: async_send_goal con feedback y async_get_result.
//
// Cómo compilarlo y ejecutarlo
//   ros2 run m1_6_ej1_countdown_cpp countdown_server        (terminal 1)
//   ros2 run m1_6_ej1_countdown_cpp countdown_client 5 0.5  (terminal 2)
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html

#include <chrono>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"
#include "soluciones_interfaces/action/countdown.hpp"

using namespace std::chrono_literals;
using Countdown = soluciones_interfaces::action::Countdown;
using GoalHandle = rclcpp_action::ClientGoalHandle<Countdown>;

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  std::vector<std::string> args = rclcpp::remove_ros_arguments(argc, argv);
  int start = 5;
  double period = 1.0;
  try {
    if (args.size() > 1) {start = std::stoi(args[1]);}
    if (args.size() > 2) {period = std::stod(args[2]);}
  } catch (const std::exception &) {
    std::printf("Uso: countdown_client <desde> [periodo]\n");
    rclcpp::shutdown();
    return 1;
  }
  auto node = rclcpp::Node::make_shared("countdown_client");
  auto client = rclcpp_action::create_client<Countdown>(node, "/countdown");
  if (!client->wait_for_action_server(5s)) {
    RCLCPP_ERROR(node->get_logger(), "El servidor /countdown no está disponible");
    rclcpp::shutdown();
    return 1;
  }
  Countdown::Goal goal;
  goal.start_from = start;
  goal.period = static_cast<float>(period);
  rclcpp_action::Client<Countdown>::SendGoalOptions options;
  options.feedback_callback =
    [node](GoalHandle::SharedPtr, const std::shared_ptr<const Countdown::Feedback> fb) {
      RCLCPP_INFO(node->get_logger(), "Feedback: %d", fb->current_value);
    };
  auto goal_future = client->async_send_goal(goal, options);
  rclcpp::spin_until_future_complete(node, goal_future);
  auto goal_handle = goal_future.get();
  if (!goal_handle) {
    RCLCPP_WARN(node->get_logger(), "Objetivo RECHAZADO");
    rclcpp::shutdown();
    return 0;
  }
  auto result_future = client->async_get_result(goal_handle);
  rclcpp::spin_until_future_complete(node, result_future);
  auto wrapped = result_future.get();
  RCLCPP_INFO(
    node->get_logger(), "Resultado: completed=%s, last_value=%d",
    wrapped.result->completed ? "True" : "False", wrapped.result->last_value);
  rclcpp::shutdown();
  return 0;
}
