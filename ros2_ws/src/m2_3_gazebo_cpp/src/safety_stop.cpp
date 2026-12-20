// Filtro de seguridad: frena el avance si el lidar ve un obstáculo delante (módulo 2.3, C++).
//
// Qué hace
//   Se coloca entre quien da las órdenes de velocidad y el robot:
//
//     teleop --> /cmd_vel_in --> safety_stop --> /cmd_vel --> robot (Gazebo)
//                                     ^
//                                   /scan
//
//   Reenvía cada orden (geometry_msgs/msg/TwistStamped) pero anula la velocidad
//   lineal hacia delante si hay un obstáculo a menos de stop_distance en el sector
//   ±sector_half_angle, o si el lidar lleva más de scan_timeout sin publicar.
//   Girar y retroceder siempre está permitido.
//
// Conceptos de ROS 2 que demuestra
//   - Un nodo filtro: dos suscripciones y un publicador.
//   - QoS de sensores (rclcpp::SensorDataQoS, best effort) para el lidar.
//   - use_sim_time: con Gazebo, this->now() es el tiempo de la simulación.
//   - Logs con limitación de frecuencia (RCLCPP_WARN_THROTTLE).
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m2_3_gazebo_cpp
//   source install/setup.bash
//   ros2 launch m2_3_gazebo_cpp safety_sim.launch.py
//   ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -p stamped:=true -r cmd_vel:=cmd_vel_in
//
// Documentación oficial
//   https://gazebosim.org/docs/latest/ros2_integration/
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <limits>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "geometry_msgs/msg/twist_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

// Distancia mínima válida dentro del sector ±half_angle (infinito si no hay
// ninguna). Función libre, sin ROS: se puede probar con gtest (módulo 2.8).
double front_min_distance(
  const std::vector<float> & ranges, double angle_min, double angle_increment,
  double range_min, double range_max, double half_angle)
{
  double best = std::numeric_limits<double>::infinity();
  for (std::size_t i = 0; i < ranges.size(); ++i) {
    // Ángulo del haz i, normalizado a [-pi, pi]. En laser_link, 0 rad es delante.
    double angle = angle_min + static_cast<double>(i) * angle_increment;
    angle = std::atan2(std::sin(angle), std::cos(angle));
    if (std::abs(angle) > half_angle) {
      continue;
    }
    const double r = ranges[i];
    // ERROR TÍPICO: no filtrar inf/NaN ni los valores fuera de [range_min, range_max].
    if (!std::isfinite(r) || r < range_min || r > range_max) {
      continue;
    }
    best = std::min(best, r);
  }
  return best;
}

class SafetyStop : public rclcpp::Node
{
public:
  SafetyStop()
  : Node("safety_stop")
  {
    // --- Parámetros (unidades SI, REP 103) ----------------------------------
    stop_distance_ = this->declare_parameter("stop_distance", 0.5);
    half_angle_ = this->declare_parameter("sector_half_angle", 0.35);
    scan_timeout_ = this->declare_parameter("scan_timeout", 0.5);

    // --- Comunicación --------------------------------------------------------
    // Lidar con SensorDataQoS (best effort, profundidad 5): un scan perdido se
    // sustituye por el siguiente; reenviarlo solo añadiría retraso.
    // Usamos lambdas y no std::bind: el tipo del argumento queda a la vista y los
    // errores de compilación son mucho más legibles.
    scan_sub_ = this->create_subscription<sensor_msgs::msg::LaserScan>(
      "/scan", rclcpp::SensorDataQoS(),
      [this](const sensor_msgs::msg::LaserScan & msg) {this->scan_callback(msg);});
    // Órdenes: QoS por defecto (reliable, 10). Una orden perdida sí importa.
    cmd_sub_ = this->create_subscription<geometry_msgs::msg::TwistStamped>(
      "/cmd_vel_in", 10,
      [this](const geometry_msgs::msg::TwistStamped & msg) {this->cmd_callback(msg);});
    cmd_pub_ = this->create_publisher<geometry_msgs::msg::TwistStamped>("/cmd_vel", 10);

    RCLCPP_INFO(
      this->get_logger(),
      "safety_stop listo: frenará si hay un obstáculo a menos de %.2f m en ±%.0f° "
      "(/cmd_vel_in -> /cmd_vel)", stop_distance_, half_angle_ * 180.0 / M_PI);
  }

private:
  void scan_callback(const sensor_msgs::msg::LaserScan & msg)
  {
    front_distance_ = front_min_distance(
      msg.ranges, msg.angle_min, msg.angle_increment, msg.range_min, msg.range_max,
      half_angle_);
    last_scan_time_ = this->now();  // con use_sim_time, tiempo de Gazebo

    // ERROR TÍPICO: filtrar solo cuando llega una orden. El teleoperador publica
    // una orden por pulsación y Gazebo mantiene la última: hay que frenar también
    // cuando el obstáculo aparece entre dos órdenes.
    if (forwarded_linear_ > 0.0 && last_cmd_ && blocking_reason()) {
      filter_and_publish(*last_cmd_);
    }
  }

  void cmd_callback(const geometry_msgs::msg::TwistStamped & msg)
  {
    last_cmd_ = msg;  // copia: la necesitamos después del callback
    filter_and_publish(msg);
  }

  // Motivo para bloquear el avance, o std::nullopt si es seguro avanzar.
  std::optional<std::string> blocking_reason()
  {
    if (!last_scan_time_) {
      return "todavía no ha llegado ningún scan";
    }
    const double age = (this->now() - *last_scan_time_).seconds();
    if (age > scan_timeout_) {
      char buf[64];
      std::snprintf(buf, sizeof(buf), "el último scan tiene %.1f s", age);
      return std::string(buf);
    }
    if (front_distance_ < stop_distance_) {
      char buf[64];
      std::snprintf(buf, sizeof(buf), "obstáculo a %.2f m", front_distance_);
      return std::string(buf);
    }
    return std::nullopt;
  }

  void filter_and_publish(const geometry_msgs::msg::TwistStamped & cmd)
  {
    geometry_msgs::msg::TwistStamped out = cmd;
    if (out.header.stamp.sec == 0 && out.header.stamp.nanosec == 0) {
      // teleop_twist_keyboard deja el stamp a 0: ponemos el nuestro.
      out.header.stamp = this->now();
    }

    const auto reason = blocking_reason();
    if (reason && out.twist.linear.x > 0.0) {
      out.twist.linear.x = 0.0;
      // Como mucho un aviso cada 2000 ms del reloj del nodo (tiempo simulado).
      RCLCPP_WARN_THROTTLE(
        this->get_logger(), *this->get_clock(), 2000, "Avance bloqueado: %s",
        reason->c_str());
    }

    cmd_pub_->publish(out);
    forwarded_linear_ = out.twist.linear.x;
  }

  double stop_distance_;
  double half_angle_;
  double scan_timeout_;
  double front_distance_{std::numeric_limits<double>::infinity()};
  double forwarded_linear_{0.0};
  std::optional<rclcpp::Time> last_scan_time_;
  std::optional<geometry_msgs::msg::TwistStamped> last_cmd_;

  rclcpp::Subscription<sensor_msgs::msg::LaserScan>::SharedPtr scan_sub_;
  rclcpp::Subscription<geometry_msgs::msg::TwistStamped>::SharedPtr cmd_sub_;
  rclcpp::Publisher<geometry_msgs::msg::TwistStamped>::SharedPtr cmd_pub_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // spin bloquea y ejecuta los callbacks hasta Ctrl+C. make_shared crea el nodo
  // como rclcpp::Node::SharedPtr: el executor y el nodo comparten su propiedad.
  rclcpp::spin(std::make_shared<SafetyStop>());
  rclcpp::shutdown();
  return 0;
}
