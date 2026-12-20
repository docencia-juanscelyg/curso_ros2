// Detector de obstáculos que publica un mensaje PROPIO (módulo 1.4, C++).
//
// Qué hace
//   Se suscribe a /range (sensor_msgs/msg/Range, publicado por range_sensor del
//   módulo 1.3) y publica curso_interfaces/msg/Obstacle en /obstacles con un
//   nivel: DANGER (< 0.3 m), WARNING (< 0.8 m) o INFO.
//
// Conceptos de ROS 2 que demuestra
//   - Incluir y usar un mensaje definido en un paquete de interfaces propio.
//   - Constantes de un .msg (curso_interfaces::msg::Obstacle::LEVEL_DANGER).
//   - Enlazar con ${curso_interfaces_TARGETS} en CMake.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-up-to m1_4_interfaces_cpp m1_3_topics_cpp
//   source install/setup.bash
//   ros2 run m1_3_topics_cpp range_sensor          # en otra terminal
//   ros2 run m1_4_interfaces_cpp obstacle_detector
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Custom-ROS2-Interfaces.html

#include <cstdint>
#include <memory>
#include <optional>

// Cabecera generada: <paquete>/msg/<nombre_en_snake_case>.hpp.
// Obstacle.msg -> obstacle.hpp; PatrolStatus.msg -> patrol_status.hpp.
// ERROR TÍPICO: escribir "curso_interfaces/msg/Obstacle.hpp" (con mayúscula):
// el archivo no existe y la compilación falla.
#include "curso_interfaces/msg/obstacle.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/range.hpp"

using curso_interfaces::msg::Obstacle;

constexpr float kDangerDistance = 0.3F;   // [m]
constexpr float kWarningDistance = 0.8F;  // [m]

// Devuelve la constante de nivel que corresponde a una distancia.
uint8_t classify(float distance)
{
  // Las constantes del .msg se generan como miembros estáticos de la clase.
  if (distance < kDangerDistance) {
    return Obstacle::LEVEL_DANGER;
  }
  if (distance < kWarningDistance) {
    return Obstacle::LEVEL_WARNING;
  }
  return Obstacle::LEVEL_INFO;
}

class ObstacleDetector : public rclcpp::Node
{
public:
  ObstacleDetector()
  : Node("obstacle_detector")
  {
    publisher_ = this->create_publisher<Obstacle>("/obstacles", 10);
    subscription_ = this->create_subscription<sensor_msgs::msg::Range>(
      "/range", 10,
      [this](const sensor_msgs::msg::Range & msg) {this->range_callback(msg);});
    RCLCPP_INFO(
      this->get_logger(), "Convirtiendo /range en curso_interfaces/msg/Obstacle en /obstacles");
  }

private:
  void range_callback(const sensor_msgs::msg::Range & msg)
  {
    Obstacle obstacle;
    // Se reutiliza la cabecera de la medida original (instante y frame).
    obstacle.header = msg.header;
    obstacle.sensor_id = msg.header.frame_id;
    obstacle.distance = msg.range;
    obstacle.angle = 0.0F;  // el sensor mira de frente
    obstacle.level = classify(msg.range);
    publisher_->publish(obstacle);

    if (!last_level_ || *last_level_ != obstacle.level) {
      RCLCPP_INFO(
        this->get_logger(), "Nivel %u a %.2f m", static_cast<unsigned>(obstacle.level),
        static_cast<double>(obstacle.distance));
      last_level_ = obstacle.level;
    }
  }

  rclcpp::Publisher<Obstacle>::SharedPtr publisher_;
  rclcpp::Subscription<sensor_msgs::msg::Range>::SharedPtr subscription_;
  // std::optional: "todavía no se ha publicado ningún nivel".
  std::optional<uint8_t> last_level_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<ObstacleDetector>());
  rclcpp::shutdown();
  return 0;
}
