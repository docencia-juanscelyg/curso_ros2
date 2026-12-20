// Suscriptor que calcula estadísticas de un sensor de distancia (módulo 1.3, C++).
//
// Qué hace
//   Se suscribe a /range y, cada 10 mensajes, escribe la media, el mínimo y el
//   máximo de esas lecturas. Es el segundo suscriptor del mismo topic.
//
// Conceptos de ROS 2 que demuestra
//   - Un topic con N suscriptores (1 publicador -> topic -> N suscriptores).
//   - Callback que recibe un ConstSharedPtr.
//   - Estado interno en el nodo entre callbacks.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m1_3_topics_cpp
//   source install/setup.bash
//   ros2 run m1_3_topics_cpp range_sensor        # en otra terminal
//   ros2 run m1_3_topics_cpp range_stats
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html

#include <algorithm>
#include <memory>
#include <numeric>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/range.hpp"

// Número de lecturas por bloque de estadísticas.
constexpr std::size_t kWindowSize = 10;

class RangeStats : public rclcpp::Node
{
public:
  RangeStats()
  : Node("range_stats")
  {
    readings_.reserve(kWindowSize);
    // Aquí el callback recibe un ConstSharedPtr (shared_ptr<const Range>), la
    // otra firma habitual. Se accede a los campos con "->".
    subscription_ = this->create_subscription<sensor_msgs::msg::Range>(
      "/range", 10,
      [this](sensor_msgs::msg::Range::ConstSharedPtr msg) {this->range_callback(msg);});
    RCLCPP_INFO(
      this->get_logger(), "Calculando estadísticas de /range cada %zu mensajes", kWindowSize);
  }

private:
  void range_callback(sensor_msgs::msg::Range::ConstSharedPtr msg)
  {
    readings_.push_back(msg->range);
    if (readings_.size() < kWindowSize) {
      return;
    }
    const double mean = std::accumulate(readings_.begin(), readings_.end(), 0.0) /
      static_cast<double>(readings_.size());
    const auto [min_it, max_it] = std::minmax_element(readings_.begin(), readings_.end());
    RCLCPP_INFO(
      this->get_logger(), "Últimas %zu lecturas: media=%.2f m, mín=%.2f m, máx=%.2f m",
      kWindowSize, mean, static_cast<double>(*min_it), static_cast<double>(*max_it));
    // Empezamos un bloque nuevo.
    readings_.clear();
  }

  rclcpp::Subscription<sensor_msgs::msg::Range>::SharedPtr subscription_;
  // Estado del nodo: lecturas del bloque actual.
  std::vector<float> readings_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<RangeStats>());
  rclcpp::shutdown();
  return 0;
}
