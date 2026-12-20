// Nodo filtro de seguridad (módulo 2.8, C++).
//
// Qué hace
//   Recibe órdenes en cmd_vel_in (TwistStamped) y el lidar en scan, y publica
//   en cmd_vel una versión segura: frena si hay un obstáculo delante. Sin datos
//   recientes del lidar publica velocidad cero. La velocidad angular no se toca.
//
// Conceptos de ROS 2 que demuestra
//   - Nodo fino que delega en una biblioteca sin ROS (safety_filter.cpp).
//   - QoS de sensores (rclcpp::SensorDataQoS) para el lidar.
//   - Comportamiento seguro por defecto ante la falta de datos.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m2_8_testing_cpp
//   source install/setup.bash
//   ros2 run m2_8_testing_cpp safety_filter_node
//   ros2 launch m2_8_testing_cpp safety_sim.launch.py   # con el robot simulado
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Testing.html

#include <cmath>
#include <limits>
#include <memory>
#include <numbers>
#include <optional>

#include "geometry_msgs/msg/twist_stamped.hpp"
#include "m2_8_testing_cpp/safety_filter.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

class SafetyFilterNode : public rclcpp::Node
{
public:
  SafetyFilterNode()
  : Node("safety_filter_node")
  {
    config_.stop_distance = this->declare_parameter<double>("stop_distance", 0.4);
    config_.slow_distance = this->declare_parameter<double>("slow_distance", 1.0);
    config_.sector_half_angle =
      this->declare_parameter<double>("sector_half_angle_deg", 30.0) * std::numbers::pi / 180.0;
    scan_timeout_ = this->declare_parameter<double>("scan_timeout", 0.5);

    // SensorDataQoS = best effort + profundidad 5: del lidar interesa el dato
    // más reciente. Un suscriptor best effort acepta publicadores reliable.
    scan_sub_ = this->create_subscription<sensor_msgs::msg::LaserScan>(
      "scan", rclcpp::SensorDataQoS(),
      [this](const sensor_msgs::msg::LaserScan & msg) {this->on_scan(msg);});
    cmd_sub_ = this->create_subscription<geometry_msgs::msg::TwistStamped>(
      "cmd_vel_in", 10,
      [this](const geometry_msgs::msg::TwistStamped & msg) {this->on_cmd(msg);});
    cmd_pub_ = this->create_publisher<geometry_msgs::msg::TwistStamped>("cmd_vel", 10);

    RCLCPP_INFO(
      this->get_logger(), "safety_filter_node: parada a %.2f m, frenado desde %.2f m",
      config_.stop_distance, config_.slow_distance);
  }

private:
  void on_scan(const sensor_msgs::msg::LaserScan & msg)
  {
    obstacle_distance_ = m2_8_testing_cpp::min_range_in_sector(
      msg.ranges, msg.angle_min, msg.angle_increment, msg.range_min, msg.range_max,
      config_.sector_half_angle);
    last_scan_time_ = this->now();
  }

  void on_cmd(const geometry_msgs::msg::TwistStamped & msg)
  {
    geometry_msgs::msg::TwistStamped out;
    out.header = msg.header;
    const auto now = this->now();
    // ERROR TÍPICO: dejar pasar la orden si no hay datos del lidar. Ante la
    // duda, un filtro de seguridad debe parar el robot.
    if (!last_scan_time_ || (now - *last_scan_time_).seconds() > scan_timeout_) {
      RCLCPP_WARN_THROTTLE(
        this->get_logger(), *this->get_clock(), 2000,
        "Sin datos recientes de scan: parada de seguridad");
      cmd_pub_->publish(out);
      return;
    }

    const double requested = msg.twist.linear.x;
    const double allowed =
      m2_8_testing_cpp::safe_linear_velocity(requested, obstacle_distance_, config_);
    if (allowed < requested) {
      RCLCPP_INFO_THROTTLE(
        this->get_logger(), *this->get_clock(), 1000,
        "Obstáculo a %.2f m: velocidad lineal %.2f -> %.2f m/s",
        obstacle_distance_, requested, allowed);
    }
    out.twist = msg.twist;
    out.twist.linear.x = allowed;
    cmd_pub_->publish(out);
  }

  m2_8_testing_cpp::SafetyConfig config_;
  double scan_timeout_{0.5};
  double obstacle_distance_{std::numeric_limits<double>::infinity()};
  std::optional<rclcpp::Time> last_scan_time_;
  rclcpp::Subscription<sensor_msgs::msg::LaserScan>::SharedPtr scan_sub_;
  rclcpp::Subscription<geometry_msgs::msg::TwistStamped>::SharedPtr cmd_sub_;
  rclcpp::Publisher<geometry_msgs::msg::TwistStamped>::SharedPtr cmd_pub_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<SafetyFilterNode>());
  rclcpp::shutdown();
  return 0;
}
