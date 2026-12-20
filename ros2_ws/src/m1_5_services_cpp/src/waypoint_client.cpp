// Cliente del servicio /get_waypoint (módulo 1.5, versión C++).
//
// Qué hace
//   Recibe el nombre de un punto de interés como argumento, espera a que el
//   servicio /get_waypoint esté disponible, le envía la petición de forma
//   ASÍNCRONA y escribe la respuesta. Después termina.
//
// Conceptos de ROS 2 que demuestra
//   - Cliente de servicio: create_client<Tipo>(nombre) y wait_for_service.
//   - async_send_request: devuelve un future (un "resultado que llegará").
//   - rclcpp::spin_until_future_complete: hace spin hasta que llega la respuesta.
//   - rclcpp::remove_ros_arguments: separa nuestros argumentos de los de ROS.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-up-to m1_5_services_cpp
//   source install/setup.bash
//   ros2 run m1_5_services_cpp waypoint_server          (terminal 1)
//   ros2 run m1_5_services_cpp waypoint_client kitchen  (terminal 2)
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Cpp-Service-And-Client.html

#include <chrono>
#include <memory>
#include <string>
#include <vector>

#include "curso_interfaces/srv/get_waypoint.hpp"
#include "rclcpp/rclcpp.hpp"

using namespace std::chrono_literals;

class WaypointClient : public rclcpp::Node
{
public:
  using GetWaypoint = curso_interfaces::srv::GetWaypoint;

  WaypointClient()
  : Node("waypoint_client")
  {
    // El tipo y el nombre deben coincidir EXACTAMENTE con los del servidor.
    // ERROR TÍPICO: un nombre mal escrito hace que wait_for_service no termine.
    client_ = this->create_client<GetWaypoint>("/get_waypoint");
  }

  // Espera a que el servidor aparezca en el grafo (máximo 5 intentos de 1 s).
  bool wait_for_server()
  {
    for (int i = 0; i < 5; ++i) {
      if (client_->wait_for_service(1s)) {
        return true;
      }
      // Si se pulsa Ctrl+C durante la espera, rclcpp::ok() pasa a false.
      if (!rclcpp::ok()) {
        return false;
      }
      RCLCPP_INFO(this->get_logger(), "Esperando al servicio /get_waypoint...");
    }
    return false;
  }

  // Envía la petición de forma asíncrona y espera la respuesta (máx. 5 s).
  GetWaypoint::Response::SharedPtr request_waypoint(const std::string & name)
  {
    auto request = std::make_shared<GetWaypoint::Request>();
    request->name = name;
    // async_send_request vuelve INMEDIATAMENTE con un future. La respuesta la
    // procesa el executor durante el spin, por eso usamos
    // spin_until_future_complete. Necesitamos el SharedPtr del propio nodo:
    // shared_from_this() lo obtiene (por eso el nodo se crea con make_shared).
    auto future = client_->async_send_request(request);
    auto code = rclcpp::spin_until_future_complete(this->shared_from_this(), future, 5s);
    if (code != rclcpp::FutureReturnCode::SUCCESS) {
      RCLCPP_ERROR(this->get_logger(), "El servidor no respondió en 5 s");
      return nullptr;
    }
    return future.get();
  }

private:
  rclcpp::Client<GetWaypoint>::SharedPtr client_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // remove_ros_arguments devuelve solo nuestros argumentos: [programa, nombre].
  std::vector<std::string> args = rclcpp::remove_ros_arguments(argc, argv);
  const std::string name = args.size() > 1 ? args[1] : "kitchen";

  auto node = std::make_shared<WaypointClient>();
  if (!node->wait_for_server()) {
    RCLCPP_ERROR(node->get_logger(), "El servicio /get_waypoint no está disponible");
  } else if (auto response = node->request_waypoint(name)) {
    if (response->found) {
      RCLCPP_INFO(
        node->get_logger(), "%s: x=%.2f, y=%.2f", name.c_str(),
        response->position.x, response->position.y);
    } else {
      RCLCPP_WARN(node->get_logger(), "No encontrado: %s", response->message.c_str());
    }
  }
  rclcpp::shutdown();
  return 0;
}
