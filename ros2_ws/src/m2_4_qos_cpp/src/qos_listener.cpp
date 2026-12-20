// qos_listener.cpp — Suscriptor con QoS configurable que cuenta los mensajes
// perdidos (módulo 2.4, C++).
//
// Qué hace:
//   Se suscribe a /qos_chatter (std_msgs/msg/String numerados por qos_talker)
//   con el QoS indicado por parámetros. Cada 2 s escribe cuántos mensajes ha
//   recibido y cuántos se han perdido (huecos en la numeración). process_ms
//   simula un procesado lento en el callback, para ver qué hace la cola cuando
//   el suscriptor no da abasto.
//
// Conceptos de ROS 2 que demuestra:
//   - Compatibilidad de QoS entre publicador y suscriptor.
//   - Eventos de QoS del suscriptor: QoS incompatible y mensajes perdidos.
//   - Profundidad de la cola (depth) frente a keep_all.
//
// Cómo compilarlo y ejecutarlo:
//   colcon build --symlink-install --packages-select m2_4_qos_cpp
//   source install/setup.bash
//   ros2 run m2_4_qos_cpp qos_talker                  # terminal 1
//   ros2 run m2_4_qos_cpp qos_listener                # terminal 2
//
// Documentación oficial:
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html

#include <chrono>
#include <cstddef>
#include <memory>
#include <string>
#include <thread>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

#include "qos_utils.hpp"

using namespace std::chrono_literals;

class QosListener : public rclcpp::Node
{
public:
  QosListener()
  : Node("qos_listener")
  {
    const rclcpp::QoS qos = m2_4_qos_cpp::qos_from_parameters(*this);
    process_ms_ = declare_parameter<double>("process_ms", 0.0);

    // incompatible_qos: alguien publica en el topic con un QoS que no satisface
    // lo que pedimos. message_lost: el middleware descartó muestras antes de
    // entregarlas (no todos los RMW lo implementan). Lambdas que capturan
    // `this`: más legibles que std::bind con placeholders.
    rclcpp::SubscriptionOptions options;
    options.event_callbacks.incompatible_qos_callback =
      [this](rclcpp::QOSRequestedIncompatibleQoSInfo & info) {
        RCLCPP_WARN(
          get_logger(), "QoS incompatible con un publicador: política %s (total: %d)",
          m2_4_qos_cpp::policy_name(info.last_policy_kind).c_str(), info.total_count);
      };
    options.event_callbacks.message_lost_callback =
      [this](rclcpp::QOSMessageLostInfo & info) {
        // El evento llega muchas veces seguidas: mostramos el total acumulado,
        // como mucho una vez cada 2 s.
        RCLCPP_WARN_THROTTLE(
          get_logger(), *get_clock(), 2000,
          "El middleware informa de mensajes perdidos (total: %zu)", info.total_count);
      };

    // El callback recibe `const String &`: en Rolling, la forma con
    // std::shared_ptr<String> (sin const) está obsoleta.
    subscription_ = create_subscription<std_msgs::msg::String>(
      "/qos_chatter", qos,
      [this](const std_msgs::msg::String & msg) {chatter_callback(msg);}, options);
    report_timer_ = create_timer(2s, [this]() {report();});

    RCLCPP_INFO(
      get_logger(), "Escuchando /qos_chatter con %s (procesado simulado: %.0f ms)",
      m2_4_qos_cpp::describe(qos).c_str(), process_ms_);
  }

private:
  void chatter_callback(const std_msgs::msg::String & msg)
  {
    // El número de secuencia va antes de ':'. std::stoul convierte el prefijo.
    const std::size_t seq = std::stoul(msg.data.substr(0, msg.data.find(':')));
    if (last_seq_ != 0 && seq > last_seq_ + 1) {
      lost_ += seq - last_seq_ - 1;
    }
    last_seq_ = seq;
    ++received_;
    if (process_ms_ > 0.0) {
      // ERROR TÍPICO: hacer trabajo lento dentro del callback. Mientras dura,
      // la cola se llena y, con KEEP_LAST, se descartan los mensajes más
      // antiguos (aunque la fiabilidad sea RELIABLE).
      std::this_thread::sleep_for(std::chrono::duration<double, std::milli>(process_ms_));
    }
  }

  void report()
  {
    RCLCPP_INFO(
      get_logger(), "Recibidos %zu, perdidos %zu (último: %zu)", received_, lost_, last_seq_);
  }

  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr subscription_;
  rclcpp::TimerBase::SharedPtr report_timer_;
  double process_ms_ {0.0};
  std::size_t received_ {0};
  std::size_t lost_ {0};
  std::size_t last_seq_ {0};
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<QosListener>());
  rclcpp::shutdown();
  return 0;
}
