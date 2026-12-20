// Distancia recorrida por la tortuga, calculada desde un bag (solución 1.8, ej. 3, C++).
//
// Qué hace
//   Lee de un bag las poses turtlesim_msgs/msg/Pose (topic /turtle1/pose por
//   defecto) y suma la distancia euclídea entre poses consecutivas. Escribe
//   también el desplazamiento en línea recta, la duración y la velocidad media.
//   Misma salida que la versión Python.
//
// Conceptos de ROS 2 que demuestra
//   - rosbag2_cpp::Reader con filtro de topics.
//   - rclcpp::Serialization<T> para deserializar.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m1_8_ej3_distance_cpp
//   source install/setup.bash
//   ros2 run m1_8_ej3_distance_cpp bag_distance turtle_bag
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Reading-From-A-Bag-File-CPP.html

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <exception>
#include <map>
#include <optional>
#include <string>

#include "rclcpp/serialization.hpp"
#include "rclcpp/serialized_message.hpp"
#include "rosbag2_cpp/reader.hpp"
#include "rosbag2_storage/storage_filter.hpp"
#include "turtlesim_msgs/msg/pose.hpp"

static const char * kExpectedType = "turtlesim_msgs/msg/Pose";

int main(int argc, char ** argv)
{
  if (argc < 2) {
    std::printf("Uso: bag_distance <bag> [--topic <topic>]\n");
    return 1;
  }
  const std::string bag = argv[1];
  std::string topic = "/turtle1/pose";
  if (argc >= 4 && std::string(argv[2]) == "--topic") {
    topic = argv[3];
  }

  rosbag2_cpp::Reader reader;
  try {
    reader.open(bag);
  } catch (const std::exception & e) {
    std::printf("No se pudo abrir el bag '%s': %s\n", bag.c_str(), e.what());
    return 1;
  }

  // Buscamos el topic en los metadatos y comprobamos su tipo.
  // std::map ordena por nombre, como el sorted() de Python.
  std::map<std::string, std::string> types;
  for (const auto & t : reader.get_all_topics_and_types()) {
    types[t.name] = t.type;
  }
  auto it = types.find(topic);
  if (it == types.end() || it->second != kExpectedType) {
    std::string names;
    for (const auto & entry : types) {
      names += (names.empty() ? "'" : ", '") + entry.first + "'";
    }
    std::printf(
      "%s no está en el bag o no es %s. Topics: [%s]\n", topic.c_str(), kExpectedType,
      names.c_str());
    return 1;
  }
  rosbag2_storage::StorageFilter filter;
  filter.topics = {topic};
  reader.set_filter(filter);

  rclcpp::Serialization<turtlesim_msgs::msg::Pose> serialization;
  // std::optional expresa "todavía no hay pose", como None en Python.
  std::optional<turtlesim_msgs::msg::Pose> first, prev;
  size_t count = 0;
  double distance = 0.0;
  int64_t first_ns = 0;
  int64_t last_ns = 0;

  while (reader.has_next()) {
    auto bag_msg = reader.read_next();
    rclcpp::SerializedMessage serialized(*bag_msg->serialized_data);
    turtlesim_msgs::msg::Pose pose;
    serialization.deserialize_message(&serialized, &pose);

    if (prev) {
      // Tramo desde la pose anterior (turtlesim publica la pose a ~62 Hz).
      // ERROR TÍPICO: calcular solo la distancia entre la primera y la última
      // pose. Eso es el desplazamiento, no la distancia recorrida: una vuelta
      // completa daría casi 0.
      distance += std::hypot(pose.x - prev->x, pose.y - prev->y);
    } else {
      first = pose;
      first_ns = bag_msg->recv_timestamp;
    }
    prev = pose;
    last_ns = bag_msg->recv_timestamp;
    ++count;
  }

  if (!first) {
    std::printf("El topic %s no tiene mensajes\n", topic.c_str());
    return 1;
  }
  const double duration = static_cast<double>(last_ns - first_ns) * 1e-9;
  std::printf("Poses leídas: %zu\n", count);
  std::printf("Duración: %.2f s\n", duration);
  std::printf("Distancia recorrida: %.3f\n", distance);
  std::printf(
    "Desplazamiento en línea recta: %.3f\n",
    std::hypot(prev->x - first->x, prev->y - first->y));
  if (duration > 0.0) {
    std::printf("Velocidad media: %.3f por segundo\n", distance / duration);
  }
  return 0;
}
