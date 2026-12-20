// Monitor de batería con un mensaje propio (solución del ejercicio 2 del módulo 1.4, C++).
//
// Qué hace
//   Publica soluciones_interfaces/msg/BatteryStatus en /battery_status a 1 Hz.
//   La batería se descarga un 2 %/s desde el 25 %; al llegar a 0 % se carga un
//   5 %/s hasta el 100 %, y vuelta a empezar. La salud se calcula con las
//   constantes del mensaje (LOW < 20 %, CRITICAL < 5 %).
//
// Conceptos de ROS 2 que demuestra
//   - Usar un .msg propio con constantes, booleanos, floats y cabecera.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-up-to m1_4_ej2_battery_cpp
//   source install/setup.bash
//   ros2 run m1_4_ej2_battery_cpp battery_monitor
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Custom-ROS2-Interfaces.html

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <memory>

#include "rclcpp/rclcpp.hpp"
#include "soluciones_interfaces/msg/battery_status.hpp"

using namespace std::chrono_literals;
using soluciones_interfaces::msg::BatteryStatus;

constexpr float kDischargeRate = 2.0F;     // [%/s]
constexpr float kChargeRate = 5.0F;        // [%/s]
constexpr float kInitialPercentage = 25.0F;
constexpr float kEmptyVoltage = 10.5F;     // [V]
constexpr float kFullVoltage = 12.6F;      // [V]

uint8_t health_for(float percentage)
{
  if (percentage < 5.0F) {
    return BatteryStatus::HEALTH_CRITICAL;
  }
  if (percentage < 20.0F) {
    return BatteryStatus::HEALTH_LOW;
  }
  return BatteryStatus::HEALTH_GOOD;
}

const char * health_name(uint8_t health)
{
  switch (health) {
    case BatteryStatus::HEALTH_GOOD: return "GOOD";
    case BatteryStatus::HEALTH_LOW: return "LOW";
    case BatteryStatus::HEALTH_CRITICAL: return "CRITICAL";
    default: return "?";
  }
}

class BatteryMonitor : public rclcpp::Node
{
public:
  BatteryMonitor()
  : Node("battery_monitor")
  {
    publisher_ = this->create_publisher<BatteryStatus>("/battery_status", 10);
    timer_ = this->create_wall_timer(1s, [this]() {this->timer_callback();});
    RCLCPP_INFO(
      this->get_logger(), "Publicando soluciones_interfaces/msg/BatteryStatus en /battery_status");
  }

private:
  void timer_callback()
  {
    if (is_charging_) {
      percentage_ = std::min(100.0F, percentage_ + kChargeRate);
      if (percentage_ >= 100.0F) {
        is_charging_ = false;
      }
    } else {
      percentage_ = std::max(0.0F, percentage_ - kDischargeRate);
      if (percentage_ <= 0.0F) {
        is_charging_ = true;
      }
    }

    BatteryStatus msg;
    msg.header.stamp = this->now();
    msg.header.frame_id = "battery";
    msg.percentage = percentage_;
    msg.voltage = kEmptyVoltage + (kFullVoltage - kEmptyVoltage) * percentage_ / 100.0F;
    msg.is_charging = is_charging_;
    msg.health = health_for(percentage_);
    publisher_->publish(msg);
    RCLCPP_INFO(
      this->get_logger(), "%5.1f %% | %.2f V | %s | %s", static_cast<double>(msg.percentage),
      static_cast<double>(msg.voltage), msg.is_charging ? "cargando" : "descargando",
      health_name(msg.health));
  }

  float percentage_{kInitialPercentage};
  bool is_charging_{false};
  rclcpp::Publisher<BatteryStatus>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<BatteryMonitor>());
  rclcpp::shutdown();
  return 0;
}
