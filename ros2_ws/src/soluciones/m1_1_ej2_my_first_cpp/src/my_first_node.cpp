// Primer nodo de un paquete C++ creado con ros2 pkg create (solución 1.1, ejercicio 2).
//
// Qué hace
//   El nodo "my_first_node" saluda una vez y termina. Es el contenido mínimo de
//   un paquete ament_cmake que se puede compilar con colcon y ejecutar con ros2 run.
//
// Conceptos de ROS 2 que demuestra
//   - Paquete ament_cmake generado con
//     ros2 pkg create --build-type ament_cmake --node-name my_first_node ...
//   - add_executable + install(TARGETS ...) en CMakeLists.txt.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m1_1_ej2_my_first_cpp
//   source install/setup.bash
//   ros2 run m1_1_ej2_my_first_cpp my_first_node
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Creating-Your-First-ROS2-Package.html

#include <memory>

#include "rclcpp/rclcpp.hpp"

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // Para un nodo tan simple no hace falta una clase: basta con crear un
  // rclcpp::Node. En cuanto haya timers o suscripciones, conviene una clase
  // propia (ver módulo 1.2). Siempre con make_shared (shared_ptr).
  auto node = std::make_shared<rclcpp::Node>("my_first_node");
  RCLCPP_INFO(node->get_logger(), "¡Hola desde mi primer paquete C++!");
  rclcpp::shutdown();
  return 0;
}
