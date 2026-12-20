// Servidor de la acción /countdown (solución del ejercicio 1 del módulo 1.6, C++).
//
// Qué hace
//   Ofrece /countdown (soluciones_interfaces/action/Countdown): cuenta hacia atrás desde
//   start_from hasta 0, enviando un feedback cada period segundos. Rechaza
//   start_from <= 0; si period <= 0, usa 1 s. Se puede cancelar.
//
// Conceptos de ROS 2 que demuestra
//   - Servidor de acción con validación, feedback, cancelación y ejecución en un hilo.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-up-to m1_6_ej1_countdown_cpp
//   source install/setup.bash
//   ros2 run m1_6_ej1_countdown_cpp countdown_server
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html

#include <chrono>
#include <memory>
#include <thread>

#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"
#include "soluciones_interfaces/action/countdown.hpp"

class CountdownServer : public rclcpp::Node
{
public:
  using Countdown = soluciones_interfaces::action::Countdown;
  using GoalHandle = rclcpp_action::ServerGoalHandle<Countdown>;

  CountdownServer()
  : Node("countdown_server")
  {
    server_ = rclcpp_action::create_server<Countdown>(
      this, "/countdown",
      [this](const rclcpp_action::GoalUUID &, std::shared_ptr<const Countdown::Goal> goal) {
        if (goal->start_from <= 0) {
          RCLCPP_WARN(
            this->get_logger(), "Objetivo rechazado: start_from=%d <= 0", goal->start_from);
          return rclcpp_action::GoalResponse::REJECT;
        }
        return rclcpp_action::GoalResponse::ACCEPT_AND_EXECUTE;
      },
      [](const std::shared_ptr<GoalHandle>) {
        return rclcpp_action::CancelResponse::ACCEPT;
      },
      [this](const std::shared_ptr<GoalHandle> goal_handle) {
        // La ejecución va en un hilo propio para no bloquear el executor.
        std::thread{[this, goal_handle]() {this->execute(goal_handle);}}.detach();
      });
    RCLCPP_INFO(this->get_logger(), "Acción /countdown lista.");
  }

private:
  void execute(const std::shared_ptr<GoalHandle> goal_handle)
  {
    const auto goal = goal_handle->get_goal();
    const double period = goal->period > 0.0f ? goal->period : 1.0;
    RCLCPP_INFO(
      this->get_logger(), "Cuenta atrás desde %d (cada %.1f s)", goal->start_from, period);
    auto feedback = std::make_shared<Countdown::Feedback>();
    auto result = std::make_shared<Countdown::Result>();
    int value = goal->start_from;
    while (rclcpp::ok()) {
      if (goal_handle->is_canceling()) {
        result->completed = false;
        result->last_value = value;
        goal_handle->canceled(result);
        RCLCPP_INFO(this->get_logger(), "Cuenta atrás cancelada en %d", value);
        return;
      }
      feedback->current_value = value;
      goal_handle->publish_feedback(feedback);
      RCLCPP_INFO(this->get_logger(), "%d...", value);
      if (value == 0) {
        result->completed = true;
        result->last_value = value;
        goal_handle->succeed(result);
        return;
      }
      std::this_thread::sleep_for(std::chrono::duration<double>(period));
      --value;
    }
  }

  rclcpp_action::Server<Countdown>::SharedPtr server_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<CountdownServer>());
  rclcpp::shutdown();
  return 0;
}
