// map_publisher.cpp — Publica un mapa una sola vez con durabilidad
// TRANSIENT_LOCAL (módulo 2.4, C++).
//
// Qué hace:
//   Construye un nav_msgs/msg/OccupancyGrid pequeño (20 x 20 celdas de 0.1 m,
//   paredes en el borde y un obstáculo en el centro), lo publica UNA vez en
//   /map y se queda vivo. Como el publicador es TRANSIENT_LOCAL, el middleware
//   guarda el último mensaje y se lo entrega a cualquier suscriptor que llegue
//   después, siempre que también pida TRANSIENT_LOCAL.
//
// Conceptos de ROS 2 que demuestra:
//   - Durabilidad TRANSIENT_LOCAL (mensajes "con memoria", como los antiguos
//     topics latched de ROS 1).
//   - Mensajes de mapa OccupancyGrid.
//
// Cómo compilarlo y ejecutarlo:
//   colcon build --symlink-install --packages-select m2_4_qos_cpp
//   source install/setup.bash
//   ros2 run m2_4_qos_cpp map_publisher
//   # Un rato después, en otra terminal:
//   ros2 topic echo --once --qos-durability transient_local /map nav_msgs/msg/OccupancyGrid
//
// Documentación oficial:
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html

#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <memory>
#include <vector>

#include "nav_msgs/msg/occupancy_grid.hpp"
#include "rclcpp/rclcpp.hpp"

constexpr int8_t FREE = 0;
constexpr int8_t OCCUPIED = 100;

// Devuelve las celdas (fila a fila) con paredes en el borde y un bloque central.
std::vector<int8_t> build_map(int width, int height)
{
  std::vector<int8_t> cells;
  cells.reserve(static_cast<size_t>(width * height));
  for (int row = 0; row < height; ++row) {
    for (int col = 0; col < width; ++col) {
      const bool border = row == 0 || row == height - 1 || col == 0 || col == width - 1;
      const bool center = std::abs(row - height / 2) <= 1 && std::abs(col - width / 2) <= 1;
      cells.push_back((border || center) ? OCCUPIED : FREE);
    }
  }
  return cells;
}

class MapPublisher : public rclcpp::Node
{
public:
  MapPublisher()
  : Node("map_publisher")
  {
    // Los parámetros enteros de ROS 2 son de 64 bits: convertimos a int.
    const int width = static_cast<int>(declare_parameter<int64_t>("width", 20));
    const int height = static_cast<int>(declare_parameter<int64_t>("height", 20));
    const auto resolution = declare_parameter<double>("resolution", 0.1);

    // --- QoS del mapa --------------------------------------------------------
    // Es el perfil que usa map_server de Nav2: RELIABLE (el mapa no puede
    // llegar a medias), TRANSIENT_LOCAL (quien llegue tarde lo recibe igual) y
    // profundidad 1 (solo interesa el último mapa).
    const auto qos = rclcpp::QoS(rclcpp::KeepLast(1)).reliable().transient_local();
    publisher_ = create_publisher<nav_msgs::msg::OccupancyGrid>("/map", qos);

    nav_msgs::msg::OccupancyGrid msg;
    msg.header.frame_id = "map";
    msg.header.stamp = now();
    msg.info.resolution = static_cast<float>(resolution);
    msg.info.width = static_cast<uint32_t>(width);
    msg.info.height = static_cast<uint32_t>(height);
    // El origen es la esquina inferior izquierda de la celda (0, 0).
    msg.info.origin.position.x = -width * resolution / 2.0;
    msg.info.origin.position.y = -height * resolution / 2.0;
    msg.info.origin.orientation.w = 1.0;
    msg.data = build_map(width, height);

    // Publicamos una sola vez, en el constructor: no hace falta timer.
    publisher_->publish(msg);
    const auto occupied = std::count(msg.data.begin(), msg.data.end(), OCCUPIED);
    RCLCPP_INFO(
      get_logger(),
      "Mapa publicado una vez en /map: %dx%d celdas de %.2f m (%td ocupadas), TRANSIENT_LOCAL",
      width, height, resolution, occupied);
    // ERROR TÍPICO: terminar el programa justo después de publicar. El mensaje
    // "guardado" vive en el publicador: si el nodo muere, los suscriptores que
    // lleguen después ya no recibirán nada. Por eso main() sigue haciendo spin.
  }

private:
  rclcpp::Publisher<nav_msgs::msg::OccupancyGrid>::SharedPtr publisher_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<MapPublisher>());
  rclcpp::shutdown();
  return 0;
}
