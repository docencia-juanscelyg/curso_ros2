// Hace girar las ruedas de curso_robot publicando /joint_states (módulo 2.2, C++).
//
// Qué hace
//   Crea el nodo "wheel_spinner". A rate_hz veces por segundo integra las
//   velocidades left_speed y right_speed (rad/s) y publica el ángulo de
//   left_wheel_joint y right_wheel_joint en /joint_states
//   (sensor_msgs/msg/JointState). robot_state_publisher combina esos ángulos con
//   el URDF y publica en /tf la posición de cada rueda: en RViz se ven girar.
//
// Parámetros (idénticos a la versión Python)
//   left_speed (2.0 rad/s), right_speed (1.0 rad/s), rate_hz (30.0).
//
// Conceptos de ROS 2 que demuestra
//   - sensor_msgs::msg::JointState: vectores paralelos name/position/velocity/effort.
//   - Relación entre /joint_states, el URDF y robot_state_publisher.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-up-to m2_2_urdf_xacro_cpp
//   source install/setup.bash
//   ros2 launch m2_2_urdf_xacro_cpp spin_wheels.launch.py
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Using-URDF-with-Robot-State-Publisher-cpp.html

#include <chrono>
#include <cmath>
#include <memory>
#include <string>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/joint_state.hpp"

class WheelSpinner : public rclcpp::Node
{
public:
  WheelSpinner()
  : Node("wheel_spinner")
  {
    speeds_ = {
      this->declare_parameter<double>("left_speed", 2.0),
      this->declare_parameter<double>("right_speed", 1.0)};
    const double rate_hz = this->declare_parameter<double>("rate_hz", 30.0);
    last_time_ = this->now();

    publisher_ = this->create_publisher<sensor_msgs::msg::JointState>("joint_states", 10);

    // Lambda en lugar de std::bind: más legible y sin placeholders.
    const auto period = std::chrono::duration<double>(1.0 / rate_hz);
    timer_ = this->create_wall_timer(
      std::chrono::duration_cast<std::chrono::nanoseconds>(period),
      [this]() {this->on_timer();});
    RCLCPP_INFO(
      this->get_logger(),
      "wheel_spinner: rueda izquierda a %.2f rad/s, derecha a %.2f rad/s (%.1f Hz)",
      speeds_[0], speeds_[1], rate_hz);
  }

private:
  void on_timer()
  {
    const rclcpp::Time now = this->now();
    const double dt = (now - last_time_).seconds();
    last_time_ = now;

    for (size_t i = 0; i < positions_.size(); ++i) {
      // Ángulo acumulado, normalizado a [-pi, pi] para que sea legible.
      const double angle = positions_[i] + speeds_[i] * dt;
      positions_[i] = std::atan2(std::sin(angle), std::cos(angle));
    }

    sensor_msgs::msg::JointState msg;
    msg.header.stamp = now;
    // ERROR TÍPICO: un nombre de joint que no existe en el URDF.
    // robot_state_publisher lo ignora en silencio y la rueda no se mueve.
    msg.name = {"left_wheel_joint", "right_wheel_joint"};
    msg.position = positions_;
    msg.velocity = speeds_;
    publisher_->publish(msg);
  }

  std::vector<double> speeds_;
  std::vector<double> positions_{0.0, 0.0};
  rclcpp::Time last_time_;
  rclcpp::Publisher<sensor_msgs::msg::JointState>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::Node::SharedPtr node = std::make_shared<WheelSpinner>();
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
