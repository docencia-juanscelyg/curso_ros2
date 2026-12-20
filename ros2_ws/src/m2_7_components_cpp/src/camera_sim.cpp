// Cámara simulada escrita como componente (módulo 2.7, C++).
//
// Qué hace
//   Publica imágenes sensor_msgs/msg/Image de 640x480 (rgb8) a 30 Hz en el
//   topic relativo image_raw. Cada imagen es de un gris uniforme que cambia
//   con el número de imagen, para que el procesador tenga algo que medir.
//   Cada 30 imágenes escribe la dirección de memoria del mensaje publicado.
//
// Conceptos de ROS 2 que demuestra
//   - Nodo como componente: constructor con rclcpp::NodeOptions y registro
//     con RCLCPP_COMPONENTS_REGISTER_NODE.
//   - Publicar un std::unique_ptr: con comunicación intra-proceso, el mensaje
//     pasa al suscriptor SIN copiarse (cero-copia).
//   - Sello de tiempo en el header para medir la latencia extremo a extremo.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m2_7_components_cpp
//   source install/setup.bash
//   ros2 run m2_7_components_cpp camera_sim                       # proceso propio
//   ros2 launch m2_7_components_cpp composed.launch.py            # en un contenedor
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Writing-a-Composable-Node.html
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/intra-process/Intra-Process-Communication.html

#include <chrono>
#include <cstdint>
#include <memory>
#include <utility>

#include "rclcpp/rclcpp.hpp"
#include "rclcpp_components/register_node_macro.hpp"
#include "sensor_msgs/msg/image.hpp"

namespace m2_7_components_cpp
{

class CameraSim : public rclcpp::Node
{
public:
  // --- Constructor de componente ---------------------------------------------
  // Un componente DEBE tener un constructor que reciba const rclcpp::NodeOptions &.
  // Por él llegan los parámetros, los remapeos y la opción
  // use_intra_process_comms que fija el contenedor (o el launch).
  // ERROR TÍPICO: escribir CameraSim() sin NodeOptions, como en un nodo
  // normal; compila, pero RCLCPP_COMPONENTS_REGISTER_NODE da un error de
  // plantilla larguísimo porque no encuentra ese constructor.
  explicit CameraSim(const rclcpp::NodeOptions & options)
  : Node("camera_sim", options)
  {
    width_ = static_cast<uint32_t>(this->declare_parameter<int>("width", 640));
    height_ = static_cast<uint32_t>(this->declare_parameter<int>("height", 480));
    const double rate_hz = this->declare_parameter<double>("rate_hz", 30.0);

    // Profundidad 5: si el procesador se retrasa, preferimos descartar imágenes
    // viejas a acumular segundos de vídeo en memoria (cada una ocupa ~0,9 MB).
    publisher_ = this->create_publisher<sensor_msgs::msg::Image>("image_raw", 5);

    // La lambda captura [this] para llamar al método miembro; es más legible
    // que std::bind(&CameraSim::publish_frame, this) y el compilador la optimiza igual.
    timer_ = this->create_wall_timer(
      std::chrono::duration<double>(1.0 / rate_hz), [this]() {this->publish_frame();});

    RCLCPP_INFO(
      this->get_logger(), "camera_sim: %ux%u a %.1f Hz en %s (intra-proceso: %s)",
      width_, height_, rate_hz, publisher_->get_topic_name(),
      options.use_intra_process_comms() ? "sí" : "no");
  }

private:
  void publish_frame()
  {
    // --- Mensaje en un unique_ptr ------------------------------------------
    // Creamos la imagen en el montón y la entregamos con std::move. Con
    // intra-proceso activo, rclcpp pasa ESTE mismo bloque de memoria al
    // suscriptor: no hay serialización ni copia de los 921 600 bytes.
    // ERROR TÍPICO: publicar un mensaje por valor (publish(msg)); rclcpp tiene
    // que copiarlo dentro de un unique_ptr y se pierde la ventaja.
    auto msg = std::make_unique<sensor_msgs::msg::Image>();
    msg->header.stamp = this->now();
    msg->header.frame_id = "camera_link";
    msg->width = width_;
    msg->height = height_;
    msg->encoding = "rgb8";
    msg->step = width_ * 3;
    const auto gray = static_cast<uint8_t>(count_ % 256);
    msg->data.assign(static_cast<size_t>(msg->step) * height_, gray);

    ++count_;
    if (count_ % kReportEvery == 0) {
      // Dirección del mensaje ANTES de publicarlo: después de std::move,
      // msg ya no apunta a nada.
      RCLCPP_INFO(
        this->get_logger(), "Imagen #%lu publicada desde la dirección %p",
        static_cast<unsigned long>(count_), static_cast<void *>(msg.get()));
    }
    publisher_->publish(std::move(msg));
  }

  static constexpr uint64_t kReportEvery = 30;
  uint32_t width_{640};
  uint32_t height_{480};
  uint64_t count_{0};
  rclcpp::Publisher<sensor_msgs::msg::Image>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
};

}  // namespace m2_7_components_cpp

// Registro del componente: crea una fábrica que class_loader puede encontrar
// por el nombre "m2_7_components_cpp::CameraSim". Debe ir en el .cpp (una vez)
// y fuera de cualquier namespace.
RCLCPP_COMPONENTS_REGISTER_NODE(m2_7_components_cpp::CameraSim)
