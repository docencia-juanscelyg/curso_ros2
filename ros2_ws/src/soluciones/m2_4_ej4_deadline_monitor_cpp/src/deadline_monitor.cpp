// deadline_monitor.cpp — Vigilante de un topic con la política deadline
// (reto del módulo 2.4, C++).
//
// Qué hace:
//   Se suscribe a /qos_chatter exigiendo un deadline de deadline_ms: el
//   middleware avisa cada vez que pasa ese tiempo sin recibir un mensaje. El
//   nodo escribe un aviso cuando el publicador se calla y otro cuando vuelve.
//   Para que haya comunicación, el publicador debe OFRECER un deadline igual o
//   menor (qos_talker --ros-args -p deadline_ms:=200).
//
// Conceptos de ROS 2 que demuestra:
//   - Política deadline y su evento (SubscriptionOptions::event_callbacks).
//   - Compatibilidad: deadline ofrecido <= deadline pedido.
//
// Cómo compilarlo y ejecutarlo:
//   colcon build --symlink-install --packages-select m2_4_ej4_deadline_monitor_cpp
//   source install/setup.bash
//   ros2 run m2_4_qos_cpp qos_talker --ros-args -p deadline_ms:=200          # terminal 1
//   ros2 run m2_4_ej4_deadline_monitor_cpp deadline_monitor                  # terminal 2
//   # En la terminal 1: Ctrl+Z congela el talker; fg lo reanuda.
//
// Documentación oficial:
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html

#include <chrono>
#include <cstdint>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

// Nombre corto de una política ("RELIABILITY" en vez de "RELIABILITY_QOS_POLICY"),
// para que la salida coincida con la de rclpy.
std::string policy_name(rmw_qos_policy_kind_t kind)
{
  std::string name = rclcpp::qos_policy_name_from_kind(kind);
  const std::string suffix = "_QOS_POLICY";
  if (name.ends_with(suffix)) {
    name.erase(name.size() - suffix.size());
  }
  return name;
}

class DeadlineMonitor : public rclcpp::Node
{
public:
  DeadlineMonitor()
  : Node("deadline_monitor")
  {
    deadline_ms_ = declare_parameter<int64_t>("deadline_ms", 500);

    auto qos = rclcpp::QoS(rclcpp::KeepLast(10)).reliable();
    qos.deadline(std::chrono::milliseconds(deadline_ms_));

    // Callbacks de eventos de QoS: lambdas que capturan `this`.
    rclcpp::SubscriptionOptions options;
    options.event_callbacks.deadline_callback =
      [this](rclcpp::QOSDeadlineRequestedInfo & info) {
        // El evento se repite en cada periodo de silencio; solo lo escribimos
        // al empezar el silencio para no inundar la terminal.
        if (!silent_) {
          silent_ = true;
          RCLCPP_WARN(
            get_logger(),
            "Plazo incumplido: más de %ld ms sin mensajes (plazos incumplidos en total: %d)",
            static_cast<long>(deadline_ms_), info.total_count);  // NOLINT(runtime/int)
        }
      };
    options.event_callbacks.incompatible_qos_callback =
      [this](rclcpp::QOSRequestedIncompatibleQoSInfo & info) {
        RCLCPP_WARN(
          get_logger(),
          "QoS incompatible con un publicador: política %s. "
          "El publicador debe ofrecer deadline_ms <= %ld",
          policy_name(info.last_policy_kind).c_str(),
          static_cast<long>(deadline_ms_));  // NOLINT(runtime/int)
      };

    subscription_ = create_subscription<std_msgs::msg::String>(
      "/qos_chatter", qos,
      [this](const std_msgs::msg::String & msg) {chatter_callback(msg);}, options);
    RCLCPP_INFO(
      get_logger(), "Vigilando /qos_chatter: aviso si pasan más de %ld ms sin mensajes",
      static_cast<long>(deadline_ms_));  // NOLINT(runtime/int)
  }

private:
  // Si veníamos de un silencio, avisa de que el publicador ha vuelto.
  void chatter_callback(const std_msgs::msg::String & msg)
  {
    if (silent_) {
      silent_ = false;
      const std::string seq = msg.data.substr(0, msg.data.find(':'));
      RCLCPP_INFO(get_logger(), "Vuelven a llegar mensajes (secuencia %s)", seq.c_str());
    }
  }

  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr subscription_;
  int64_t deadline_ms_ {500};
  bool silent_ {false};
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<DeadlineMonitor>());
  rclcpp::shutdown();
  return 0;
}
