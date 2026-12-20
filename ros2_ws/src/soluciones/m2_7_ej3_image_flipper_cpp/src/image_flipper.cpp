// image_flipper: componente que voltea la imagen sin copiarla (solución 2.7,
// ejercicio 3).
//
// Qué hace
//   Se suscribe a image_raw, voltea la imagen verticalmente EN EL SITIO y la
//   publica en image_flipped. Con intra-proceso, el mismo objeto pasa de la
//   cámara al volteador y de este al procesador: cero copias en toda la cadena.
//
// Conceptos que demuestra
//   - Un componente que recibe un unique_ptr, lo modifica y lo reenvía con
//     std::move: la forma de encadenar etapas sin copias.
//   - Reutilizar componentes de otro paquete en el mismo contenedor.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-up-to m2_7_ej3_image_flipper_cpp
//   source install/setup.bash
//   ros2 launch m2_7_ej3_image_flipper_cpp flip_chain.launch.py
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/intra-process/Intra-Process-Communication.html

#include <cstdint>
#include <memory>
#include <utility>

#include "m2_7_ej3_image_flipper_cpp/flip.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_components/register_node_macro.hpp"
#include "sensor_msgs/msg/image.hpp"

namespace m2_7_ej3_image_flipper_cpp
{

class ImageFlipper : public rclcpp::Node
{
public:
  // Constructor con NodeOptions: obligatorio para ser un componente.
  explicit ImageFlipper(const rclcpp::NodeOptions & options)
  : Node("image_flipper", options)
  {
    publisher_ = this->create_publisher<sensor_msgs::msg::Image>("image_flipped", 5);

    // Lambda en lugar de std::bind: más legible y el compilador comprueba
    // la firma. UniquePtr: el callback recibe la propiedad del mensaje y
    // puede modificarlo y reenviarlo sin copiarlo.
    subscription_ = this->create_subscription<sensor_msgs::msg::Image>(
      "image_raw", 5,
      [this](sensor_msgs::msg::Image::UniquePtr msg) {this->on_image(std::move(msg));});

    RCLCPP_INFO(
      this->get_logger(), "image_flipper: %s -> %s (intra-proceso: %s)",
      subscription_->get_topic_name(), publisher_->get_topic_name(),
      options.use_intra_process_comms() ? "sí" : "no");
  }

private:
  void on_image(sensor_msgs::msg::Image::UniquePtr msg)
  {
    flip_vertical(msg->data, msg->height, msg->step);
    // El sello de tiempo NO se toca: así el procesador mide la latencia de
    // toda la cadena (cámara → volteo → procesado).
    ++count_;
    if (count_ % kReportEvery == 0) {
      RCLCPP_INFO(
        this->get_logger(), "Imagen #%lu volteada en %p",
        static_cast<unsigned long>(count_), static_cast<void *>(msg.get()));
    }
    // ERROR TÍPICO: publicar *msg (por valor) o crear un mensaje nuevo y
    // copiar los datos. Funciona, pero rompe la cadena sin copias.
    publisher_->publish(std::move(msg));
  }

  static constexpr uint64_t kReportEvery = 30;
  uint64_t count_{0};
  rclcpp::Publisher<sensor_msgs::msg::Image>::SharedPtr publisher_;
  rclcpp::Subscription<sensor_msgs::msg::Image>::SharedPtr subscription_;
};

}  // namespace m2_7_ej3_image_flipper_cpp

RCLCPP_COMPONENTS_REGISTER_NODE(m2_7_ej3_image_flipper_cpp::ImageFlipper)
