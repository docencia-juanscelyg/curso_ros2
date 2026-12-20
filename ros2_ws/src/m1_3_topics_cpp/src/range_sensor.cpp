// Sensor de distancia simulado que publica en un topic (módulo 1.3, C++).
//
// Qué hace
//   Publica sensor_msgs/msg/Range en el topic /range cinco veces por segundo.
//   La distancia simula un objeto que se acerca y se aleja siguiendo una
//   sinusoide entre 0.2 m y 2.0 m (periodo de 10 s).
//
// Conceptos de ROS 2 que demuestra
//   - Publicador (create_publisher) con un tipo de mensaje estándar.
//   - Profundidad de la cola (QoS básico: 10).
//   - Rellenar la cabecera (header.stamp y header.frame_id).
//   - Timer como fuente de publicaciones periódicas.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m1_3_topics_cpp
//   source install/setup.bash
//   ros2 run m1_3_topics_cpp range_sensor
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Cpp-Publisher-And-Subscriber.html

#include <chrono>
#include <cmath>
#include <memory>
#include <numbers>

#include "rclcpp/rclcpp.hpp"
// Cabecera generada del mensaje: paquete/msg/nombre_en_snake_case.hpp.
#include "sensor_msgs/msg/range.hpp"

using namespace std::chrono_literals;

// --- Constantes de la simulación ---------------------------------------------
constexpr double kPublishRateHz = 5.0;       // frecuencia de publicación
constexpr double kMinDistance = 0.2;         // distancia mínima simulada [m]
constexpr double kMaxDistance = 2.0;         // distancia máxima simulada [m]
constexpr double kOscillationPeriod = 10.0;  // segundos para ir y volver

class RangeSensor : public rclcpp::Node
{
public:
  RangeSensor()
  : Node("range_sensor"), start_time_(this->now())
  {
    // --- Publicador --------------------------------------------------------
    // create_publisher<Tipo>(topic, qos). El 10 es la profundidad de la cola:
    // si no se puede enviar a tiempo se guardan hasta 10 mensajes y se
    // descartan los más viejos. Es el valor habitual para sensores (el QoS
    // completo se estudia en el módulo 2.4).
    // ERROR TÍPICO: escribir distinto el topic en publicador y suscriptor
    // ("/range" frente a "/ranges"): no hay error, pero no llega nada.
    publisher_ = this->create_publisher<sensor_msgs::msg::Range>("/range", 10);

    // --- Timer ---------------------------------------------------------------
    // Periodo como std::chrono::duration: 1/5 Hz = 200 ms. La lambda captura
    // [this] para llamar al método miembro (más legible que std::bind).
    auto period = std::chrono::duration<double>(1.0 / kPublishRateHz);
    timer_ = this->create_wall_timer(period, [this]() {this->timer_callback();});

    RCLCPP_INFO(
      this->get_logger(), "Publicando sensor_msgs/Range en /range a %.1f Hz", kPublishRateHz);
  }

private:
  void timer_callback()
  {
    const rclcpp::Time now = this->now();
    const double elapsed = (now - start_time_).seconds();

    // Sinusoide entre kMinDistance y kMaxDistance.
    const double center = (kMaxDistance + kMinDistance) / 2.0;
    const double amplitude = (kMaxDistance - kMinDistance) / 2.0;
    const double distance = center + amplitude *
      std::sin(2.0 * std::numbers::pi * elapsed / kOscillationPeriod);

    // --- Construcción del mensaje ------------------------------------------
    // Se crea en la pila: publish() copia (o presta) los datos al middleware.
    sensor_msgs::msg::Range msg;
    // La cabecera indica CUÁNDO se midió y EN QUÉ frame (lo usa RViz y TF2).
    msg.header.stamp = now;
    msg.header.frame_id = "range_link";
    msg.radiation_type = sensor_msgs::msg::Range::ULTRASOUND;
    msg.field_of_view = 0.5F;  // apertura del cono [rad]
    msg.min_range = static_cast<float>(kMinDistance);
    msg.max_range = static_cast<float>(kMaxDistance);
    // Los campos float32 del .msg son float en C++: conversión explícita para
    // que el compilador no avise de pérdida de precisión.
    msg.range = static_cast<float>(distance);

    // publish() no bloquea y no sabe cuántos suscriptores hay.
    publisher_->publish(msg);
    RCLCPP_DEBUG(this->get_logger(), "range = %.2f m", distance);
  }

  // Publisher<T>::SharedPtr = std::shared_ptr<rclcpp::Publisher<T>>.
  // ERROR TÍPICO: guardarlo en una variable local del constructor; al salir
  // del constructor se destruye y el topic desaparece.
  rclcpp::Publisher<sensor_msgs::msg::Range>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
  rclcpp::Time start_time_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<RangeSensor>());
  rclcpp::shutdown();
  return 0;
}
