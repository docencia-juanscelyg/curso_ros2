// Servidor de la acción /goto para turtlesim (reto del módulo 1.6, C++).
//
// Qué hace
//   Ofrece /goto (curso_interfaces/action/GoTo): lleva la tortuga turtle1 hasta el
//   punto (x, y) con un controlador proporcional.
//   - Lee la pose de /turtle1/pose (turtlesim_msgs/msg/Pose).
//   - Publica velocidades en /turtle1/cmd_vel (geometry_msgs/msg/Twist) a 10 Hz.
//   - Feedback: distancia restante. Resultado: éxito y distancia final.
//   - Rechaza objetivos fuera del área de turtlesim; aborta si no recibe la pose o
//     si tarda más de 60 s; se puede cancelar (la tortuga se detiene).
//
// Controlador proporcional
//   error_angular = ángulo hacia el objetivo - orientación (normalizado a [-pi, pi])
//   w = K_ANG * error_angular;  v = K_LIN * distancia (solo si |error_angular| < 0.5)
//
// Conceptos de ROS 2 que demuestra
//   - Acción que combina suscriptor (pose) y publicador (cmd_vel).
//   - Ejecución en un hilo propio + mutex: el executor sigue recibiendo la pose.
//
// Cómo compilarlo y ejecutarlo
//   ros2 run turtlesim turtlesim_node                     (terminal 1)
//   ros2 run m1_6_ej3_goto_cpp goto_server                (terminal 2)
//   ros2 action send_goal --feedback /goto curso_interfaces/action/GoTo "{x: 2.0, y: 8.0}"
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html

#include <algorithm>
#include <chrono>
#include <cmath>
#include <limits>
#include <memory>
#include <mutex>
#include <optional>
#include <thread>

#include "curso_interfaces/action/go_to.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"
#include "turtlesim_msgs/msg/pose.hpp"

// Ganancias y límites del controlador (mismos valores en Python).
constexpr double K_LIN = 1.5;
constexpr double K_ANG = 6.0;
constexpr double MAX_LIN = 2.0;
constexpr double MAX_ANG = 3.0;
constexpr double ANGLE_GATE = 0.5;
constexpr double TOLERANCE = 0.1;
constexpr double PERIOD = 0.1;
constexpr double TIMEOUT = 60.0;
constexpr double AREA_MIN = 0.0;
constexpr double AREA_MAX = 11.08;

class GoToServer : public rclcpp::Node
{
public:
  using GoTo = curso_interfaces::action::GoTo;
  using GoalHandle = rclcpp_action::ServerGoalHandle<GoTo>;
  using Pose = turtlesim_msgs::msg::Pose;
  using Twist = geometry_msgs::msg::Twist;

  GoToServer()
  : Node("goto_server")
  {
    pose_sub_ = this->create_subscription<Pose>(
      "/turtle1/pose", 10, [this](const Pose & msg) {
        std::lock_guard<std::mutex> lock(mutex_);
        pose_ = msg;
      });
    cmd_pub_ = this->create_publisher<Twist>("/turtle1/cmd_vel", 10);
    server_ = rclcpp_action::create_server<GoTo>(
      this, "/goto",
      [this](const rclcpp_action::GoalUUID &, std::shared_ptr<const GoTo::Goal> goal) {
        const bool inside = goal->x >= AREA_MIN && goal->x <= AREA_MAX &&
        goal->y >= AREA_MIN && goal->y <= AREA_MAX;
        if (!inside) {
          RCLCPP_WARN(
            this->get_logger(), "Objetivo (%.2f, %.2f) rechazado: fuera de [0, 11.08]",
            goal->x, goal->y);
          return rclcpp_action::GoalResponse::REJECT;
        }
        return rclcpp_action::GoalResponse::ACCEPT_AND_EXECUTE;
      },
      [](const std::shared_ptr<GoalHandle>) {return rclcpp_action::CancelResponse::ACCEPT;},
      [this](const std::shared_ptr<GoalHandle> goal_handle) {
        std::thread{[this, goal_handle]() {this->execute(goal_handle);}}.detach();
      });
    RCLCPP_INFO(this->get_logger(), "Acción /goto lista.");
  }

private:
  void stop() {cmd_pub_->publish(Twist());}

  void execute(const std::shared_ptr<GoalHandle> goal_handle)
  {
    const double gx = goal_handle->get_goal()->x;
    const double gy = goal_handle->get_goal()->y;
    RCLCPP_INFO(this->get_logger(), "Yendo a (%.2f, %.2f)", gx, gy);
    auto feedback = std::make_shared<GoTo::Feedback>();
    auto result = std::make_shared<GoTo::Result>();
    const auto start = std::chrono::steady_clock::now();
    auto elapsed = [&start]() {
        return std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
      };
    double dist = std::numeric_limits<double>::infinity();
    const auto period = std::chrono::duration<double>(PERIOD);

    while (rclcpp::ok()) {
      std::optional<Pose> pose;
      {
        std::lock_guard<std::mutex> lock(mutex_);
        pose = pose_;
      }
      if (!pose) {
        if (elapsed() > 2.0) {
          RCLCPP_ERROR(
            this->get_logger(), "No llega la pose de /turtle1/pose: ¿turtlesim activo?");
          result->success = false;
          result->final_distance = -1.0f;
          goal_handle->abort(result);
          return;
        }
        std::this_thread::sleep_for(period);
        continue;
      }
      const double dx = gx - pose->x;
      const double dy = gy - pose->y;
      dist = std::hypot(dx, dy);
      result->final_distance = static_cast<float>(dist);
      if (goal_handle->is_canceling()) {
        stop();
        result->success = false;
        goal_handle->canceled(result);
        RCLCPP_INFO(this->get_logger(), "Cancelado a %.2f del objetivo", dist);
        return;
      }
      if (dist < TOLERANCE) {
        stop();
        result->success = true;
        goal_handle->succeed(result);
        RCLCPP_INFO(this->get_logger(), "Llegada a (%.2f, %.2f)", pose->x, pose->y);
        return;
      }
      if (elapsed() > TIMEOUT) {
        stop();
        result->success = false;
        goal_handle->abort(result);
        RCLCPP_ERROR(this->get_logger(), "Tiempo agotado");
        return;
      }
      // --- Ley de control proporcional ---------------------------------------
      double angle_error = std::atan2(dy, dx) - pose->theta;
      angle_error = std::atan2(std::sin(angle_error), std::cos(angle_error));
      Twist cmd;
      cmd.angular.z = std::clamp(K_ANG * angle_error, -MAX_ANG, MAX_ANG);
      if (std::abs(angle_error) < ANGLE_GATE) {
        cmd.linear.x = std::clamp(K_LIN * dist, -MAX_LIN, MAX_LIN);
      }
      cmd_pub_->publish(cmd);
      feedback->distance_remaining = static_cast<float>(dist);
      goal_handle->publish_feedback(feedback);
      std::this_thread::sleep_for(period);
    }
  }

  rclcpp::Subscription<Pose>::SharedPtr pose_sub_;
  rclcpp::Publisher<Twist>::SharedPtr cmd_pub_;
  rclcpp_action::Server<GoTo>::SharedPtr server_;
  std::optional<Pose> pose_;
  std::mutex mutex_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<GoToServer>());
  rclcpp::shutdown();
  return 0;
}
