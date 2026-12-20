// Procesador de imágenes escrito como componente (módulo 2.7, C++).
//
// Qué hace
//   Se suscribe a image_raw, calcula el brillo medio de cada imagen y la
//   latencia desde que la cámara la selló hasta que llega aquí. Cada 30
//   imágenes escribe la latencia media y máxima, y la dirección de memoria
//   del mensaje recibido: si coincide con la que escribió camera_sim, el
//   mensaje ha llegado sin copiarse (intra-proceso).
//
// Conceptos de ROS 2 que demuestra
//   - Nodo como componente (NodeOptions + RCLCPP_COMPONENTS_REGISTER_NODE).
//   - Callback que recibe un std::unique_ptr: con intra-proceso y un solo
//     suscriptor, recibe la propiedad del mensaje original.
//   - Medida de latencia con header.stamp.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m2_7_components_cpp
//   source install/setup.bash
//   ros2 run m2_7_components_cpp image_processor
//   ros2 launch m2_7_components_cpp composed.launch.py intra_process:=true
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Composition.html
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/intra-process/Intra-Process-Communication.html

#include <algorithm>
#include <cstdint>
#include <memory>
#include <numeric>

#include "rclcpp/rclcpp.hpp"
#include "rclcpp_components/register_node_macro.hpp"
#include "sensor_msgs/msg/image.hpp"

namespace m2_7_components_cpp
{

class ImageProcessor : public rclcpp::Node
{
public:
  explicit ImageProcessor(const rclcpp::NodeOptions & options)
  : Node("image_processor", options)
  {
    // --- Suscripción con unique_ptr ------------------------------------------
    // La firma del callback decide cómo entrega rclcpp el mensaje:
    //  - UniquePtr: el callback se queda con el mensaje. Con intra-proceso y un
    //    único suscriptor, es el MISMO objeto que publicó la cámara.
    //  - const Image &: rclcpp conserva la propiedad (también sin copia).
    // ERROR TÍPICO: usar std::shared_ptr<Image> a secas como argumento; en
    // Rolling esa firma está obsoleta y genera un aviso de compilación.
    subscription_ = this->create_subscription<sensor_msgs::msg::Image>(
      "image_raw", 5,
      [this](sensor_msgs::msg::Image::UniquePtr msg) {this->on_image(std::move(msg));});

    RCLCPP_INFO(
      this->get_logger(), "image_processor escuchando %s (intra-proceso: %s)",
      subscription_->get_topic_name(), options.use_intra_process_comms() ? "sí" : "no");
  }

private:
  void on_image(sensor_msgs::msg::Image::UniquePtr msg)
  {
    // Latencia: reloj de este nodo menos el sello de la cámara. Ambos usan el
    // reloj del sistema, así que la resta es válida también entre procesos.
    const double latency_ms = (this->now() - rclcpp::Time(msg->header.stamp)).seconds() * 1e3;

    // Brillo medio (0-255). std::accumulate con uint64_t para no desbordar.
    const uint64_t sum = std::accumulate(msg->data.begin(), msg->data.end(), uint64_t{0});
    const double brightness = msg->data.empty() ? 0.0 :
      static_cast<double>(sum) / static_cast<double>(msg->data.size());

    ++count_;
    latency_sum_ms_ += latency_ms;
    latency_max_ms_ = std::max(latency_max_ms_, latency_ms);

    if (count_ % kReportEvery == 0) {
      RCLCPP_INFO(
        this->get_logger(),
        "Imagen #%lu en %p | brillo %.1f | latencia media %.3f ms, máx %.3f ms",
        static_cast<unsigned long>(count_), static_cast<void *>(msg.get()), brightness,
        latency_sum_ms_ / kReportEvery, latency_max_ms_);
      latency_sum_ms_ = 0.0;
      latency_max_ms_ = 0.0;
    }
    // Al salir, msg (unique_ptr) libera la imagen: nadie más la necesita.
  }

  static constexpr uint64_t kReportEvery = 30;
  uint64_t count_{0};
  double latency_sum_ms_{0.0};
  double latency_max_ms_{0.0};
  rclcpp::Subscription<sensor_msgs::msg::Image>::SharedPtr subscription_;
};

}  // namespace m2_7_components_cpp

RCLCPP_COMPONENTS_REGISTER_NODE(m2_7_components_cpp::ImageProcessor)
