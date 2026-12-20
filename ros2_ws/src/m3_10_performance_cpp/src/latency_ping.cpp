// latency_ping.cpp — Mide la latencia de ida y vuelta (RTT) de un topic con un
// eco (módulo 3.10, C++).
//
// Qué hace:
//   Publica en /ping mensajes sensor_msgs/msg/Image con una carga útil de
//   payload_bytes a rate_hz. Cada mensaje lleva en header.stamp la hora de
//   envío y en header.frame_id su número de secuencia. latency_pong los
//   devuelve por /pong y este nodo calcula el RTT = ahora - stamp.
//   Descarta las `warmup` primeras muestras, recoge `samples`, escribe cada
//   report_period s un resumen (media, p50, p95, p99, máximo) y, al terminar,
//   el resultado final y las muestras perdidas. Con csv_path, guarda las
//   muestras en un CSV (mismo formato que la versión Python).
//
// Conceptos de ROS 2 que demuestra:
//   - Medida de latencia extremo a extremo con marcas de tiempo en la cabecera.
//   - Efecto del QoS (fiabilidad, profundidad) y del tamaño del mensaje.
//   - Terminar un nodo de forma limpia con std::promise/std::shared_future y
//     rclcpp::spin_until_future_complete.
//
// Cómo compilarlo y ejecutarlo:
//   colcon build --symlink-install --packages-select m3_10_performance_cpp
//   source install/setup.bash
//   ros2 run m3_10_performance_cpp latency_pong                           # terminal 1
//   ros2 run m3_10_performance_cpp latency_ping --ros-args -p samples:=500  # terminal 2
//   ros2 launch m3_10_performance_cpp latency.launch.py payload_bytes:=1048576
//
// Documentación oficial:
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Cpp-Publisher-And-Subscriber.html
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <fstream>
#include <future>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/image.hpp"

#include "latency_stats.hpp"

using namespace std::chrono_literals;

class LatencyPing : public rclcpp::Node
{
public:
  LatencyPing()
  : Node("latency_ping")
  {
    // --- Parámetros: describen el experimento entero, así se puede repetir
    // exactamente (y guardarlos en un YAML junto a los datos).
    const double rate_hz = declare_parameter<double>("rate_hz", 100.0);
    const int payload = static_cast<int>(declare_parameter<int64_t>("payload_bytes", 1024));
    samples_ = static_cast<int>(declare_parameter<int64_t>("samples", 1000));
    warmup_ = static_cast<int>(declare_parameter<int64_t>("warmup", 50));
    const double report_period = declare_parameter<double>("report_period", 2.0);
    csv_path_ = declare_parameter<std::string>("csv_path", "");
    const rclcpp::QoS qos = m3_10_performance_cpp::qos_from_parameters(*this);

    // Mensaje preparado UNA vez: en cada envío solo cambian stamp y frame_id.
    // ERROR TÍPICO: reservar la carga útil (p. ej. 1 MB) dentro del timer;
    // entonces medimos lo que tarda new/memset, no lo que tarda ROS 2.
    msg_.height = 1;
    msg_.width = static_cast<uint32_t>(payload);
    msg_.encoding = "mono8";
    msg_.step = static_cast<uint32_t>(payload);
    msg_.data.resize(static_cast<std::size_t>(payload));

    publisher_ = create_publisher<sensor_msgs::msg::Image>("/ping", qos);
    // Callback con `const Image &`: solo leemos el mensaje. Lambdas que
    // capturan `this` en lugar de std::bind: más legibles y sin placeholders.
    subscription_ = create_subscription<sensor_msgs::msg::Image>(
      "/pong", qos, [this](const sensor_msgs::msg::Image & msg) {on_pong(msg);});
    timer_ = create_wall_timer(
      std::chrono::duration<double>(1.0 / rate_hz), [this]() {send_ping();});
    report_timer_ = create_wall_timer(
      std::chrono::duration<double>(report_period), [this]() {report();});

    RCLCPP_INFO(
      get_logger(), "Ping a %.0f Hz, carga %d B, %d muestras (+%d de calentamiento), "
      "QoS %s depth=%zu", rate_hz, payload, samples_, warmup_,
      get_parameter("reliability").as_string().c_str(), qos.depth());
  }

  // main() espera a este futuro: se cumple cuando el experimento termina.
  std::shared_future<void> done() const {return done_future_;}

private:
  void send_ping()
  {
    if (samples_ > 0 && sent_ >= warmup_ + samples_) {
      // Todo enviado: 1 s de margen para los últimos ecos y terminamos.
      // Timer de un solo uso: se cancela a sí mismo en finish().
      timer_->cancel();
      finish_timer_ = create_wall_timer(1s, [this]() {finish();});
      return;
    }
    ++sent_;
    msg_.header.frame_id = std::to_string(sent_);
    // Marcamos la hora JUSTO antes de publicar: serialización, DDS, el eco y
    // la vuelta entran en el RTT.
    msg_.header.stamp = now();
    // publish(const T &): rclcpp serializa directamente nuestro mensaje, que
    // reutilizamos en el siguiente envío.
    publisher_->publish(msg_);
  }

  void on_pong(const sensor_msgs::msg::Image & msg)
  {
    const double rtt_ms = (now() - rclcpp::Time(msg.header.stamp)).seconds() * 1e3;
    const int seq = std::stoi(msg.header.frame_id);
    if (seq <= warmup_) {
      return;
    }
    rtts_ms_.emplace_back(seq, rtt_ms);
    window_ms_.push_back(rtt_ms);
  }

  void report()
  {
    if (!window_ms_.empty()) {
      RCLCPP_INFO(
        get_logger(), "RTT %s",
        m3_10_performance_cpp::format_summary(m3_10_performance_cpp::summarize(
        window_ms_)).c_str());
      window_ms_.clear();
    }
  }

  void finish()
  {
    finish_timer_->cancel();
    std::vector<double> all;
    all.reserve(rtts_ms_.size());
    for (const auto & sample : rtts_ms_) {
      all.push_back(sample.second);
    }
    const auto total = m3_10_performance_cpp::summarize(all);
    const long lost = static_cast<long>(samples_) - static_cast<long>(total.n);
    RCLCPP_INFO(
      get_logger(), "RESULTADO RTT %s perdidos=%ld",
      m3_10_performance_cpp::format_summary(total).c_str(), lost);
    if (!csv_path_.empty()) {
      std::ofstream csv(csv_path_);
      csv << "seq,rtt_ms\n";
      for (const auto & [seq, rtt] : rtts_ms_) {
        csv << seq << ',' << std::fixed << rtt << '\n';
      }
      RCLCPP_INFO(get_logger(), "Muestras guardadas en %s", csv_path_.c_str());
    }
    // Cumplir la promesa hace que spin_until_future_complete vuelva en main().
    done_promise_.set_value();
  }

  rclcpp::Publisher<sensor_msgs::msg::Image>::SharedPtr publisher_;
  rclcpp::Subscription<sensor_msgs::msg::Image>::SharedPtr subscription_;
  rclcpp::TimerBase::SharedPtr timer_;
  rclcpp::TimerBase::SharedPtr report_timer_;
  rclcpp::TimerBase::SharedPtr finish_timer_;
  sensor_msgs::msg::Image msg_;
  int samples_ {0};
  int warmup_ {0};
  int sent_ {0};
  std::string csv_path_;
  std::vector<std::pair<int, double>> rtts_ms_;  // (seq, rtt) tras el calentamiento
  std::vector<double> window_ms_;                // muestras desde el último informe
  std::promise<void> done_promise_;
  std::shared_future<void> done_future_ {done_promise_.get_future().share()};
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // make_shared crea el nodo dentro de un std::shared_ptr (Node::SharedPtr):
  // el executor y los callbacks comparten así la propiedad del objeto.
  auto node = std::make_shared<LatencyPing>();
  // spin_until_future_complete en vez de spin: termina sola cuando el
  // experimento acaba (o antes, con Ctrl+C).
  rclcpp::spin_until_future_complete(node, node->done());
  rclcpp::shutdown();
  return 0;
}
