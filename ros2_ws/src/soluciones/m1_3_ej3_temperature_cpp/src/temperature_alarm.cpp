// Alarma de temperatura con histéresis (solución del ejercicio 3 del módulo 1.3, C++).
//
// Qué hace
//   Se suscribe a /temperature y publica std_msgs/msg/Bool en /temperature_alarm.
//   La alarma se activa por encima de 30 °C y se desactiva por debajo de 28 °C
//   (histéresis de 2 °C para que no parpadee).
//
// Conceptos de ROS 2 que demuestra
//   - Un nodo que es a la vez suscriptor y publicador (patrón "filtro").
//   - Estado interno del nodo entre callbacks.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m1_3_ej3_temperature_cpp
//   source install/setup.bash
//   ros2 run m1_3_ej3_temperature_cpp temperature_sensor   # en otra terminal
//   ros2 run m1_3_ej3_temperature_cpp temperature_alarm
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html

#include <memory>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/temperature.hpp"
#include "std_msgs/msg/bool.hpp"

constexpr double kAlarmOnC = 30.0;   // por encima: se activa
constexpr double kAlarmOffC = 28.0;  // por debajo: se desactiva

class TemperatureAlarm : public rclcpp::Node
{
public:
  TemperatureAlarm()
  : Node("temperature_alarm")
  {
    publisher_ = this->create_publisher<std_msgs::msg::Bool>("/temperature_alarm", 10);
    subscription_ = this->create_subscription<sensor_msgs::msg::Temperature>(
      "/temperature", 10,
      [this](const sensor_msgs::msg::Temperature & msg) {this->temperature_callback(msg);});
    RCLCPP_INFO(
      this->get_logger(),
      "Alarma: se activa por encima de %.1f °C y se desactiva por debajo de %.1f °C",
      kAlarmOnC, kAlarmOffC);
  }

private:
  void temperature_callback(const sensor_msgs::msg::Temperature & msg)
  {
    const bool previous = alarm_active_;
    // Histéresis: el umbral depende del estado actual.
    if (!alarm_active_ && msg.temperature > kAlarmOnC) {
      alarm_active_ = true;
    } else if (alarm_active_ && msg.temperature < kAlarmOffC) {
      alarm_active_ = false;
    }

    // Se publica el estado en cada lectura para que un suscriptor tardío lo
    // conozca enseguida.
    std_msgs::msg::Bool out;
    out.data = alarm_active_;
    publisher_->publish(out);

    // En el log, solo los cambios.
    if (alarm_active_ != previous) {
      if (alarm_active_) {
        RCLCPP_WARN(this->get_logger(), "ALARMA ACTIVADA: %.1f °C", msg.temperature);
      } else {
        RCLCPP_INFO(this->get_logger(), "Alarma desactivada: %.1f °C", msg.temperature);
      }
    }
  }

  bool alarm_active_{false};
  rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr publisher_;
  rclcpp::Subscription<sensor_msgs::msg::Temperature>::SharedPtr subscription_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<TemperatureAlarm>());
  rclcpp::shutdown();
  return 0;
}
