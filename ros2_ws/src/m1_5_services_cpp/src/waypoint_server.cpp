// Servidor del servicio /get_waypoint (módulo 1.5, versión C++).
//
// Qué hace
//   Ofrece el servicio /get_waypoint (curso_interfaces/srv/GetWaypoint). Cuando
//   otro nodo le pregunta por un punto de interés con nombre ("kitchen", "door",
//   "charger"), responde con su posición en el mapa. Si el nombre no existe,
//   responde found = false y un mensaje explicativo.
//
// Conceptos de ROS 2 que demuestra
//   - Servidor de servicio: create_service<Tipo>(nombre, callback).
//   - Firma del callback: (petición const, respuesta) como shared_ptr.
//   - Uso de una interfaz propia (.srv) generada en C++ (curso_interfaces/srv/get_waypoint.hpp).
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-up-to m1_5_services_cpp
//   source install/setup.bash
//   ros2 run m1_5_services_cpp waypoint_server
//   ros2 service call /get_waypoint curso_interfaces/srv/GetWaypoint "{name: kitchen}"
//
// Documentación oficial
//   - Servicios (conceptos):
//     https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Services.html
//   - Tutorial:
//     https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Cpp-Service-And-Client.html

#include <algorithm>
#include <cctype>
#include <cstdio>
#include <map>
#include <memory>
#include <string>
#include <utility>

// El generador de interfaces crea una cabecera por archivo, en minúsculas y con
// guiones bajos: GetWaypoint.srv -> curso_interfaces/srv/get_waypoint.hpp.
#include "curso_interfaces/srv/get_waypoint.hpp"
#include "rclcpp/rclcpp.hpp"

class WaypointServer : public rclcpp::Node
{
public:
  // Alias para no repetir el nombre completo del tipo.
  using GetWaypoint = curso_interfaces::srv::GetWaypoint;

  WaypointServer()
  : Node("waypoint_server"),
    // Mapa fijo nombre -> (x, y) en metros. En un robot real vendría de un
    // archivo o de una base de datos.
    waypoints_{{"kitchen", {2.0, 1.5}}, {"door", {5.0, 0.0}}, {"charger", {0.0, 0.0}}}
  {
    // --- Servidor de servicio -----------------------------------------------
    // El callback recibe la petición (solo lectura) y la respuesta, que hay que
    // rellenar. Usamos una lambda que captura [this] para poder usar miembros
    // del nodo; es más legible que std::bind(&WaypointServer::handle, this, _1, _2).
    srv_ = this->create_service<GetWaypoint>(
      "/get_waypoint",
      [this](const std::shared_ptr<GetWaypoint::Request> request,
      std::shared_ptr<GetWaypoint::Response> response) {
        this->handle_request(request, response);
      });

    // std::map recorre las claves ordenadas: mismo orden que sorted() en Python.
    std::string names;
    for (const auto & [name, xy] : waypoints_) {
      (void)xy;
      names += (names.empty() ? "" : ", ") + name;
    }
    RCLCPP_INFO(
      this->get_logger(), "Servicio /get_waypoint listo. Puntos conocidos: %s",
      names.c_str());
  }

private:
  void handle_request(
    const std::shared_ptr<GetWaypoint::Request> request,
    std::shared_ptr<GetWaypoint::Response> response)
  {
    // Normalizamos el nombre: sin espacios a los lados y en minúsculas.
    std::string name = request->name;
    name.erase(0, name.find_first_not_of(" \t"));
    name.erase(name.find_last_not_of(" \t") + 1);
    std::transform(
      name.begin(), name.end(), name.begin(),
      [](unsigned char c) {return static_cast<char>(std::tolower(c));});

    char text[128];
    auto it = waypoints_.find(name);
    if (it != waypoints_.end()) {
      response->found = true;
      response->position.x = it->second.first;
      response->position.y = it->second.second;
      std::snprintf(
        text, sizeof(text), "%s está en (%.2f, %.2f)", name.c_str(),
        it->second.first, it->second.second);
    } else {
      response->found = false;
      std::snprintf(text, sizeof(text), "punto desconocido: \"%s\"", request->name.c_str());
    }
    response->message = text;
    // En C++ no se "devuelve" la respuesta: se rellena el objeto que nos pasan.
    // ERROR TÍPICO: crear una respuesta nueva con make_shared y rellenar esa;
    // el cliente recibe la original, vacía.
    RCLCPP_INFO(
      this->get_logger(), "Petición \"%s\" -> %s", request->name.c_str(),
      response->message.c_str());
  }

  // rclcpp::Service<T>::SharedPtr: si se destruye, el servicio desaparece.
  rclcpp::Service<GetWaypoint>::SharedPtr srv_;
  std::map<std::string, std::pair<double, double>> waypoints_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // spin() atiende las peticiones a medida que llegan.
  rclcpp::spin(std::make_shared<WaypointServer>());
  rclcpp::shutdown();
  return 0;
}
