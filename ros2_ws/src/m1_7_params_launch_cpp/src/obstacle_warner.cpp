// Avisador de obstáculos con umbral configurable (módulo 1.7, C++).
//
// Qué hace
//   Se suscribe a "range" (sensor_msgs/msg/Range) y escribe un aviso cuando la
//   distancia baja del parámetro "threshold" (0.5 m). Como mucho un aviso por
//   segundo (RCLCPP_WARN_THROTTLE).
//
// Conceptos de ROS 2 que demuestra
//   - Leer un parámetro en el momento de usarlo: los cambios en caliente se
//     aplican sin callbacks.
//   - Nombres relativos y remapeo (en el launch: range -> front_range).
//   - Logging con límite de frecuencia.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m1_7_params_launch_cpp
//   source install/setup.bash
//   ros2 run m1_7_params_launch_cpp obstacle_warner --ros-args -p threshold:=0.8
//
// Documentación oficial
//   - Parámetros: https://docs.ros.org/en/rolling/ROS-Framework/About-Parameters.html
//   - Logging: https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Logging/About-Logging.html

#include <memory>

#include "rcl_interfaces/msg/floating_point_range.hpp"
#include "rcl_interfaces/msg/parameter_descriptor.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/range.hpp"

class ObstacleWarner : public rclcpp::Node
{
public:
  ObstacleWarner()
  : Node("obstacle_warner")
  {
    // Parámetro con rango [0, 10]: ROS 2 rechaza solo los valores fuera.
    rcl_interfaces::msg::ParameterDescriptor desc;
    desc.description = "Distancia de aviso [m]";
    rcl_interfaces::msg::FloatingPointRange range;
    range.from_value = 0.0;
    range.to_value = 10.0;
    range.step = 0.0;
    desc.floating_point_range.push_back(range);
    this->declare_parameter("threshold", 0.5, desc);

    // Lambda con [this] para el callback: más legible que std::bind.
    // Recibimos el mensaje por referencia constante: no se copia y no
    // podemos modificarlo por error.
    // ERROR TÍPICO: copiar firmas de tutoriales antiguos como
    // void(std::shared_ptr<Range> msg). En Rolling esa firma (shared_ptr a
    // mensaje NO constante) está marcada como obsoleta y da un warning.
    subscription_ = this->create_subscription<sensor_msgs::msg::Range>(
      "range", 10,
      [this](const sensor_msgs::msg::Range & msg) {this->range_callback(msg);});

    RCLCPP_INFO(
      this->get_logger(), "obstacle_warner escuchando %s, umbral %.2f m",
      subscription_->get_topic_name(), this->get_parameter("threshold").as_double());
  }

private:
  void range_callback(const sensor_msgs::msg::Range & msg)
  {
    // Lectura local del parámetro en cada mensaje (barata, sin comunicación).
    const double threshold = this->get_parameter("threshold").as_double();
    if (msg.range < threshold) {
      // RCLCPP_WARN_THROTTLE necesita un reloj y un periodo en milisegundos.
      // ERROR TÍPICO: avisar en cada mensaje; a 50 Hz la terminal se vuelve
      // ilegible y el logging consume CPU.
      RCLCPP_WARN_THROTTLE(
        this->get_logger(), *this->get_clock(), 1000,
        "¡Obstáculo a %.2f m! (umbral %.2f m)", msg.range, threshold);
    }
  }

  rclcpp::Subscription<sensor_msgs::msg::Range>::SharedPtr subscription_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<ObstacleWarner>());
  rclcpp::shutdown();
  return 0;
}
