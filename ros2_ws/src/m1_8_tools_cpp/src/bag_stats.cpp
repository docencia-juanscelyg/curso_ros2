// Estadísticas de un topic sensor_msgs/Range leído de un bag (módulo 1.8, C++).
//
// Qué hace
//   Abre un bag de rosbag2, lee SOLO los mensajes del topic indicado (/range por
//   defecto), los deserializa como sensor_msgs/msg/Range y escribe: número de
//   mensajes, duración (del primero al último) y rango mínimo, máximo y medio.
//   Mismo comportamiento y misma salida que la versión Python.
//
//   Es un programa de análisis offline: no crea ningún nodo ni necesita que haya
//   nada en marcha. Por eso no llama a rclcpp::init ni a rclcpp::spin.
//
// Conceptos de ROS 2 que demuestra
//   - rosbag2_cpp::Reader: abrir un bag, filtrar topics y leer en orden.
//   - Metadatos del bag (get_all_topics_and_types).
//   - Deserialización CDR con rclcpp::Serialization<T>.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m1_8_tools_cpp
//   source install/setup.bash
//   ros2 run m1_8_tools_cpp bag_stats range_bag
//   ros2 run m1_8_tools_cpp bag_stats range_bag --topic /robot1/front_range
//
// Documentación oficial
//   - Leer un bag desde C++:
//     https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Reading-From-A-Bag-File-CPP.html
//   - Grabar y reproducir:
//     https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.html

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <exception>
#include <limits>
#include <map>
#include <string>

#include "rclcpp/serialization.hpp"
#include "rclcpp/serialized_message.hpp"
#include "rosbag2_cpp/reader.hpp"
#include "rosbag2_storage/storage_filter.hpp"
#include "sensor_msgs/msg/range.hpp"

static const char * kExpectedType = "sensor_msgs/msg/Range";

int main(int argc, char ** argv)
{
  // --- Argumentos ----------------------------------------------------------------
  // Igual que en Python: <bag> [--topic <nombre>]. No es un nodo, así que no
  // usamos parámetros de ROS sino argumentos normales de línea de comandos.
  if (argc < 2) {
    std::printf("Uso: bag_stats <bag> [--topic <topic>]\n");
    return 1;
  }
  const std::string bag = argv[1];
  std::string topic = "/range";
  if (argc >= 4 && std::string(argv[2]) == "--topic") {
    topic = argv[3];
  }

  // --- Abrir el bag ------------------------------------------------------------
  // open(uri) deduce el formato de almacenamiento (mcap o sqlite3) a partir de
  // metadata.yaml. Si la ruta no existe, lanza una excepción: la capturamos
  // para dar un mensaje claro en vez de un "terminate called...".
  rosbag2_cpp::Reader reader;
  try {
    reader.open(bag);
  } catch (const std::exception & e) {
    std::printf("No se pudo abrir el bag '%s': %s\n", bag.c_str(), e.what());
    return 1;
  }

  // --- Comprobar que el topic existe y es del tipo esperado ------------------
  // ERROR TÍPICO: deserializar con un tipo distinto del grabado. No siempre
  // falla: puede devolver valores sin sentido sin avisar.
  std::map<std::string, std::string> types;
  for (const auto & t : reader.get_all_topics_and_types()) {
    types[t.name] = t.type;
  }
  if (types.count(topic) == 0) {
    // std::map ya está ordenado por nombre: la lista sale igual que el
    // sorted() de Python, con el mismo formato ['/a', '/b'].
    std::string names;
    for (const auto & entry : types) {
      names += (names.empty() ? "'" : ", '") + entry.first + "'";
    }
    std::printf("El topic %s no está en el bag. Topics: [%s]\n", topic.c_str(), names.c_str());
    return 1;
  }
  if (types[topic] != kExpectedType) {
    std::printf("%s es de tipo %s, no %s\n", topic.c_str(), types[topic].c_str(), kExpectedType);
    return 1;
  }

  // --- Leer solo nuestro topic ---------------------------------------------------
  rosbag2_storage::StorageFilter filter;
  filter.topics = {topic};
  reader.set_filter(filter);

  // rclcpp::Serialization<T> sabe convertir bytes CDR <-> mensaje de tipo T.
  rclcpp::Serialization<sensor_msgs::msg::Range> serialization;
  size_t count = 0;
  double sum = 0.0;
  double min_range = std::numeric_limits<double>::max();
  double max_range = std::numeric_limits<double>::lowest();
  int64_t first_ns = 0;
  int64_t last_ns = 0;

  while (reader.has_next()) {
    // read_next() devuelve un shared_ptr<SerializedBagMessage> con los bytes,
    // el nombre del topic y los tiempos de recepción y publicación [ns].
    auto bag_msg = reader.read_next();
    // SerializedMessage envuelve los bytes para poder deserializarlos.
    rclcpp::SerializedMessage serialized(*bag_msg->serialized_data);
    sensor_msgs::msg::Range msg;
    serialization.deserialize_message(&serialized, &msg);

    ++count;
    sum += msg.range;
    min_range = std::min(min_range, static_cast<double>(msg.range));
    max_range = std::max(max_range, static_cast<double>(msg.range));
    if (first_ns == 0) {
      first_ns = bag_msg->recv_timestamp;
    }
    last_ns = bag_msg->recv_timestamp;
  }

  // --- Resultado ---------------------------------------------------------------------
  if (count == 0) {
    std::printf("El topic %s no tiene mensajes\n", topic.c_str());
    return 1;
  }
  std::printf("Bag: %s\n", bag.c_str());
  std::printf("Topic: %s (%s)\n", topic.c_str(), kExpectedType);
  std::printf("Mensajes: %zu\n", count);
  std::printf("Duración: %.2f s\n", static_cast<double>(last_ns - first_ns) * 1e-9);
  std::printf("Rango mínimo: %.3f m\n", min_range);
  std::printf("Rango máximo: %.3f m\n", max_range);
  std::printf("Rango medio: %.3f m\n", sum / static_cast<double>(count));
  return 0;
}
