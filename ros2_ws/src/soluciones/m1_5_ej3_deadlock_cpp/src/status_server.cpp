// Servidor auxiliar /get_status (solución del ejercicio 3 del módulo 1.5, C++).
//
// Qué hace
//   Ofrece /get_status (std_srvs/srv/Trigger) y responde siempre success = true con
//   un mensaje numerado. Es el "otro extremo" para blocking_client y nonblocking_client.
//
// Conceptos de ROS 2 que demuestra
//   - Servicio sin datos de petición (std_srvs/srv/Trigger).
//
// Cómo compilarlo y ejecutarlo
//   ros2 run m1_5_ej3_deadlock_cpp status_server
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Services.html

#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "std_srvs/srv/trigger.hpp"

class StatusServer : public rclcpp::Node
{
public:
  using Trigger = std_srvs::srv::Trigger;

  StatusServer()
  : Node("status_server"), count_(0)
  {
    srv_ = this->create_service<Trigger>(
      "/get_status",
      [this](const std::shared_ptr<Trigger::Request>/*request*/,
      std::shared_ptr<Trigger::Response> response) {
        ++count_;
        response->success = true;
        response->message = "todo en orden (respuesta " + std::to_string(count_) + ")";
      });
    RCLCPP_INFO(this->get_logger(), "Servicio /get_status listo.");
  }

private:
  rclcpp::Service<Trigger>::SharedPtr srv_;
  size_t count_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<StatusServer>());
  rclcpp::shutdown();
  return 0;
}
