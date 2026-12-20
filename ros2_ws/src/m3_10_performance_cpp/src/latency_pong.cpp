// latency_pong.cpp — Devuelve cada ping recibido y mide la latencia de ida
// (módulo 3.10, C++).
//
// Qué hace:
//   Se suscribe a /ping y republica el MISMO mensaje en /pong, sin
//   modificarlo, para que latency_ping calcule el tiempo de ida y vuelta.
//   Además mide la latencia de ida (ahora - header.stamp) y escribe un resumen
//   cada report_period s. La latencia de ida solo es fiable si los dos nodos
//   comparten reloj (misma máquina); el RTT, medido con un solo reloj, es la
//   referencia.
//
// Conceptos de ROS 2 que demuestra:
//   - Callback que recibe el mensaje como std::unique_ptr y lo reenvía con
//     std::move, sin copiarlo.
//   - Mismo QoS en los dos extremos (parámetros reliability y depth).
//
// Cómo compilarlo y ejecutarlo:
//   colcon build --symlink-install --packages-select m3_10_performance_cpp
//   source install/setup.bash
//   ros2 run m3_10_performance_cpp latency_pong
//
// Documentación oficial:
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/intra-process/Intra-Process-Communication.html

#include <chrono>
#include <memory>
#include <utility>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/image.hpp"

#include "latency_stats.hpp"

class LatencyPong : public rclcpp::Node
{
public:
  LatencyPong()
  : Node("latency_pong")
  {
    const double report_period = declare_parameter<double>("report_period", 2.0);
    const rclcpp::QoS qos = m3_10_performance_cpp::qos_from_parameters(*this);
    publisher_ = create_publisher<sensor_msgs::msg::Image>("/pong", qos);
    // Callback con UniquePtr: el mensaje es nuestro y podemos MOVERLO al
    // publicador sin copiar su carga útil (con 1 MB, se nota). Con
    // `const Image &` habría que copiarlo para publicarlo.
    subscription_ = create_subscription<sensor_msgs::msg::Image>(
      "/ping", qos, [this](sensor_msgs::msg::Image::UniquePtr msg) {on_ping(std::move(msg));});
    report_timer_ = create_wall_timer(
      std::chrono::duration<double>(report_period), [this]() {report();});
    RCLCPP_INFO(
      get_logger(), "Pong listo: /ping -> /pong, QoS %s depth=%zu",
      get_parameter("reliability").as_string().c_str(), qos.depth());
  }

private:
  void on_ping(sensor_msgs::msg::Image::UniquePtr msg)
  {
    // Guardamos la marca de tiempo ANTES de mover el mensaje.
    // ERROR TÍPICO: usar msg después de publish(std::move(msg)): msg ya es
    // nullptr y el nodo se cae con un segmentation fault.
    const rclcpp::Time stamp(msg->header.stamp);
    // Primero el eco y luego las cuentas, para no sumar tiempo al RTT.
    publisher_->publish(std::move(msg));
    window_ms_.push_back((now() - stamp).seconds() * 1e3);
  }

  void report()
  {
    if (!window_ms_.empty()) {
      RCLCPP_INFO(
        get_logger(), "Ida %s",
        m3_10_performance_cpp::format_summary(m3_10_performance_cpp::summarize(
        window_ms_)).c_str());
      window_ms_.clear();
    }
  }

  rclcpp::Publisher<sensor_msgs::msg::Image>::SharedPtr publisher_;
  rclcpp::Subscription<sensor_msgs::msg::Image>::SharedPtr subscription_;
  rclcpp::TimerBase::SharedPtr report_timer_;
  std::vector<double> window_ms_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<LatencyPong>());
  rclcpp::shutdown();
  return 0;
}
