// Sensor de temperatura simulado (solución del ejercicio 3 del módulo 1.3, C++).
//
// Qué hace
//   Publica sensor_msgs/msg/Temperature en /temperature a 2 Hz. La temperatura
//   sigue una sinusoide entre 16 °C y 34 °C con un periodo de 20 s.
//
// Conceptos de ROS 2 que demuestra
//   - Publicador de un mensaje estándar con cabecera (stamp + frame_id).
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m1_3_ej3_temperature_cpp
//   source install/setup.bash
//   ros2 run m1_3_ej3_temperature_cpp temperature_sensor
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html

#include <chrono>
#include <cmath>
#include <memory>
#include <numbers>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/temperature.hpp"

using namespace std::chrono_literals;

constexpr double kCenterC = 25.0;     // temperatura media [°C]
constexpr double kAmplitudeC = 9.0;   // oscilación [°C] -> 16..34 °C
constexpr double kPeriodS = 20.0;     // periodo [s]

class TemperatureSensor : public rclcpp::Node
{
public:
  TemperatureSensor()
  : Node("temperature_sensor"), start_time_(this->now())
  {
    publisher_ = this->create_publisher<sensor_msgs::msg::Temperature>("/temperature", 10);
    timer_ = this->create_wall_timer(500ms, [this]() {this->timer_callback();});
    RCLCPP_INFO(this->get_logger(), "Publicando sensor_msgs/Temperature en /temperature a 2 Hz");
  }

private:
  void timer_callback()
  {
    const rclcpp::Time now = this->now();
    const double elapsed = (now - start_time_).seconds();
    sensor_msgs::msg::Temperature msg;
    msg.header.stamp = now;
    msg.header.frame_id = "temperature_link";
    msg.temperature = kCenterC + kAmplitudeC *
      std::sin(2.0 * std::numbers::pi * elapsed / kPeriodS);
    msg.variance = 0.0;  // 0 = varianza desconocida
    publisher_->publish(msg);
    RCLCPP_INFO(this->get_logger(), "Temperatura: %.1f °C", msg.temperature);
  }

  rclcpp::Publisher<sensor_msgs::msg::Temperature>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
  rclcpp::Time start_time_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<TemperatureSensor>());
  rclcpp::shutdown();
  return 0;
}
