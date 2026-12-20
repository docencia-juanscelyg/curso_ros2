// latency_intra.cpp — Ping y pong en el MISMO proceso, con o sin comunicación
// intra-proceso (solución del ejercicio 4 del módulo 3.10, C++).
//
// Qué hace:
//   Igual que latency_ping + latency_pong de m3_10_performance_cpp (mismos
//   topics, parámetros y formato de salida), pero los dos nodos viven en un
//   solo proceso y comparten un executor. Con comunicación intra-proceso
//   (por defecto), rclcpp entrega el std::unique_ptr del mensaje directamente
//   a la suscripción, sin serializar ni pasar por DDS. Con --no-intra, los
//   mensajes pasan por DDS aunque estén en el mismo proceso.
//
// Conceptos de ROS 2 que demuestra:
//   - NodeOptions().use_intra_process_comms(true) en dos nodos de un proceso.
//   - Publicar con std::unique_ptr para que el mensaje se entregue sin copias.
//   - Medir el efecto con los mismos estadísticos que el ejemplo del módulo.
//
// Cómo compilarlo y ejecutarlo:
//   colcon build --symlink-install --packages-select m3_10_ej4_intra_process_cpp
//   source install/setup.bash
//   ros2 run m3_10_ej4_intra_process_cpp latency_intra --ros-args -p payload_bytes:=1048576
//   ros2 run m3_10_ej4_intra_process_cpp latency_intra --no-intra --ros-args -p payload_bytes:=1048576
//
// Documentación oficial:
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/intra-process/Intra-Process-Communication.html

#include <algorithm>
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
namespace stats = m3_10_ej4_intra_process_cpp;

class LatencyPing : public rclcpp::Node
{
public:
  explicit LatencyPing(const rclcpp::NodeOptions & options)
  : Node("latency_ping", options)
  {
    const double rate_hz = declare_parameter<double>("rate_hz", 100.0);
    payload_ = static_cast<std::size_t>(declare_parameter<int64_t>("payload_bytes", 1024));
    samples_ = static_cast<int>(declare_parameter<int64_t>("samples", 1000));
    warmup_ = static_cast<int>(declare_parameter<int64_t>("warmup", 50));
    csv_path_ = declare_parameter<std::string>("csv_path", "");
    const rclcpp::QoS qos = stats::qos_from_parameters(*this);
    publisher_ = create_publisher<sensor_msgs::msg::Image>("/ping", qos);
    subscription_ = create_subscription<sensor_msgs::msg::Image>(
      "/pong", qos, [this](const sensor_msgs::msg::Image & msg) {on_pong(msg);});
    timer_ = create_wall_timer(
      std::chrono::duration<double>(1.0 / rate_hz), [this]() {send_ping();});
    RCLCPP_INFO(
      get_logger(), "Ping a %.0f Hz, carga %zu B, %d muestras, intra-proceso: %s",
      rate_hz, payload_, samples_, get_node_options().use_intra_process_comms() ? "sí" : "no");
  }

  std::shared_future<void> done() const {return done_future_;}

private:
  void send_ping()
  {
    if (sent_ >= warmup_ + samples_) {
      timer_->cancel();
      finish_timer_ = create_wall_timer(1s, [this]() {finish();});
      return;
    }
    ++sent_;
    // Con intra-proceso hay que publicar un unique_ptr NUEVO en cada envío: el
    // mensaje pasa a ser de quien lo recibe. Crear 1 MB cuesta una reserva y
    // una puesta a cero, pero eso ocurre ANTES de tomar la marca de tiempo.
    auto msg = std::make_unique<sensor_msgs::msg::Image>();
    msg->height = 1;
    msg->width = static_cast<uint32_t>(payload_);
    msg->encoding = "mono8";
    msg->step = static_cast<uint32_t>(payload_);
    msg->data.resize(payload_);
    msg->header.frame_id = std::to_string(sent_);
    msg->header.stamp = now();
    // ERROR TÍPICO: publicar por referencia (publish(*msg)) con intra-proceso
    // activado: rclcpp tiene que COPIAR el mensaje y se pierde la ventaja.
    publisher_->publish(std::move(msg));
  }

  void on_pong(const sensor_msgs::msg::Image & msg)
  {
    const double rtt_ms = (now() - rclcpp::Time(msg.header.stamp)).seconds() * 1e3;
    const int seq = std::stoi(msg.header.frame_id);
    if (seq > warmup_) {
      rtts_ms_.emplace_back(seq, rtt_ms);
    }
  }

  void finish()
  {
    finish_timer_->cancel();
    std::vector<double> all;
    for (const auto & sample : rtts_ms_) {
      all.push_back(sample.second);
    }
    const auto total = stats::summarize(all);
    RCLCPP_INFO(
      get_logger(), "RESULTADO RTT %s perdidos=%ld", stats::format_summary(total).c_str(),
      static_cast<long>(samples_) - static_cast<long>(total.n));
    if (!csv_path_.empty()) {
      std::ofstream csv(csv_path_);
      csv << "seq,rtt_ms\n";
      for (const auto & [seq, rtt] : rtts_ms_) {
        csv << seq << ',' << std::fixed << rtt << '\n';
      }
    }
    done_promise_.set_value();
  }

  rclcpp::Publisher<sensor_msgs::msg::Image>::SharedPtr publisher_;
  rclcpp::Subscription<sensor_msgs::msg::Image>::SharedPtr subscription_;
  rclcpp::TimerBase::SharedPtr timer_;
  rclcpp::TimerBase::SharedPtr finish_timer_;
  std::size_t payload_ {0};
  int samples_ {0};
  int warmup_ {0};
  int sent_ {0};
  std::string csv_path_;
  std::vector<std::pair<int, double>> rtts_ms_;
  std::promise<void> done_promise_;
  std::shared_future<void> done_future_ {done_promise_.get_future().share()};
};

class LatencyPong : public rclcpp::Node
{
public:
  explicit LatencyPong(const rclcpp::NodeOptions & options)
  : Node("latency_pong", options)
  {
    const rclcpp::QoS qos = stats::qos_from_parameters(*this);
    publisher_ = create_publisher<sensor_msgs::msg::Image>("/pong", qos);
    // UniquePtr + std::move: con intra-proceso, el MISMO objeto que creó el
    // ping vuelve al ping sin una sola copia de la carga útil.
    subscription_ = create_subscription<sensor_msgs::msg::Image>(
      "/ping", qos,
      [this](sensor_msgs::msg::Image::UniquePtr msg) {publisher_->publish(std::move(msg));});
  }

private:
  rclcpp::Publisher<sensor_msgs::msg::Image>::SharedPtr publisher_;
  rclcpp::Subscription<sensor_msgs::msg::Image>::SharedPtr subscription_;
};

int main(int argc, char ** argv)
{
  // init() devuelve los argumentos que no son de ROS: ahí buscamos --no-intra.
  const auto args = rclcpp::init_and_remove_ros_arguments(argc, argv);
  const bool intra = std::find(args.begin(), args.end(), "--no-intra") == args.end();
  const auto options = rclcpp::NodeOptions().use_intra_process_comms(intra);

  auto ping = std::make_shared<LatencyPing>(options);
  auto pong = std::make_shared<LatencyPong>(options);
  // Un solo executor para los dos nodos: así están en el mismo proceso y en
  // el mismo hilo, como dos componentes cargados en un contenedor.
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(ping);
  executor.add_node(pong);
  executor.spin_until_future_complete(ping->done());
  rclcpp::shutdown();
  return 0;
}
