// Deambulador reactivo: avanza y gira hacia el lado más despejado (reto del módulo 2.3, C++).
//
// Qué hace
//   Lee /scan y publica en /cmd_vel_in a 10 Hz con dos estados: FORWARD (avanza
//   mientras el frente esté libre) y TURN (gira en el sitio hacia el lado con más
//   espacio hasta que el frente quede libre con un 30 % de margen). Sus órdenes
//   pasan por safety_stop, que actúa como segunda capa de seguridad.
//
// Conceptos de ROS 2 que demuestra
//   - Control reactivo con un timer a frecuencia fija.
//   - Separar «decidir» (este nodo) de «proteger» (safety_stop).
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-up-to m2_3_ej4_wanderer_cpp
//   source install/setup.bash
//   ros2 launch m2_3_ej4_wanderer_cpp wander.launch.py
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Cpp-Publisher-And-Subscriber.html

#include <algorithm>
#include <chrono>
#include <cmath>
#include <limits>
#include <memory>

#include "geometry_msgs/msg/twist_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

using namespace std::chrono_literals;

// Distancia mínima válida entre los ángulos a_from y a_to [rad].
double sector_min(const sensor_msgs::msg::LaserScan & msg, double a_from, double a_to)
{
  double best = std::numeric_limits<double>::infinity();
  for (std::size_t i = 0; i < msg.ranges.size(); ++i) {
    const double raw = msg.angle_min + static_cast<double>(i) * msg.angle_increment;
    const double angle = std::atan2(std::sin(raw), std::cos(raw));
    const double r = msg.ranges[i];
    if (angle >= a_from && angle <= a_to && std::isfinite(r) &&
      r >= msg.range_min && r <= msg.range_max)
    {
      best = std::min(best, r);
    }
  }
  return best;
}

class Wanderer : public rclcpp::Node
{
public:
  Wanderer()
  : Node("wanderer")
  {
    cruise_ = this->declare_parameter("cruise_speed", 0.3);
    turn_ = this->declare_parameter("turn_speed", 0.8);
    clear_ = this->declare_parameter("clear_distance", 0.9);
    half_ = this->declare_parameter("sector_half_angle", 0.5);

    // Lambdas en lugar de std::bind: el tipo del mensaje queda explícito.
    scan_sub_ = this->create_subscription<sensor_msgs::msg::LaserScan>(
      "/scan", rclcpp::SensorDataQoS(),
      [this](sensor_msgs::msg::LaserScan::ConstSharedPtr msg) {scan_ = msg;});
    // Publicamos en /cmd_vel_in, NO en /cmd_vel, para pasar por safety_stop.
    // ERROR TÍPICO: publicar directamente en /cmd_vel y saltarse el filtro.
    cmd_pub_ = this->create_publisher<geometry_msgs::msg::TwistStamped>("/cmd_vel_in", 10);
    // create_timer usa el reloj del nodo: con use_sim_time, el timer avanza con
    // el tiempo de Gazebo y se detiene si la simulación se pausa (igual que
    // create_timer en Python). create_wall_timer seguiría el reloj del sistema.
    timer_ = this->create_timer(100ms, [this]() {this->control_step();});
    RCLCPP_INFO(
      this->get_logger(),
      "wanderer listo: avanzo a %.2f m/s y giro si hay algo a menos de %.2f m", cruise_, clear_);
  }

private:
  void control_step()
  {
    geometry_msgs::msg::TwistStamped cmd;
    cmd.header.stamp = this->now();
    if (scan_) {
      const double front = sector_min(*scan_, -half_, half_);
      if (forward_ && front < clear_) {
        const double left = sector_min(*scan_, half_, M_PI / 2);
        const double right = sector_min(*scan_, -M_PI / 2, -half_);
        turn_sign_ = left >= right ? 1.0 : -1.0;
        forward_ = false;
        RCLCPP_INFO(
          this->get_logger(), "Obstáculo a %.2f m: giro a la %s", front,
          turn_sign_ > 0 ? "izquierda" : "derecha");
      } else if (!forward_ && front > 1.3 * clear_) {
        // Histéresis del 30 %: evita oscilar entre girar y avanzar.
        forward_ = true;
        RCLCPP_INFO(this->get_logger(), "Camino libre (%.2f m): avanzo", front);
      }
      if (forward_) {
        cmd.twist.linear.x = cruise_;
      } else {
        cmd.twist.angular.z = turn_sign_ * turn_;
      }
    }
    cmd_pub_->publish(cmd);
  }

  double cruise_;
  double turn_;
  double clear_;
  double half_;
  bool forward_{true};
  double turn_sign_{1.0};
  // ConstSharedPtr: guardamos el último scan sin copiarlo (360 floats).
  sensor_msgs::msg::LaserScan::ConstSharedPtr scan_;
  rclcpp::Subscription<sensor_msgs::msg::LaserScan>::SharedPtr scan_sub_;
  rclcpp::Publisher<geometry_msgs::msg::TwistStamped>::SharedPtr cmd_pub_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<Wanderer>());
  rclcpp::shutdown();
  return 0;
}
