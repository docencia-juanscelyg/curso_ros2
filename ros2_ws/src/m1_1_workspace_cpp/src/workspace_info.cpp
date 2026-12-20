// Nodo que muestra cómo encuentra ROS 2 los paquetes (módulo 1.1, versión C++).
//
// Qué hace
//   Al arrancar, el nodo "workspace_info" escribe en el log:
//   1. El share directory de su propio paquete (m1_1_workspace_cpp), en el overlay.
//   2. El share directory de std_msgs, en el underlay (/opt/ros/rolling).
//   3. Las capas de AMENT_PREFIX_PATH en el orden en que se consultan.
//   Después termina: no necesita spin porque no tiene callbacks.
//
// Conceptos de ROS 2 que demuestra
//   - Workspace, underlay y overlay.
//   - El índice de recursos de ament (ament index) con ament_index_cpp.
//   - Variable de entorno AMENT_PREFIX_PATH, que rellenan los setup.bash.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m1_1_workspace_cpp
//   source install/setup.bash
//   ros2 run m1_1_workspace_cpp workspace_info
//
// Documentación oficial
//   - Workspace:
//     https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Creating-A-Workspace/Creating-A-Workspace.html
//   - colcon:
//     https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Colcon-Tutorial.html

// --- Cabeceras ---------------------------------------------------------------
#include <filesystem>
#include <memory>
#include <string>

// En Rolling, ament_index_cpp ofrece get_package_share_path(), que devuelve un
// std::filesystem::path. La cabecera antigua get_package_share_directory.hpp
// (que devolvía std::string) ya no se instala: muchos tutoriales antiguos la usan.
// PackageNotFoundError se declara en get_package_prefix.hpp (get_package_share_path.hpp
// la menciona pero no la incluye).
#include "ament_index_cpp/get_package_prefix.hpp"
#include "ament_index_cpp/get_package_share_path.hpp"
#include "ament_index_cpp/get_search_paths.hpp"
#include "rclcpp/rclcpp.hpp"

// --- Definición del nodo -------------------------------------------------------
class WorkspaceInfo : public rclcpp::Node
{
public:
  // Mismo nombre de nodo que en la versión Python, para poder comparar.
  WorkspaceInfo()
  : Node("workspace_info")
  {
  }

  // Escribe en el log la información del entorno y vuelve.
  void report()
  {
    // --- 1 y 2: share directory de un paquete del overlay y de otro del underlay
    // El share directory contiene package.xml, launch files, configuración...
    // ERROR TÍPICO: escribir rutas absolutas como "/home/yo/ros2_ws/src/...".
    // Funcionan en tu equipo y fallan en cualquier otro (o tras instalar).
    for (const std::string package : {"m1_1_workspace_cpp", "std_msgs"}) {
      try {
        const std::filesystem::path share = ament_index_cpp::get_package_share_path(package);
        RCLCPP_INFO(
          this->get_logger(), "share de %s: %s", package.c_str(), share.c_str());
      } catch (const ament_index_cpp::PackageNotFoundError &) {
        // Ocurre si el paquete no está en ninguna capa activada.
        RCLCPP_ERROR(
          this->get_logger(), "No encuentro el paquete %s: ¿hiciste source?", package.c_str());
      }
    }

    // --- 3: capas del entorno, en orden de búsqueda -------------------------
    // Cada `source .../setup.bash` añade su capa DELANTE de las anteriores; por
    // eso la última que activas (tu overlay) es la primera que se consulta.
    const auto layers = ament_index_cpp::get_searcheable_paths();
    RCLCPP_INFO(
      this->get_logger(), "AMENT_PREFIX_PATH tiene %zu capas (se buscan en este orden):",
      layers.size());
    size_t index = 1;
    for (const auto & layer : layers) {
      RCLCPP_INFO(this->get_logger(), "  %zu. %s", index++, layer.c_str());
    }
  }
};

// --- Punto de entrada ----------------------------------------------------------
int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // std::make_shared devuelve un std::shared_ptr<WorkspaceInfo>: rclcpp espera
  // que los nodos vivan en memoria dinámica gestionada por shared_ptr.
  auto node = std::make_shared<WorkspaceInfo>();
  // No llamamos a rclcpp::spin(): el nodo no tiene timers ni suscripciones,
  // así que hace su trabajo y termina.
  node->report();
  rclcpp::shutdown();
  return 0;
}
