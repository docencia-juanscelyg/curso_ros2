// Cliente que NO se bloquea (solución del ejercicio 3 del módulo 1.5, C++).
//
// Qué hace
//   Igual que blocking_client, pero pasa un callback de respuesta a
//   async_send_request. El callback del timer solo ENVÍA la petición y termina;
//   cuando llega la respuesta, el executor (libre) ejecuta el callback de respuesta.
//
// Conceptos de ROS 2 que demuestra
//   - async_send_request(petición, callback): forma correcta de llamar a un servicio
//     desde un callback.
//   - Evitar peticiones solapadas con un indicador "petición en curso".
//
// Cómo compilarlo y ejecutarlo
//   ros2 run m1_5_ej3_deadlock_cpp status_server       (terminal 1)
//   ros2 run m1_5_ej3_deadlock_cpp nonblocking_client  (terminal 2)
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html

#include <chrono>
#include <memory>

#include "rclcpp/rclcpp.hpp"
#include "std_srvs/srv/trigger.hpp"

using namespace std::chrono_literals;

class NonBlockingClient : public rclcpp::Node
{
public:
  using Trigger = std_srvs::srv::Trigger;

  NonBlockingClient()
  : Node("nonblocking_client"), pending_(false)
  {
    client_ = this->create_client<Trigger>("/get_status");
    timer_ = this->create_wall_timer(1s, [this]() {this->timer_callback();});
  }

private:
  void timer_callback()
  {
    if (!client_->service_is_ready()) {
      RCLCPP_INFO(this->get_logger(), "Esperando a /get_status...");
      return;
    }
    if (pending_) {
      return;
    }
    RCLCPP_INFO(this->get_logger(), "Llamando a /get_status de forma asíncrona...");
    pending_ = true;
    // El segundo argumento es el callback de respuesta: lo ejecutará el executor
    // cuando llegue la respuesta. Aquí no esperamos nada.
    client_->async_send_request(
      std::make_shared<Trigger::Request>(),
      [this](rclcpp::Client<Trigger>::SharedFuture future) {
        pending_ = false;
        RCLCPP_INFO(this->get_logger(), "Respuesta: %s", future.get()->message.c_str());
      });
  }

  rclcpp::Client<Trigger>::SharedPtr client_;
  rclcpp::TimerBase::SharedPtr timer_;
  bool pending_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<NonBlockingClient>());
  rclcpp::shutdown();
  return 0;
}
