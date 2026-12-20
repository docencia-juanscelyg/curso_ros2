// Servidor del servicio /add_two_ints (solución del ejercicio 1 del módulo 1.5, C++).
//
// Qué hace
//   Ofrece /add_two_ints (example_interfaces/srv/AddTwoInts): recibe dos enteros
//   a y b y responde con sum = a + b.
//
// Conceptos de ROS 2 que demuestra
//   - Servidor de servicio con una interfaz estándar y callback en lambda.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m1_5_ej1_add_two_ints_cpp
//   source install/setup.bash
//   ros2 run m1_5_ej1_add_two_ints_cpp add_two_ints_server
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Cpp-Service-And-Client.html

#include <memory>

#include "example_interfaces/srv/add_two_ints.hpp"
#include "rclcpp/rclcpp.hpp"

class AddTwoIntsServer : public rclcpp::Node
{
public:
  using AddTwoInts = example_interfaces::srv::AddTwoInts;

  AddTwoIntsServer()
  : Node("add_two_ints_server")
  {
    // Lambda en lugar de std::bind: más legible y sin placeholders _1, _2.
    srv_ = this->create_service<AddTwoInts>(
      "/add_two_ints",
      [this](const std::shared_ptr<AddTwoInts::Request> request,
      std::shared_ptr<AddTwoInts::Response> response) {
        // int64_t: si la suma desborda, el resultado es indefinido en C++.
        response->sum = request->a + request->b;
        RCLCPP_INFO(
          this->get_logger(), "%ld + %ld = %ld",
          static_cast<long>(request->a), static_cast<long>(request->b),
          static_cast<long>(response->sum));
      });
    RCLCPP_INFO(this->get_logger(), "Servicio /add_two_ints listo.");
  }

private:
  rclcpp::Service<AddTwoInts>::SharedPtr srv_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<AddTwoIntsServer>());
  rclcpp::shutdown();
  return 0;
}
