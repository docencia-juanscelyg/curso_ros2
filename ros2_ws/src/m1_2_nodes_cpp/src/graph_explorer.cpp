// Explorador del grafo de ROS 2 (módulo 1.2, versión C++).
//
// Qué hace
//   El nodo "graph_explorer" consulta cada 2 segundos la lista de nodos que ha
//   descubierto en el grafo (con su nombre completo /namespace/nombre) y escribe
//   en el log qué nodos han aparecido y cuáles han desaparecido desde la
//   consulta anterior.
//
// Conceptos de ROS 2 que demuestra
//   - Nodo: nombre, namespace y nombre completo (fully qualified name).
//   - Descubrimiento: los nodos se encuentran solos a través del middleware
//     (RMW/DDS), sin un servidor central.
//   - API del grafo: get_node_names().
//   - Logger del nodo, timers y lambdas como callbacks.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m1_2_nodes_cpp
//   source install/setup.bash
//   ros2 run m1_2_nodes_cpp graph_explorer
//   # En otra terminal: ros2 run turtlesim turtlesim_node
//
// Documentación oficial
//   - Nodos: https://docs.ros.org/en/rolling/ROS-Framework/About-Nodes.html
//   - Entender los nodos:
//     https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Understanding-ROS2-Nodes/Understanding-ROS2-Nodes.html

#include <algorithm>
#include <chrono>
#include <iterator>
#include <memory>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#include "rclcpp/rclcpp.hpp"

using namespace std::chrono_literals;

class GraphExplorer : public rclcpp::Node
{
public:
  GraphExplorer()
  : Node("graph_explorer")
  {
    // get_name() y get_namespace() devuelven el nombre y el namespace REALES
    // (después de aplicar remapeos). get_fully_qualified_name() los une.
    RCLCPP_INFO(
      this->get_logger(), "Soy %s (nombre: %s, namespace: %s)",
      this->get_fully_qualified_name(), this->get_name(), this->get_namespace());

    // --- Timer de exploración ---------------------------------------------
    // 2 s es suficiente: el descubrimiento tarda del orden de cientos de ms.
    // Lambda con [this] en lugar de std::bind(&GraphExplorer::explore, this):
    // es más legible y el compilador da mensajes de error más claros.
    timer_ = this->create_wall_timer(2s, [this]() {this->explore();});
  }

private:
  void explore()
  {
    // get_node_names() devuelve los nombres COMPLETOS (/namespace/nombre) de
    // todos los nodos que ESTE nodo ha descubierto, incluido él mismo.
    // (Python no tiene un equivalente directo: allí se usa
    // get_node_names_and_namespaces() y se unen las dos partes.)
    // ERROR TÍPICO: esperar ver un nodo justo después de arrancarlo. El
    // descubrimiento es asíncrono; por eso consultamos periódicamente.
    const std::vector<std::string> names = this->get_node_names();
    // std::set ordena y elimina duplicados, igual que el set de Python.
    const std::set<std::string> current(names.begin(), names.end());

    // Diferencias de conjuntos: lo que hay ahora y no antes, y al revés.
    std::vector<std::string> appeared;
    std::vector<std::string> disappeared;
    std::set_difference(
      current.begin(), current.end(), known_nodes_.begin(), known_nodes_.end(),
      std::back_inserter(appeared));
    std::set_difference(
      known_nodes_.begin(), known_nodes_.end(), current.begin(), current.end(),
      std::back_inserter(disappeared));

    for (const auto & node_name : appeared) {
      RCLCPP_INFO(this->get_logger(), "+ aparece    %s", node_name.c_str());
    }
    for (const auto & node_name : disappeared) {
      RCLCPP_INFO(this->get_logger(), "- desaparece %s", node_name.c_str());
    }
    if (!appeared.empty() || !disappeared.empty()) {
      // Construimos la lista con el mismo formato que la versión Python.
      std::ostringstream list;
      list << "[";
      for (auto it = current.begin(); it != current.end(); ++it) {
        list << (it == current.begin() ? "" : ", ") << "'" << *it << "'";
      }
      list << "]";
      RCLCPP_INFO(
        this->get_logger(), "Nodos en el grafo (%zu): %s", current.size(), list.str().c_str());
    }

    known_nodes_ = current;
  }

  // Miembros: el timer debe vivir tanto como el nodo (ver módulo 0).
  rclcpp::TimerBase::SharedPtr timer_;
  // Nombres vistos en la consulta anterior. Vacío al principio: la primera
  // consulta muestra todos los nodos como "nuevos".
  std::set<std::string> known_nodes_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<GraphExplorer>());
  rclcpp::shutdown();
  return 0;
}
