// Tortuga perseguidora con tf2 (solución del módulo 2.1, ejercicio 2, C++).
//
// Qué hace
//   Crea el nodo "turtle_chaser": pide a turtlesim (/spawn) la tortuga
//   perseguidora (chaser, turtle2 por defecto) y, diez veces por segundo,
//   consulta a tf2 dónde está target_frame visto desde chaser. Con ese vector
//   calcula una velocidad proporcional y la publica en /<chaser>/cmd_vel.
//
// Parámetros (idénticos a la versión Python)
//   target_frame (turtle1), chaser (turtle2), linear_gain (0.5), angular_gain (4.0).
//
// Cómo ejecutarlo
//   ros2 launch m2_1_ej2_turtle_chaser_cpp turtle_chase.launch.py
//   ros2 run turtlesim turtle_teleop_key                (en otra terminal)
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Listener-Cpp.html

#include <chrono>
#include <cmath>
#include <memory>
#include <string>

#include "geometry_msgs/msg/twist.hpp"
#include "rclcpp/rclcpp.hpp"
#include "tf2/exceptions.hpp"
#include "tf2_ros/buffer.hpp"
#include "tf2_ros/transform_listener.hpp"
#include "turtlesim_msgs/srv/spawn.hpp"

using namespace std::chrono_literals;

class TurtleChaser : public rclcpp::Node
{
public:
  TurtleChaser()
  : Node("turtle_chaser")
  {
    target_frame_ = this->declare_parameter<std::string>("target_frame", "turtle1");
    chaser_ = this->declare_parameter<std::string>("chaser", "turtle2");
    linear_gain_ = this->declare_parameter<double>("linear_gain", 0.5);
    angular_gain_ = this->declare_parameter<double>("angular_gain", 4.0);

    tf_buffer_ = std::make_unique<tf2_ros::Buffer>(this->get_clock());
    tf_listener_ = std::make_shared<tf2_ros::TransformListener>(*tf_buffer_);

    spawn_client_ = this->create_client<turtlesim_msgs::srv::Spawn>("/spawn");
    publisher_ = this->create_publisher<geometry_msgs::msg::Twist>("/" + chaser_ + "/cmd_vel", 10);
    timer_ = this->create_wall_timer(100ms, [this]() {this->on_timer();});
    RCLCPP_INFO(
      this->get_logger(), "%s perseguirá a %s", chaser_.c_str(), target_frame_.c_str());
  }

private:
  void on_timer()
  {
    // --- Fase 1: conseguir la tortuga perseguidora (sin bloquear) ---------------
    // ERROR TÍPICO: esperar la respuesta con spin_until_future_complete dentro
    // de un callback: el executor ya está girando y el nodo se bloquea.
    if (!spawned_) {
      if (!spawn_requested_ && spawn_client_->service_is_ready()) {
        auto request = std::make_shared<turtlesim_msgs::srv::Spawn::Request>();
        request->x = 4.0F;
        request->y = 2.0F;
        request->theta = 0.0F;
        request->name = chaser_;
        spawn_requested_ = true;
        // La respuesta llega a esta lambda cuando turtlesim contesta. Si la
        // tortuga ya existía, turtlesim responde con el nombre vacío.
        spawn_client_->async_send_request(
          request,
          [this](rclcpp::Client<turtlesim_msgs::srv::Spawn>::SharedFuture future) {
            if (!future.get()->name.empty()) {
              RCLCPP_INFO(this->get_logger(), "Tortuga %s creada", chaser_.c_str());
            } else {
              RCLCPP_INFO(
                this->get_logger(), "Uso la tortuga %s ya existente", chaser_.c_str());
            }
            spawned_ = true;
          });
      }
      return;
    }

    // --- Fase 2: perseguir ---------------------------------------------------------
    // lookupTransform(DESTINO=chaser, ORIGEN=target): la traslación es la
    // posición del objetivo en los ejes de la perseguidora.
    geometry_msgs::msg::TransformStamped t;
    try {
      t = tf_buffer_->lookupTransform(chaser_, target_frame_, tf2::TimePointZero);
    } catch (const tf2::TransformException & ex) {
      RCLCPP_INFO_THROTTLE(
        this->get_logger(), *this->get_clock(), 2000, "Esperando la TF %s -> %s: %s",
        chaser_.c_str(), target_frame_.c_str(), ex.what());
      return;
    }

    const double dx = t.transform.translation.x;
    const double dy = t.transform.translation.y;
    const double distance = std::hypot(dx, dy);
    geometry_msgs::msg::Twist cmd;
    if (distance > 0.2) {
      cmd.angular.z = angular_gain_ * std::atan2(dy, dx);
      cmd.linear.x = linear_gain_ * distance;
    }
    publisher_->publish(cmd);
    RCLCPP_INFO_THROTTLE(
      this->get_logger(), *this->get_clock(), 2000, "Distancia a %s: %.2f m",
      target_frame_.c_str(), distance);
  }

  std::string target_frame_;
  std::string chaser_;
  double linear_gain_;
  double angular_gain_;
  bool spawn_requested_{false};
  bool spawned_{false};
  std::unique_ptr<tf2_ros::Buffer> tf_buffer_;
  std::shared_ptr<tf2_ros::TransformListener> tf_listener_;
  rclcpp::Client<turtlesim_msgs::srv::Spawn>::SharedPtr spawn_client_;
  rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<TurtleChaser>());
  rclcpp::shutdown();
  return 0;
}
