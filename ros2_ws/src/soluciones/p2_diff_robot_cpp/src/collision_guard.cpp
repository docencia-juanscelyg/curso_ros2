// collision_guard.cpp: guardián de colisiones del proyecto P2 (nodo gestionado, C++).
//
// Qué hace
//   Se interpone entre la teleoperación y el robot: recibe las órdenes en
//   /cmd_vel_in, mira el láser (/scan) y publica en /cmd_vel una velocidad
//   segura (frena al acercarse a un obstáculo y se detiene a stop_distance).
//   Si deja de recibir órdenes durante cmd_timeout segundos publica cero.
//
// Conceptos de ROS 2 que demuestra
//   - rclcpp_lifecycle::LifecycleNode (módulo 2.6) y LifecyclePublisher.
//   - QoS de sensores para /scan (módulo 2.4) y TwistStamped en /cmd_vel.
//   - Lógica pura separada (guard_logic.hpp) para probarla con gtest (módulo 2.8).
//
// Cómo compilar y ejecutar
//   colcon build --symlink-install --packages-select p2_diff_robot_cpp
//   ros2 launch p2_diff_robot_cpp p2.launch.py
//   ros2 lifecycle get /collision_guard
//
// Documentación:
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html

#include <chrono>
#include <cmath>
#include <limits>
#include <memory>
#include <optional>

#include "geometry_msgs/msg/twist_stamped.hpp"
#include "p2_diff_robot_cpp/guard_logic.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_lifecycle/lifecycle_node.hpp"
#include "rclcpp_lifecycle/lifecycle_publisher.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

using CallbackReturn = rclcpp_lifecycle::node_interfaces::LifecycleNodeInterface::CallbackReturn;
using geometry_msgs::msg::TwistStamped;
using sensor_msgs::msg::LaserScan;

namespace p2_diff_robot_cpp
{

class CollisionGuard : public rclcpp_lifecycle::LifecycleNode
{
public:
  CollisionGuard()
  : rclcpp_lifecycle::LifecycleNode("collision_guard")
  {
    // Declarar en el constructor (unconfigured) y LEER en on_configure.
    declare_parameter("stop_distance", 0.45);
    declare_parameter("slow_distance", 1.0);
    declare_parameter("sector_half_angle_deg", 30.0);
    declare_parameter("max_linear", 0.5);
    declare_parameter("max_angular", 1.5);
    declare_parameter("cmd_timeout", 0.5);
    declare_parameter("rate_hz", 20.0);
    last_cmd_time_ = now();
  }

  // ------------------------------------------------------------------
  // Transiciones del ciclo de vida
  // ------------------------------------------------------------------
  CallbackReturn on_configure(const rclcpp_lifecycle::State &) override
  {
    limits_.stop_distance = get_parameter("stop_distance").as_double();
    limits_.slow_distance = get_parameter("slow_distance").as_double();
    limits_.sector_half_angle = get_parameter("sector_half_angle_deg").as_double() * M_PI / 180.0;
    limits_.max_linear = get_parameter("max_linear").as_double();
    limits_.max_angular = get_parameter("max_angular").as_double();
    // Validar aquí permite rechazar la transición: el nodo vuelve a unconfigured.
    if (limits_.slow_distance <= limits_.stop_distance) {
      RCLCPP_ERROR(get_logger(), "slow_distance debe ser mayor que stop_distance");
      return CallbackReturn::FAILURE;
    }
    cmd_timeout_ = get_parameter("cmd_timeout").as_double();
    rate_hz_ = get_parameter("rate_hz").as_double();

    // create_publisher de un LifecycleNode devuelve un LifecyclePublisher:
    // solo publica de verdad cuando el nodo está activo.
    publisher_ = create_publisher<TwistStamped>("cmd_vel", 10);
    // QoS de sensores (best effort) para el láser. Las lambdas capturan this:
    // son más legibles que std::bind y el compilador comprueba la firma.
    scan_sub_ = create_subscription<LaserScan>(
      "scan", rclcpp::SensorDataQoS(),
      [this](const LaserScan & msg) {
        front_distance_ = min_range_in_sector(
          msg.ranges, msg.angle_min, msg.angle_increment, msg.range_min, msg.range_max,
          limits_.sector_half_angle);
      });
    cmd_sub_ = create_subscription<TwistStamped>(
      "cmd_vel_in", 10,
      [this](const TwistStamped & msg) {
        last_cmd_ = msg;
        last_cmd_time_ = now();
      });
    RCLCPP_INFO(
      get_logger(), "Configurado: parada a %.2f m, frenado desde %.2f m, sector ±%.0f°",
      limits_.stop_distance, limits_.slow_distance, limits_.sector_half_angle * 180.0 / M_PI);
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_activate(const rclcpp_lifecycle::State & state) override
  {
    // La clase base activa los LifecyclePublisher del nodo.
    // ERROR TÍPICO: no llamarla (ni publisher_->on_activate()); lo publicado
    // se descarta y solo aparece un aviso en el log.
    LifecycleNode::on_activate(state);
    // create_timer usa el reloj del nodo: con use_sim_time:=true es el reloj de
    // la simulación (/clock), igual que create_timer en Python. Si Gazebo se
    // pausa, el nodo deja de publicar, coherente con el hombre muerto, que
    // también mide el tiempo con ese reloj.
    // ERROR TÍPICO: mezclar create_wall_timer (tiempo real) con edades medidas
    // con now() (tiempo simulado); con un factor de tiempo real distinto de 1
    // la frecuencia y el timeout dejan de corresponderse.
    timer_ = create_timer(
      std::chrono::duration<double>(1.0 / rate_hz_), [this]() {on_timer();});
    RCLCPP_INFO(get_logger(), "Activo: filtrando /cmd_vel_in -> /cmd_vel");
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_deactivate(const rclcpp_lifecycle::State & state) override
  {
    publish(0.0, 0.0);
    timer_.reset();
    LifecycleNode::on_deactivate(state);
    RCLCPP_INFO(get_logger(), "Inactivo: robot detenido");
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_cleanup(const rclcpp_lifecycle::State &) override
  {
    release();
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_shutdown(const rclcpp_lifecycle::State &) override
  {
    release();
    return CallbackReturn::SUCCESS;
  }

private:
  // Liberar = soltar los shared_ptr: cuando nadie más los usa, se destruyen
  // y desaparecen del grafo de ROS.
  void release()
  {
    timer_.reset();
    scan_sub_.reset();
    cmd_sub_.reset();
    publisher_.reset();
  }

  void on_timer()
  {
    const double age = (now() - last_cmd_time_).seconds();
    if (!last_cmd_ || age > cmd_timeout_) {
      publish(0.0, 0.0);
      return;
    }
    const double wanted_v = last_cmd_->twist.linear.x;
    const auto [v, w] = limit_command(
      wanted_v, last_cmd_->twist.angular.z, front_distance_, limits_);
    const bool limiting = wanted_v > 0.0 && v < std::min(wanted_v, limits_.max_linear);
    if (limiting && !was_limiting_) {
      RCLCPP_WARN(
        get_logger(), "Obstáculo a %.2f m: velocidad limitada a %.2f m/s", front_distance_, v);
    } else if (!limiting && was_limiting_) {
      RCLCPP_INFO(get_logger(), "Camino libre: velocidad sin limitar");
    }
    was_limiting_ = limiting;
    publish(v, w);
  }

  void publish(double linear, double angular)
  {
    if (!publisher_) {
      return;
    }
    TwistStamped out;
    out.header.stamp = now();
    out.header.frame_id = "base_footprint";
    out.twist.linear.x = linear;
    out.twist.angular.z = angular;
    publisher_->publish(out);
  }

  GuardLimits limits_;
  double front_distance_{std::numeric_limits<double>::infinity()};
  std::optional<TwistStamped> last_cmd_;
  rclcpp::Time last_cmd_time_;
  double cmd_timeout_{0.5};
  double rate_hz_{20.0};
  bool was_limiting_{false};

  rclcpp_lifecycle::LifecyclePublisher<TwistStamped>::SharedPtr publisher_;
  rclcpp::Subscription<LaserScan>::SharedPtr scan_sub_;
  rclcpp::Subscription<TwistStamped>::SharedPtr cmd_sub_;
  rclcpp::TimerBase::SharedPtr timer_;
};

}  // namespace p2_diff_robot_cpp

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<p2_diff_robot_cpp::CollisionGuard>();
  // Un LifecycleNode no es un rclcpp::Node: se pasa su interfaz base a spin.
  // Antes de que Ctrl+C invalide el contexto, se lleva el nodo a "finalized"
  // con la transición shutdown (ejecuta on_shutdown, que libera los recursos).
  // Tiene que ser un "pre-shutdown callback": después de rclcpp::shutdown la
  // transición ya no se puede publicar ("publisher's context is invalid").
  // Se captura un weak_ptr para no alargar la vida del nodo.
  // ERROR TÍPICO: no hacerlo. En Rolling, el destructor de LifecycleNode avisa
  // "LifecycleNode is not shut down: Node still in state(3) in destructor".
  std::weak_ptr<p2_diff_robot_cpp::CollisionGuard> weak_node = node;
  rclcpp::contexts::get_global_default_context()->add_pre_shutdown_callback(
    [weak_node]() {
      if (auto n = weak_node.lock()) {
        n->shutdown();
      }
    });
  rclcpp::spin(node->get_node_base_interface());
  rclcpp::shutdown();
  return 0;
}
