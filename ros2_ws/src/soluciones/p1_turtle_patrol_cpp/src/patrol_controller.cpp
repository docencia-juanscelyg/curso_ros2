// Controlador de patrulla de la tortuga (proyecto P1, versión C++).
//
// Qué hace
//   Calcula los vértices de un polígono regular (lados, radio y centro por
//   parámetros) y envía la tortuga de vértice en vértice con la acción "goto".
//   Ofrece el servicio "~/pause" (std_srvs/SetBool: true pausa y false reanuda)
//   y publica en "patrol_status" (curso_interfaces/msg/PatrolStatus) el estado.
//
// Conceptos de ROS 2 que demuestra
//   Integra la fase 1: parámetros, publicador con mensaje propio, servicio,
//   cliente de acciones asíncrono (objetivo, feedback, resultado y cancelación)
//   y nombres relativos/privados.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-up-to p1_turtle_patrol_cpp
//   source install/setup.bash
//   ros2 launch p1_turtle_patrol_cpp patrol.launch.py
//   ros2 service call /patrol_controller/pause std_srvs/srv/SetBool "{data: true}"
//
// Documentación oficial
//   - Cliente de acciones en C++:
//     https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html
//   - Parámetros: https://docs.ros.org/en/rolling/ROS-Framework/About-Parameters.html

#include <chrono>
#include <cmath>
#include <memory>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "curso_interfaces/action/go_to.hpp"
#include "curso_interfaces/msg/patrol_status.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"
#include "std_srvs/srv/set_bool.hpp"

using namespace std::chrono_literals;

class PatrolController : public rclcpp::Node
{
public:
  using GoTo = curso_interfaces::action::GoTo;
  using GoalHandle = rclcpp_action::ClientGoalHandle<GoTo>;
  using PatrolStatus = curso_interfaces::msg::PatrolStatus;
  using SetBool = std_srvs::srv::SetBool;

  PatrolController()
  : Node("patrol_controller")
  {
    // --- Parámetros (mismos nombres y valores por defecto que en Python) ------
    int64_t sides = this->declare_parameter("num_sides", 4);
    const double radius = this->declare_parameter("radius", 3.0);
    const double cx = this->declare_parameter("center_x", 5.544);
    const double cy = this->declare_parameter("center_y", 5.544);
    laps_goal_ = this->declare_parameter("laps", 0);
    const double status_rate = this->declare_parameter("status_rate_hz", 2.0);

    if (sides < 3) {
      RCLCPP_WARN(this->get_logger(), "num_sides=%ld no es válido; se usa 3.", sides);
      sides = 3;
    }
    for (int64_t i = 0; i < sides; ++i) {
      const double a = 2.0 * M_PI * static_cast<double>(i) / static_cast<double>(sides);
      waypoints_.emplace_back(cx + radius * std::cos(a), cy + radius * std::sin(a));
    }

    // --- Interfaces de comunicación ------------------------------------------
    client_ = rclcpp_action::create_client<GoTo>(this, "goto");
    // "~/pause" es un nombre privado: se expande a /patrol_controller/pause.
    pause_srv_ = this->create_service<SetBool>(
      "~/pause",
      [this](const std::shared_ptr<SetBool::Request> request,
      std::shared_ptr<SetBool::Response> response) {
        this->pause_callback(request, response);
      });
    status_pub_ = this->create_publisher<PatrolStatus>("patrol_status", 10);
    // std::chrono::duration<double> admite periodos no enteros (0.5 s).
    status_timer_ = this->create_wall_timer(
      std::chrono::duration<double>(1.0 / status_rate), [this]() {this->publish_status();});

    // Arranque diferido sin bloquear el constructor (ver ERROR TÍPICO en Python).
    start_timer_ = this->create_wall_timer(500ms, [this]() {this->try_start();});

    std::ostringstream pts;
    for (const auto & [x, y] : waypoints_) {
      pts << (pts.tellp() > 0 ? ", " : "") << "(" << std::fixed;
      pts.precision(2);
      pts << x << ", " << y << ")";
    }
    RCLCPP_INFO(
      this->get_logger(), "Polígono de %zu vértices: %s", waypoints_.size(), pts.str().c_str());
  }

private:
  void try_start()
  {
    if (!client_->action_server_is_ready()) {
      // _THROTTLE: escribe como mucho una vez cada 5000 ms.
      RCLCPP_INFO_THROTTLE(
        this->get_logger(), *this->get_clock(), 5000, "Esperando al servidor de la acción goto...");
      return;
    }
    start_timer_->cancel();
    state_ = PatrolStatus::STATE_MOVING;
    send_current_goal();
  }

  void send_current_goal()
  {
    const auto [x, y] = waypoints_[current_];
    GoTo::Goal goal;
    goal.x = static_cast<float>(x);
    goal.y = static_cast<float>(y);
    RCLCPP_INFO(this->get_logger(), "Vértice %zu -> (%.2f, %.2f)", current_, x, y);

    // SendGoalOptions agrupa los tres callbacks del cliente. Todos se ejecutan
    // en el executor, así que no hace falta mutex: nunca corren a la vez.
    rclcpp_action::Client<GoTo>::SendGoalOptions options;
    options.goal_response_callback = [this](const GoalHandle::SharedPtr & goal_handle) {
        if (!goal_handle) {
          RCLCPP_ERROR(
            this->get_logger(), "El servidor rechazó el objetivo; se reintenta en 1 s.");
          retry_timer_ = this->create_wall_timer(
            1s, [this]() {
              retry_timer_->cancel();
              if (state_ == PatrolStatus::STATE_MOVING) {send_current_goal();}
            });
          return;
        }
        goal_handle_ = goal_handle;
      };
    options.feedback_callback =
      [this](GoalHandle::SharedPtr, const std::shared_ptr<const GoTo::Feedback> feedback) {
        distance_ = feedback->distance_remaining;
      };
    options.result_callback = [this](const GoalHandle::WrappedResult & result) {
        this->result_callback(result);
      };
    // async_send_goal NO bloquea: las respuestas llegan a los callbacks.
    client_->async_send_goal(goal, options);
  }

  void result_callback(const GoalHandle::WrappedResult & result)
  {
    goal_handle_.reset();
    if (result.code == rclcpp_action::ResultCode::CANCELED) {
      return;   // cancelado por una pausa: seguimos en el mismo vértice
    }
    if (result.code != rclcpp_action::ResultCode::SUCCEEDED || !result.result->success) {
      RCLCPP_WARN(this->get_logger(), "El objetivo no terminó con éxito; se repite.");
    } else {
      ++current_;
      if (current_ == waypoints_.size()) {
        current_ = 0;
        ++laps_done_;
        RCLCPP_INFO(this->get_logger(), "Vuelta %u completada.", laps_done_);
        if (laps_goal_ > 0 && laps_done_ >= laps_goal_) {
          state_ = PatrolStatus::STATE_FINISHED;
          RCLCPP_INFO(this->get_logger(), "Patrulla terminada.");
          return;
        }
      }
    }
    if (state_ == PatrolStatus::STATE_MOVING) {
      send_current_goal();
    }
  }

  void pause_callback(
    const std::shared_ptr<SetBool::Request> request, std::shared_ptr<SetBool::Response> response)
  {
    if (request->data) {
      if (state_ != PatrolStatus::STATE_MOVING) {
        response->success = false;
        response->message = "La patrulla no está en movimiento.";
        return;
      }
      state_ = PatrolStatus::STATE_PAUSED;
      if (goal_handle_) {
        client_->async_cancel_goal(goal_handle_);
      }
      response->success = true;
      response->message = "Patrulla en pausa en el vértice " + std::to_string(current_) + ".";
    } else {
      if (state_ != PatrolStatus::STATE_PAUSED) {
        response->success = false;
        response->message = "La patrulla no está en pausa.";
        return;
      }
      state_ = PatrolStatus::STATE_MOVING;
      send_current_goal();
      response->success = true;
      response->message = "Patrulla reanudada.";
    }
    RCLCPP_INFO(this->get_logger(), "%s", response->message.c_str());
  }

  void publish_status()
  {
    PatrolStatus msg;
    msg.stamp = this->get_clock()->now();
    msg.state = state_;
    msg.current_waypoint = static_cast<uint32_t>(current_);
    msg.total_waypoints = static_cast<uint32_t>(waypoints_.size());
    msg.laps_completed = laps_done_;
    msg.distance_to_waypoint = distance_;
    status_pub_->publish(msg);
  }

  std::vector<std::pair<double, double>> waypoints_;
  int64_t laps_goal_{0};
  uint8_t state_{PatrolStatus::STATE_IDLE};
  size_t current_{0};
  uint32_t laps_done_{0};
  float distance_{0.0f};

  rclcpp_action::Client<GoTo>::SharedPtr client_;
  GoalHandle::SharedPtr goal_handle_;
  rclcpp::Service<SetBool>::SharedPtr pause_srv_;
  rclcpp::Publisher<PatrolStatus>::SharedPtr status_pub_;
  rclcpp::TimerBase::SharedPtr status_timer_;
  rclcpp::TimerBase::SharedPtr start_timer_;
  rclcpp::TimerBase::SharedPtr retry_timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<PatrolController>());
  rclcpp::shutdown();
  return 0;
}
