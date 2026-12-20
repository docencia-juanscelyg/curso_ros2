// Cliente que SE BLOQUEA (solución del ejercicio 3 del módulo 1.5, C++).
//
// Qué hace
//   Cada segundo, dentro del callback de un timer, envía una petición a /get_status
//   y ESPERA el future con future.wait(). Con el executor por defecto (un solo hilo)
//   el nodo se queda bloqueado para siempre en la primera llamada. Es un ejemplo de
//   lo que NO hay que hacer: compáralo con nonblocking_client.cpp.
//
// Por qué se bloquea
//   El future solo se completa cuando el executor procesa la respuesta, pero el
//   executor (un solo hilo) está ocupado esperando dentro de este callback.
//   (rclcpp no tiene una llamada "síncrona" como client.call() de Python; esperar
//   el future dentro de un callback es su equivalente).
//
// Conceptos de ROS 2 que demuestra
//   - Llamada síncrona frente a asíncrona.
//   - Los callbacks comparten el hilo del executor (más detalles en el módulo 2.5).
//
// Cómo compilarlo y ejecutarlo
//   ros2 run m1_5_ej3_deadlock_cpp status_server      (terminal 1)
//   ros2 run m1_5_ej3_deadlock_cpp blocking_client    (terminal 2: se queda colgado)
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html

#include <chrono>
#include <memory>

#include "rclcpp/rclcpp.hpp"
#include "std_srvs/srv/trigger.hpp"

using namespace std::chrono_literals;

class BlockingClient : public rclcpp::Node
{
public:
  using Trigger = std_srvs::srv::Trigger;

  BlockingClient()
  : Node("blocking_client")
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
    RCLCPP_INFO(this->get_logger(), "Llamando a /get_status de forma síncrona...");
    auto future = client_->async_send_request(std::make_shared<Trigger::Request>());
    // ERROR TÍPICO: esperar el future dentro de un callback con un executor de un
    // solo hilo. future.wait() no vuelve nunca.
    // ERROR TÍPICO (variante): llamar aquí a rclcpp::spin_until_future_complete; lanza
    // una excepción porque el nodo ya está añadido a un executor.
    future.wait();
    RCLCPP_INFO(this->get_logger(), "Respuesta: %s", future.get()->message.c_str());
  }

  rclcpp::Client<Trigger>::SharedPtr client_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<BlockingClient>());
  rclcpp::shutdown();
  return 0;
}
