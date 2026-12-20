// Cliente del controller_manager: lista los controladores y activa o desactiva uno
// (módulo 3.6, C++).
//
// Qué hace
//   Habla con el controller_manager de ros2_control a través de sus servicios:
//     /controller_manager/list_controllers   (controller_manager_msgs/srv/ListControllers)
//     /controller_manager/switch_controller  (controller_manager_msgs/srv/SwitchController)
//   Según el parámetro command:
//     list        muestra cada controlador con su estado y su tipo.
//     activate    activa el controlador del parámetro controller y lista.
//     deactivate  lo desactiva y lista.
//   Después termina. Es lo mismo que hacen `ros2 control list_controllers` y
//   `ros2 control switch_controllers`, pero desde tu propio código: así un
//   nodo de misión puede, por ejemplo, cambiar de controlador al llegar a un muelle.
//
// Conceptos de ROS 2 que demuestra
//   - ros2_control visto «desde fuera»: los controladores son plugins con
//     ciclo de vida (unconfigured, inactive, active) que se gestionan por servicios.
//   - Clientes de servicio asíncronos y rclcpp::spin_until_future_complete.
//   - Un nodo que hace un trabajo y termina (no se queda en spin).
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m3_6_ros2_control_cpp
//   source install/setup.bash
//   ros2 launch m3_6_ros2_control_cpp diffbot_sim.launch.py      # en otra terminal
//   ros2 run m3_6_ros2_control_cpp controller_client
//   ros2 run m3_6_ros2_control_cpp controller_client --ros-args -p command:=deactivate
//
// Documentación oficial
//   https://control.ros.org/rolling/doc/ros2_control/controller_manager/doc/userdoc.html
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Cpp-Service-And-Client.html

#include <chrono>
#include <cstdio>
#include <memory>
#include <string>

#include "controller_manager_msgs/srv/list_controllers.hpp"
#include "controller_manager_msgs/srv/switch_controller.hpp"
#include "rclcpp/rclcpp.hpp"

using namespace std::chrono_literals;
using controller_manager_msgs::srv::ListControllers;
using controller_manager_msgs::srv::SwitchController;

class ControllerClient : public rclcpp::Node
{
public:
  ControllerClient()
  : Node("controller_client")
  {
    // Qué hacer, sobre qué controlador y con qué controller_manager. El nombre
    // del controller_manager es un parámetro porque, con varios robots, cada uno
    // tiene el suyo (/robot1/controller_manager...).
    command_ = declare_parameter<std::string>("command", "list");
    controller_ = declare_parameter<std::string>("controller", "diff_drive_controller");
    const auto manager = declare_parameter<std::string>("controller_manager",
      "/controller_manager");

    list_client_ = create_client<ListControllers>(manager + "/list_controllers");
    switch_client_ = create_client<SwitchController>(manager + "/switch_controller");
    manager_ = manager;
  }

  // Ejecuta la orden. Devuelve true si todo fue bien.
  bool run()
  {
    if (command_ != "list" && command_ != "activate" && command_ != "deactivate") {
      RCLCPP_ERROR(
        get_logger(), "command debe ser list, activate o deactivate (recibido: '%s')",
        command_.c_str());
      return false;
    }
    if (command_ != "list" && !switch_controller()) {
      return false;
    }
    return list_controllers();
  }

private:
  bool switch_controller()
  {
    if (!switch_client_->wait_for_service(5s)) {
      RCLCPP_ERROR(get_logger(), "No responde %s/switch_controller", manager_.c_str());
      return false;
    }
    auto request = std::make_shared<SwitchController::Request>();
    if (command_ == "activate") {
      request->activate_controllers.push_back(controller_);
    } else {
      request->deactivate_controllers.push_back(controller_);
    }
    // STRICT: si algo no se puede hacer (controlador inexistente, interfaces
    // ocupadas por otro), no se hace NADA y se devuelve ok = false.
    // BEST_EFFORT haría lo que pudiera en silencio.
    request->strictness = SwitchController::Request::STRICT;
    request->timeout = rclcpp::Duration(2s);

    RCLCPP_INFO(
      get_logger(), "%s %s...", command_ == "activate" ? "Activando" : "Desactivando",
      controller_.c_str());
    auto future = switch_client_->async_send_request(request);
    // spin_until_future_complete atiende los callbacks del nodo hasta que llega
    // la respuesta. ERROR TÍPICO: llamar a future.get() sin hacer spin: nadie
    // procesa la respuesta y el programa se queda bloqueado para siempre.
    if (rclcpp::spin_until_future_complete(get_node_base_interface(), future, 5s) !=
      rclcpp::FutureReturnCode::SUCCESS)
    {
      RCLCPP_ERROR(get_logger(), "Sin respuesta de switch_controller");
      return false;
    }
    const auto response = future.get();
    if (!response->ok) {
      RCLCPP_ERROR(get_logger(), "El cambio falló: %s", response->message.c_str());
      return false;
    }
    RCLCPP_INFO(get_logger(), "Hecho");
    return true;
  }

  bool list_controllers()
  {
    if (!list_client_->wait_for_service(5s)) {
      RCLCPP_ERROR(get_logger(), "No responde %s/list_controllers", manager_.c_str());
      return false;
    }
    auto future = list_client_->async_send_request(std::make_shared<ListControllers::Request>());
    if (rclcpp::spin_until_future_complete(get_node_base_interface(), future, 5s) !=
      rclcpp::FutureReturnCode::SUCCESS)
    {
      RCLCPP_ERROR(get_logger(), "Sin respuesta de list_controllers");
      return false;
    }
    const auto response = future.get();
    RCLCPP_INFO(get_logger(), "Controladores en %s:", manager_.c_str());
    for (const auto & c : response->controller) {
      // %-24s: columnas alineadas, como en `ros2 control list_controllers`.
      RCLCPP_INFO(
        get_logger(), "  %-24s %-9s %s", c.name.c_str(), c.state.c_str(), c.type.c_str());
    }
    return true;
  }

  std::string command_;
  std::string controller_;
  std::string manager_;
  rclcpp::Client<ListControllers>::SharedPtr list_client_;
  rclcpp::Client<SwitchController>::SharedPtr switch_client_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // make_shared crea el nodo como std::shared_ptr (rclcpp::Node::SharedPtr):
  // spin_until_future_complete necesita poder compartir su propiedad.
  auto node = std::make_shared<ControllerClient>();
  const bool ok = node->run();
  rclcpp::shutdown();
  return ok ? 0 : 1;
}
