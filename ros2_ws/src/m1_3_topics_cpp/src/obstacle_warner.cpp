// Suscriptor que avisa cuando hay un obstáculo cerca (módulo 1.3, C++).
//
// Qué hace
//   Se suscribe a /range (sensor_msgs/msg/Range) y escribe un aviso (WARN)
//   cada vez que la distancia es menor que 0.5 m.
//
// Conceptos de ROS 2 que demuestra
//   - Suscriptor (create_subscription) y la firma de su callback.
//   - Varios suscriptores independientes del mismo topic.
//   - Niveles de log (RCLCPP_INFO frente a RCLCPP_WARN).
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m1_3_topics_cpp
//   source install/setup.bash
//   ros2 run m1_3_topics_cpp range_sensor        # en otra terminal
//   ros2 run m1_3_topics_cpp obstacle_warner
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Cpp-Publisher-And-Subscriber.html

#include <memory>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/range.hpp"

// Distancia por debajo de la cual avisamos [m].
constexpr float kWarningDistance = 0.5F;

class ObstacleWarner : public rclcpp::Node
{
public:
  ObstacleWarner()
  : Node("obstacle_warner")
  {
    // --- Suscripción -------------------------------------------------------
    // El callback recibe el mensaje como `const Range &` (referencia
    // constante): no hay que gestionar punteros y no se copia el mensaje.
    // También se admite `Range::ConstSharedPtr msg` (shared_ptr a const), útil
    // si quieres guardar el mensaje para usarlo después del callback.
    // ERROR TÍPICO: declarar el parámetro como `Range msg` (por valor): compila
    // en versiones recientes, pero copia el mensaje entero en cada llamada.
    subscription_ = this->create_subscription<sensor_msgs::msg::Range>(
      "/range", 10,
      [this](const sensor_msgs::msg::Range & msg) {this->range_callback(msg);});

    RCLCPP_INFO(
      this->get_logger(), "Vigilando /range: avisaré por debajo de %.1f m",
      static_cast<double>(kWarningDistance));
  }

private:
  void range_callback(const sensor_msgs::msg::Range & msg)
  {
    // El callback debe ser rápido: mientras dura, este nodo no atiende otros
    // mensajes (executor de un solo hilo, módulo 2.5).
    if (msg.range < kWarningDistance) {
      RCLCPP_WARN(
        this->get_logger(), "¡Obstáculo cerca! %.2f m", static_cast<double>(msg.range));
    }
  }

  // ERROR TÍPICO: no guardar la suscripción en un miembro. Si el SharedPtr
  // se destruye, la suscripción se cancela y el callback no se llama nunca.
  rclcpp::Subscription<sensor_msgs::msg::Range>::SharedPtr subscription_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<ObstacleWarner>());
  rclcpp::shutdown();
  return 0;
}
