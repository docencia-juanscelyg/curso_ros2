// map_listener.cpp — Suscriptor tardío al mapa con durabilidad configurable
// (ejercicio 2 del módulo 2.4, C++).
//
// Qué hace:
//   Se suscribe a /map (nav_msgs/msg/OccupancyGrid) con la durabilidad que
//   indique el parámetro durability (transient_local o volatile). Si el mapa
//   llega, resume su contenido; si pasados timeout_s segundos no ha llegado
//   nada, avisa. Sirve para comprobar que un suscriptor que llega tarde solo
//   recibe el mapa ya publicado si pide TRANSIENT_LOCAL.
//
// Conceptos de ROS 2 que demuestra:
//   - Durabilidad TRANSIENT_LOCAL frente a VOLATILE en el lado del suscriptor.
//   - Timer de un solo disparo (se cancela a sí mismo).
//
// Cómo compilarlo y ejecutarlo:
//   colcon build --symlink-install --packages-select m2_4_ej2_map_listener_cpp
//   source install/setup.bash
//   ros2 run m2_4_qos_cpp map_publisher                       # terminal 1
//   ros2 run m2_4_ej2_map_listener_cpp map_listener           # terminal 2, después
//   ros2 run m2_4_ej2_map_listener_cpp map_listener --ros-args -p durability:=volatile
//
// Documentación oficial:
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html

#include <algorithm>
#include <chrono>
#include <memory>
#include <stdexcept>
#include <string>

#include "nav_msgs/msg/occupancy_grid.hpp"
#include "rclcpp/rclcpp.hpp"

class MapListener : public rclcpp::Node
{
public:
  MapListener()
  : Node("map_listener")
  {
    const auto durability = declare_parameter<std::string>("durability", "transient_local");
    timeout_s_ = declare_parameter<double>("timeout_s", 3.0);

    // Mismo perfil que el publicador salvo la durabilidad, que es lo que
    // queremos comparar. RELIABLE + depth 1: solo interesa el último mapa.
    rclcpp::QoS qos = rclcpp::QoS(rclcpp::KeepLast(1)).reliable();
    std::string durability_name;
    if (durability == "transient_local") {
      qos.transient_local();
      durability_name = "TRANSIENT_LOCAL";
    } else if (durability == "volatile") {
      qos.durability_volatile();
      durability_name = "VOLATILE";
    } else {
      throw std::invalid_argument(
              "durability='" + durability + "' no es válido; usa transient_local o volatile");
    }

    // Lambda que captura `this`: más legible que std::bind con placeholders.
    subscription_ = create_subscription<nav_msgs::msg::OccupancyGrid>(
      "/map", qos,
      [this](const nav_msgs::msg::OccupancyGrid & msg) {map_callback(msg);});
    // Timer de un solo disparo: el callback lo cancela la primera vez.
    timeout_timer_ = create_timer(
      std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::duration<double>(timeout_s_)),
      [this]() {on_timeout();});
    RCLCPP_INFO(get_logger(), "Esperando /map con durabilidad %s", durability_name.c_str());
  }

private:
  void map_callback(const nav_msgs::msg::OccupancyGrid & msg)
  {
    received_ = true;
    const auto occupied = std::count(msg.data.begin(), msg.data.end(), 100);
    RCLCPP_INFO(
      get_logger(), "Mapa recibido: %ux%u celdas de %.2f m, %td ocupadas (frame '%s')",
      msg.info.width, msg.info.height, msg.info.resolution, occupied,
      msg.header.frame_id.c_str());
  }

  void on_timeout()
  {
    timeout_timer_->cancel();
    if (!received_) {
      // ERROR TÍPICO: pensar que el publicador no funciona. Con VOLATILE, solo
      // llegan los mensajes publicados DESPUÉS de suscribirse; el mapa se
      // publicó antes, una sola vez.
      RCLCPP_WARN(
        get_logger(), "Sin mapa tras %.1f s: ¿llegaste tarde con VOLATILE?", timeout_s_);
    }
  }

  rclcpp::Subscription<nav_msgs::msg::OccupancyGrid>::SharedPtr subscription_;
  rclcpp::TimerBase::SharedPtr timeout_timer_;
  double timeout_s_ {3.0};
  bool received_ {false};
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<MapListener>());
  rclcpp::shutdown();
  return 0;
}
