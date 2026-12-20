// Tortuga que dibuja un círculo (solución del ejercicio 2 del módulo 1.3, C++).
//
// Qué hace
//   Publica geometry_msgs/msg/Twist en /turtle1/cmd_vel a 10 Hz con velocidad
//   lineal y angular constantes: la tortuga recorre un círculo de radio
//   v / w = 2.0 / 1.0 = 2 unidades.
//
// Conceptos de ROS 2 que demuestra
//   - Publicar en un topic que consume otro nodo (turtlesim_node).
//   - Mensaje estándar Twist (velocidad lineal + angular).
//   - Por qué hay que publicar periódicamente un comando de velocidad.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m1_3_ej2_turtle_circle_cpp
//   source install/setup.bash
//   ros2 run turtlesim turtlesim_node          # en otra terminal
//   ros2 run m1_3_ej2_turtle_circle_cpp turtle_circle
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/Understanding-ROS2-Topics/Understanding-ROS2-Topics.html

#include <chrono>
#include <memory>

#include "geometry_msgs/msg/twist.hpp"
#include "rclcpp/rclcpp.hpp"

using namespace std::chrono_literals;

constexpr double kLinearSpeed = 2.0;   // [unidades/s] hacia delante
constexpr double kAngularSpeed = 1.0;  // [rad/s] giro (positivo = izquierda)

class TurtleCircle : public rclcpp::Node
{
public:
  TurtleCircle()
  : Node("turtle_circle")
  {
    // ERROR TÍPICO: publicar en /cmd_vel en vez de /turtle1/cmd_vel.
    publisher_ = this->create_publisher<geometry_msgs::msg::Twist>("/turtle1/cmd_vel", 10);
    // turtlesim aplica cada comando solo durante 1 s: hay que repetirlo.
    timer_ = this->create_wall_timer(100ms, [this]() {this->timer_callback();});
    RCLCPP_INFO(
      this->get_logger(), "Publicando en /turtle1/cmd_vel: v=%.1f m/s, w=%.1f rad/s (radio %.1f)",
      kLinearSpeed, kAngularSpeed, kLinearSpeed / kAngularSpeed);
  }

private:
  void timer_callback()
  {
    geometry_msgs::msg::Twist msg;
    // Un robot diferencial solo usa linear.x y angular.z; el resto vale 0.
    msg.linear.x = kLinearSpeed;
    msg.angular.z = kAngularSpeed;
    publisher_->publish(msg);
  }

  rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<TurtleCircle>());
  rclcpp::shutdown();
  return 0;
}
