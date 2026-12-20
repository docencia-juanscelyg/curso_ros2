// Suscriptor de un mensaje propio (módulo 1.4, C++).
//
// Qué hace
//   Se suscribe a /obstacles (curso_interfaces/msg/Obstacle) y escribe cada
//   obstáculo en el log: DANGER como error, WARNING como aviso e INFO como
//   información.
//
// Conceptos de ROS 2 que demuestra
//   - Suscribirse a un mensaje propio y leer sus campos y constantes.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-up-to m1_4_interfaces_cpp m1_3_topics_cpp
//   source install/setup.bash
//   ros2 run m1_3_topics_cpp range_sensor            # terminal 1
//   ros2 run m1_4_interfaces_cpp obstacle_detector   # terminal 2
//   ros2 run m1_4_interfaces_cpp obstacle_logger     # terminal 3
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Custom-ROS2-Interfaces.html

#include <memory>
#include <string>

#include "curso_interfaces/msg/obstacle.hpp"
#include "rclcpp/rclcpp.hpp"

using curso_interfaces::msg::Obstacle;

// Nombre legible de una constante de nivel.
const char * level_name(uint8_t level)
{
  switch (level) {
    case Obstacle::LEVEL_INFO: return "INFO";
    case Obstacle::LEVEL_WARNING: return "WARNING";
    case Obstacle::LEVEL_DANGER: return "DANGER";
    default: return "?";
  }
}

class ObstacleLogger : public rclcpp::Node
{
public:
  ObstacleLogger()
  : Node("obstacle_logger")
  {
    subscription_ = this->create_subscription<Obstacle>(
      "/obstacles", 10,
      [this](const Obstacle & msg) {this->obstacle_callback(msg);});
    RCLCPP_INFO(this->get_logger(), "Escuchando /obstacles");
  }

private:
  void obstacle_callback(const Obstacle & msg)
  {
    // Los campos string del .msg son std::string en C++: se usa c_str() para
    // pasarlos a las macros de log, que tienen formato estilo printf.
    const auto distance = static_cast<double>(msg.distance);
    const auto angle = static_cast<double>(msg.angle);
    if (msg.level == Obstacle::LEVEL_DANGER) {
      RCLCPP_ERROR(
        this->get_logger(), "[%s] %s: %.2f m a %.2f rad", level_name(msg.level),
        msg.sensor_id.c_str(), distance, angle);
    } else if (msg.level == Obstacle::LEVEL_WARNING) {
      RCLCPP_WARN(
        this->get_logger(), "[%s] %s: %.2f m a %.2f rad", level_name(msg.level),
        msg.sensor_id.c_str(), distance, angle);
    } else {
      RCLCPP_INFO(
        this->get_logger(), "[%s] %s: %.2f m a %.2f rad", level_name(msg.level),
        msg.sensor_id.c_str(), distance, angle);
    }
  }

  rclcpp::Subscription<Obstacle>::SharedPtr subscription_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<ObstacleLogger>());
  rclcpp::shutdown();
  return 0;
}
