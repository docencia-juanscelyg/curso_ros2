// qos_talker.cpp — Publicador con QoS configurable (módulo 2.4, C++).
//
// Qué hace:
//   Publica std_msgs/msg/String en /qos_chatter a rate_hz. Cada mensaje empieza
//   por su número de secuencia ("17:") seguido de payload_size bytes de relleno:
//   así el suscriptor puede contar los mensajes perdidos y podemos hacer los
//   mensajes tan grandes como queramos. Avisa si algún suscriptor pide un QoS
//   incompatible con el que ofrece.
//
// Conceptos de ROS 2 que demuestra:
//   - rclcpp::QoS con fiabilidad, durabilidad e historial configurables.
//   - Eventos de QoS del publicador (PublisherOptions::event_callbacks).
//
// Cómo compilarlo y ejecutarlo:
//   colcon build --symlink-install --packages-select m2_4_qos_cpp
//   source install/setup.bash
//   ros2 run m2_4_qos_cpp qos_talker
//   ros2 run m2_4_qos_cpp qos_talker --ros-args -p reliability:=best_effort -p rate_hz:=100.0
//
// Documentación oficial:
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

#include "qos_utils.hpp"

class QosTalker : public rclcpp::Node
{
public:
  QosTalker()
  : Node("qos_talker")
  {
    const rclcpp::QoS qos = m2_4_qos_cpp::qos_from_parameters(*this);
    const double rate_hz = declare_parameter<double>("rate_hz", 10.0);
    const auto payload_size = declare_parameter<int64_t>("payload_size", 0);
    padding_ = std::string(static_cast<size_t>(payload_size), 'x');

    // --- Eventos de QoS ------------------------------------------------------
    // El middleware avisa cuando un suscriptor del mismo topic pide algo que
    // este publicador no ofrece (p. ej. RELIABLE frente a BEST_EFFORT). Sin este
    // callback, la incompatibilidad es silenciosa: simplemente no hay
    // comunicación. Usamos una lambda que captura `this`: más legible que
    // std::bind y el compilador comprueba el tipo del argumento.
    rclcpp::PublisherOptions options;
    options.event_callbacks.incompatible_qos_callback =
      [this](rclcpp::QOSOfferedIncompatibleQoSInfo & info) {
        RCLCPP_WARN(
          get_logger(), "QoS incompatible con un suscriptor: política %s (total: %d)",
          m2_4_qos_cpp::policy_name(info.last_policy_kind).c_str(), info.total_count);
      };
    publisher_ = create_publisher<std_msgs::msg::String>("/qos_chatter", qos, options);

    // El periodo del timer se calcula a partir de la frecuencia (double -> duración).
    // create_timer usa el reloj del nodo, igual que create_timer en rclpy.
    const auto period = std::chrono::duration<double>(1.0 / rate_hz);
    timer_ = create_timer(
      std::chrono::duration_cast<std::chrono::nanoseconds>(period),
      [this]() {timer_callback();});

    RCLCPP_INFO(
      get_logger(), "Publicando en /qos_chatter con %s a %.1f Hz (relleno: %zu bytes)",
      m2_4_qos_cpp::describe(qos).c_str(), rate_hz, padding_.size());
  }

private:
  void timer_callback()
  {
    ++seq_;
    std_msgs::msg::String msg;
    msg.data = std::to_string(seq_) + ":" + padding_;
    publisher_->publish(msg);
    // Un log por mensaje inundaría la terminal a 1000 Hz: resumimos cada 2 s.
    RCLCPP_INFO_THROTTLE(get_logger(), *get_clock(), 2000, "Mensajes publicados: %zu", seq_);
  }

  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
  std::string padding_;
  std::size_t seq_ {0};
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<QosTalker>());
  rclcpp::shutdown();
  return 0;
}
