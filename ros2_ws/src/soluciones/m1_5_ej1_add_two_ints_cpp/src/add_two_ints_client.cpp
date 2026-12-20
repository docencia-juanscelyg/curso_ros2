// Cliente del servicio /add_two_ints (solución del ejercicio 1 del módulo 1.5, C++).
//
// Qué hace
//   Lee dos enteros de la línea de comandos, llama de forma asíncrona a
//   /add_two_ints y escribe el resultado.
//
// Conceptos de ROS 2 que demuestra
//   - Cliente de servicio, wait_for_service, async_send_request y
//     spin_until_future_complete.
//
// Cómo compilarlo y ejecutarlo
//   ros2 run m1_5_ej1_add_two_ints_cpp add_two_ints_server       (terminal 1)
//   ros2 run m1_5_ej1_add_two_ints_cpp add_two_ints_client 3 4   (terminal 2)
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Cpp-Service-And-Client.html

#include <chrono>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

#include "example_interfaces/srv/add_two_ints.hpp"
#include "rclcpp/rclcpp.hpp"

using namespace std::chrono_literals;
using AddTwoInts = example_interfaces::srv::AddTwoInts;

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  std::vector<std::string> args = rclcpp::remove_ros_arguments(argc, argv);
  if (args.size() != 3) {
    std::printf("Uso: ros2 run m1_5_ej1_add_two_ints_cpp add_two_ints_client <a> <b>\n");
    rclcpp::shutdown();
    return 1;
  }
  int64_t a = 0;
  int64_t b = 0;
  try {
    a = std::stoll(args[1]);
    b = std::stoll(args[2]);
  } catch (const std::exception &) {
    std::printf("Los dos argumentos deben ser números enteros\n");
    rclcpp::shutdown();
    return 1;
  }

  // Para un cliente de "usar y tirar" basta con un nodo genérico.
  auto node = rclcpp::Node::make_shared("add_two_ints_client");
  auto client = node->create_client<AddTwoInts>("/add_two_ints");
  if (!client->wait_for_service(5s)) {
    RCLCPP_ERROR(node->get_logger(), "El servicio /add_two_ints no está disponible");
    rclcpp::shutdown();
    return 1;
  }
  auto request = std::make_shared<AddTwoInts::Request>();
  request->a = a;
  request->b = b;
  // Llamada asíncrona + spin hasta que llega la respuesta (máx. 5 s).
  auto future = client->async_send_request(request);
  if (rclcpp::spin_until_future_complete(node, future, 5s) == rclcpp::FutureReturnCode::SUCCESS) {
    RCLCPP_INFO(
      node->get_logger(), "Resultado: %ld + %ld = %ld", static_cast<long>(a),
      static_cast<long>(b), static_cast<long>(future.get()->sum));
  } else {
    RCLCPP_ERROR(node->get_logger(), "No llegó respuesta en 5 s");
  }
  rclcpp::shutdown();
  return 0;
}
