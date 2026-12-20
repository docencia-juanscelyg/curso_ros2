// Servidor de la acción GoTo para turtlesim (proyecto P1, versión C++).
//
// Qué hace
//   Ofrece la acción "goto" (curso_interfaces/action/GoTo). Al recibir un
//   objetivo (x, y) lleva la tortuga hasta él con un controlador proporcional:
//   lee la pose en "turtle1/pose" y publica velocidades en "turtle1/cmd_vel".
//   Envía como feedback la distancia restante y, si se cancela, detiene la tortuga.
//
// Conceptos de ROS 2 que demuestra
//   - Servidor de acciones con rclcpp_action: handle_goal, handle_cancel,
//     handle_accepted, feedback y resultado.
//   - Ejecución del objetivo en un hilo propio (std::thread) para no bloquear
//     el executor, que sigue recibiendo poses y peticiones de cancelación.
//   - Datos compartidos entre hilos protegidos con std::mutex / std::atomic.
//   - Parámetros y nombres relativos.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-up-to p1_turtle_patrol_cpp
//   source install/setup.bash
//   ros2 run turtlesim turtlesim_node            (terminal 1)
//   ros2 run p1_turtle_patrol_cpp goto_server    (terminal 2)
//   ros2 action send_goal --feedback /goto curso_interfaces/action/GoTo "{x: 8.0, y: 8.0}"
//
// Documentación oficial
//   - Servidor/cliente de acciones en C++:
//     https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html
//   - Acciones: https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Actions.html

#include <algorithm>
#include <atomic>
#include <cmath>
#include <functional>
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

// Lleva un ángulo a [-pi, pi] para girar siempre por el lado corto.
static double normalize_angle(double angle)
{
  return std::atan2(std::sin(angle), std::cos(angle));
}

class GoToServer : public rclcpp::Node
{
public:
  // Alias para no repetir tipos largos.
  using GoTo = curso_interfaces::action::GoTo;
  using GoalHandle = rclcpp_action::ServerGoalHandle<GoTo>;

  GoToServer()
  : Node("goto_server")
  {
    // --- Parámetros --------------------------------------------------------
    // declare_parameter devuelve el valor (por defecto o el del YAML).
    this->declare_parameter("linear_gain", 1.5);
    this->declare_parameter("angular_gain", 6.0);
    this->declare_parameter("max_linear_speed", 2.0);
    this->declare_parameter("tolerance", 0.1);
    this->declare_parameter("control_rate_hz", 20.0);

    // --- Publicador y suscriptor (nombres relativos) ------------------------
    cmd_pub_ = this->create_publisher<geometry_msgs::msg::Twist>("turtle1/cmd_vel", 10);
    pose_sub_ = this->create_subscription<turtlesim_msgs::msg::Pose>(
      "turtle1/pose", 10,
      [this](const turtlesim_msgs::msg::Pose & msg) {
        // El hilo del executor escribe la pose; el hilo de la acción la lee.
        std::lock_guard<std::mutex> lock(pose_mutex_);
        pose_ = msg;
      });

    // --- Servidor de la acción ----------------------------------------------
    // Tres callbacks, igual que en Python: decidir si se acepta el objetivo,
    // si se acepta la cancelación y qué hacer cuando el objetivo se acepta.
    // Usamos lambdas que llaman a métodos: más legibles que std::bind con
    // std::placeholders::_1, _2.
    action_server_ = rclcpp_action::create_server<GoTo>(
      this, "goto",
      [this](const rclcpp_action::GoalUUID & uuid, std::shared_ptr<const GoTo::Goal> goal) {
        return this->handle_goal(uuid, goal);
      },
      [this](const std::shared_ptr<GoalHandle> goal_handle) {
        return this->handle_cancel(goal_handle);
      },
      [this](const std::shared_ptr<GoalHandle> goal_handle) {
        this->handle_accepted(goal_handle);
      });

    RCLCPP_INFO(this->get_logger(), "Servidor de la acción goto listo.");
  }

private:
  rclcpp_action::GoalResponse handle_goal(
    const rclcpp_action::GoalUUID &, std::shared_ptr<const GoTo::Goal> goal)
  {
    const bool inside = goal->x >= 0.0 && goal->x <= 11.1 && goal->y >= 0.0 && goal->y <= 11.1;
    if (!inside) {
      RCLCPP_WARN(
        this->get_logger(),
        "Objetivo rechazado: (%.2f, %.2f) está fuera del mundo de turtlesim.", goal->x, goal->y);
      return rclcpp_action::GoalResponse::REJECT;
    }
    // exchange() pone busy_ a true y devuelve el valor anterior en una sola
    // operación atómica: si ya era true, otro objetivo está en curso.
    if (busy_.exchange(true)) {
      RCLCPP_WARN(this->get_logger(), "Objetivo rechazado: ya hay uno en curso.");
      return rclcpp_action::GoalResponse::REJECT;
    }
    return rclcpp_action::GoalResponse::ACCEPT_AND_EXECUTE;
  }

  rclcpp_action::CancelResponse handle_cancel(const std::shared_ptr<GoalHandle>)
  {
    RCLCPP_INFO(this->get_logger(), "Cancelación solicitada.");
    return rclcpp_action::CancelResponse::ACCEPT;
  }

  void handle_accepted(const std::shared_ptr<GoalHandle> goal_handle)
  {
    // handle_accepted se ejecuta DENTRO del executor: debe volver rápido.
    // Por eso lanzamos el bucle de control en un hilo aparte (patrón de los
    // ejemplos oficiales). detach(): el hilo termina solo al acabar el objetivo.
    // ERROR TÍPICO: llamar a execute() directamente aquí. El executor queda
    // bloqueado, no llegan poses ni cancelaciones y la tortuga no para.
    std::thread{[this, goal_handle]() {this->execute(goal_handle);}}.detach();
  }

  void stop()
  {
    cmd_pub_->publish(geometry_msgs::msg::Twist());
  }

  void execute(const std::shared_ptr<GoalHandle> goal_handle)
  {
    const auto goal = goal_handle->get_goal();
    RCLCPP_INFO(this->get_logger(), "Yendo a (%.2f, %.2f)", goal->x, goal->y);

    const double k_lin = this->get_parameter("linear_gain").as_double();
    const double k_ang = this->get_parameter("angular_gain").as_double();
    const double v_max = this->get_parameter("max_linear_speed").as_double();
    const double tolerance = this->get_parameter("tolerance").as_double();
    // rclcpp::Rate duerme lo necesario para mantener la frecuencia del bucle.
    rclcpp::Rate rate(this->get_parameter("control_rate_hz").as_double());

    auto feedback = std::make_shared<GoTo::Feedback>();
    auto result = std::make_shared<GoTo::Result>();
    double distance = std::numeric_limits<double>::infinity();

    while (rclcpp::ok()) {
      // 1) ¿Cancelado? Paramos y devolvemos el resultado.
      if (goal_handle->is_canceling()) {
        stop();
        result->success = false;
        result->final_distance = static_cast<float>(distance);
        goal_handle->canceled(result);
        busy_ = false;
        RCLCPP_INFO(this->get_logger(), "Objetivo cancelado.");
        return;
      }

      std::optional<turtlesim_msgs::msg::Pose> pose;
      {
        std::lock_guard<std::mutex> lock(pose_mutex_);
        pose = pose_;
      }
      if (!pose) {
        rate.sleep();   // aún no hay pose: ¿está turtlesim en marcha?
        continue;
      }

      // 2) Errores de posición y orientación.
      const double dx = goal->x - pose->x;
      const double dy = goal->y - pose->y;
      distance = std::hypot(dx, dy);
      const double heading_error = normalize_angle(std::atan2(dy, dx) - pose->theta);

      // 3) ¿Hemos llegado?
      if (distance < tolerance) {
        break;
      }

      // 4) Controlador proporcional: si hay que girar mucho, gira en el sitio.
      geometry_msgs::msg::Twist cmd;
      cmd.angular.z = k_ang * heading_error;
      if (std::abs(heading_error) < 0.5) {
        cmd.linear.x = std::min(k_lin * distance, v_max);
      }
      cmd_pub_->publish(cmd);

      // 5) Feedback.
      feedback->distance_remaining = static_cast<float>(distance);
      goal_handle->publish_feedback(feedback);

      rate.sleep();
    }

    if (rclcpp::ok()) {
      stop();
      result->success = true;
      result->final_distance = static_cast<float>(distance);
      goal_handle->succeed(result);
      RCLCPP_INFO(this->get_logger(), "Objetivo alcanzado (error %.3f).", distance);
    }
    busy_ = false;
  }

  rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr cmd_pub_;
  rclcpp::Subscription<turtlesim_msgs::msg::Pose>::SharedPtr pose_sub_;
  rclcpp_action::Server<GoTo>::SharedPtr action_server_;
  // std::optional: "puede que todavía no haya pose". Más claro que un flag aparte.
  std::optional<turtlesim_msgs::msg::Pose> pose_;
  std::mutex pose_mutex_;
  std::atomic<bool> busy_{false};
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // Executor de un hilo: suficiente, porque el trabajo largo va en su propio hilo.
  rclcpp::spin(std::make_shared<GoToServer>());
  rclcpp::shutdown();
  return 0;
}
