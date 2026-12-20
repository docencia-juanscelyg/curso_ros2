// Monitor de una flota de robots en namespaces (módulo 3.9, C++).
//
// Qué hace
//   Vigila varios robots que comparten el mismo grafo de ROS 2, cada uno en su
//   namespace (/robot1, /robot2...):
//     1. Se suscribe a /<robot>/odom de cada robot de la lista "robots".
//     2. Pasa la posición de la odometría (frame odom de CADA robot, que nace
//        donde apareció) al frame común del mundo con su pose inicial
//        ("initial_poses").
//     3. Una vez por segundo publica en /fleet/min_distance la menor distancia
//        entre dos robots y la escribe en el log; si baja de warning_distance,
//        avisa con un WARN.
//
//   /robot1/odom --+
//                  +--> fleet_monitor --> /fleet/min_distance
//   /robot2/odom --+
//
// Conceptos de ROS 2 que demuestra
//   - Namespaces: el mismo robot (el mismo código) con topics distintos.
//   - Nombres absolutos construidos en tiempo de ejecución ("/" + robot + "/odom").
//   - Parámetros de tipo lista (std::vector<std::string> y std::vector<double>).
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m3_9_distributed_cpp
//   source install/setup.bash
//   ros2 launch m3_9_distributed_cpp fleet_sim.launch.py gui:=false
//
// Documentación oficial
//   https://design.ros2.org/articles/topic_and_service_names.html
//   https://docs.ros.org/en/rolling/p/nav_msgs/msg/Odometry.html

#include <cmath>
#include <map>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

#include "nav_msgs/msg/odometry.hpp"
#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/float64.hpp"

struct Pose2D
{
  double x;
  double y;
  double yaw;
};

struct Point2D
{
  double x;
  double y;
};

// Pasa un punto del frame odom de un robot al frame del mundo. "initial" es la
// pose en la que apareció el robot: ahí está el origen de su odometría.
Point2D odom_to_world(const Pose2D & initial, double x, double y)
{
  return {
    initial.x + std::cos(initial.yaw) * x - std::sin(initial.yaw) * y,
    initial.y + std::sin(initial.yaw) * x + std::cos(initial.yaw) * y};
}

struct PairDistance
{
  double distance;
  std::string a;
  std::string b;
};

// Menor distancia entre dos robots; vacío si hay menos de dos. std::map
// recorre los nombres en orden alfabético, igual que sorted() en Python.
std::optional<PairDistance> min_pair_distance(const std::map<std::string, Point2D> & positions)
{
  std::optional<PairDistance> best;
  for (auto it_a = positions.begin(); it_a != positions.end(); ++it_a) {
    // Cada pareja una sola vez: el segundo robot empieza después del primero.
    for (auto it_b = std::next(it_a); it_b != positions.end(); ++it_b) {
      const double d = std::hypot(
        it_a->second.x - it_b->second.x, it_a->second.y - it_b->second.y);
      if (!best || d < best->distance) {
        best = PairDistance{d, it_a->first, it_b->first};
      }
    }
  }
  return best;
}

class FleetMonitor : public rclcpp::Node
{
public:
  FleetMonitor()
  : Node("fleet_monitor")
  {
    // Listas: robots y, por cada uno, tres números (x, y, yaw) seguidos. Un
    // parámetro no puede ser una lista de listas, por eso van «aplanados».
    const auto robots = declare_parameter<std::vector<std::string>>(
      "robots", {"robot1", "robot2"});
    const auto poses = declare_parameter<std::vector<double>>(
      "initial_poses", {-3.0, 0.0, 0.0, 3.0, -1.0, 3.14});
    warning_distance_ = declare_parameter<double>("warning_distance", 1.5);

    // ERROR TÍPICO: olvidar una pose al añadir un robot. Mejor fallar al
    // arrancar con un mensaje claro que calcular distancias falsas.
    if (poses.size() != 3 * robots.size()) {
      throw std::invalid_argument(
              "initial_poses necesita 3 valores por robot (" +
              std::to_string(3 * robots.size()) + "), tiene " + std::to_string(poses.size()));
    }

    std::string names;
    for (std::size_t i = 0; i < robots.size(); ++i) {
      const std::string name = robots[i];
      initial_[name] = Pose2D{poses[3 * i], poses[3 * i + 1], poses[3 * i + 2]};
      // Una suscripción por robot, con nombre ABSOLUTO (/robot1/odom): este
      // nodo no está dentro del namespace de ningún robot.
      // ERROR TÍPICO: escribir "odom" (relativo) y lanzar el nodo sin
      // namespace: se suscribe a /odom, que en una flota no publica nadie.
      // La lambda captura "name" POR VALOR: cada callback recuerda su robot.
      // Con std::bind habría que añadir el nombre como argumento extra; la
      // lambda lo deja más claro.
      subs_.push_back(
        create_subscription<nav_msgs::msg::Odometry>(
          "/" + name + "/odom", 10,
          [this, name](nav_msgs::msg::Odometry::ConstSharedPtr msg) {
            const auto & p = msg->pose.pose.position;
            positions_[name] = odom_to_world(initial_.at(name), p.x, p.y);
          }));
      names += (i == 0 ? "" : ", ") + name;
    }

    pub_ = create_publisher<std_msgs::msg::Float64>("/fleet/min_distance", 10);
    // Timer de 1 s: el resumen no necesita ir al ritmo de la odometría (50 Hz).
    // create_timer usa el reloj del nodo (el de la simulación con
    // use_sim_time), igual que create_timer en Python; create_wall_timer
    // usaría siempre el reloj del sistema.
    timer_ = create_timer(std::chrono::seconds(1), [this]() {report();});

    RCLCPP_INFO(
      get_logger(), "fleet_monitor listo: %s; aviso por debajo de %.2f m",
      names.c_str(), warning_distance_);
  }

private:
  void report()
  {
    std::string missing;
    for (const auto & [name, pose] : initial_) {
      (void)pose;
      if (!positions_.contains(name)) {
        missing += (missing.empty() ? "" : ", ") + name;
      }
    }
    if (!missing.empty()) {
      RCLCPP_INFO(get_logger(), "Esperando la odometría de: %s", missing.c_str());
      return;
    }
    const auto result = min_pair_distance(positions_);
    if (!result) {
      return;
    }
    std_msgs::msg::Float64 msg;
    msg.data = result->distance;
    pub_->publish(msg);

    char buf[64];
    std::string text;
    for (const auto & [name, p] : positions_) {
      std::snprintf(buf, sizeof(buf), "%s (%.2f, %.2f) | ", name.c_str(), p.x, p.y);
      text += buf;
    }
    std::snprintf(
      buf, sizeof(buf), "mínima %.2f m (%s-%s)", result->distance,
      result->a.c_str(), result->b.c_str());
    text += buf;
    if (result->distance < warning_distance_) {
      RCLCPP_WARN(get_logger(), "%s: ¡demasiado cerca!", text.c_str());
    } else {
      RCLCPP_INFO(get_logger(), "%s", text.c_str());
    }
  }

  double warning_distance_;
  // std::map: los robots salen en el log en orden alfabético, como en Python.
  std::map<std::string, Pose2D> initial_;
  std::map<std::string, Point2D> positions_;
  std::vector<rclcpp::Subscription<nav_msgs::msg::Odometry>::SharedPtr> subs_;
  rclcpp::Publisher<std_msgs::msg::Float64>::SharedPtr pub_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // std::make_shared crea el nodo y devuelve un std::shared_ptr
  // (rclcpp::Node::SharedPtr): spin lo comparte mientras procesa callbacks.
  rclcpp::spin(std::make_shared<FleetMonitor>());
  rclcpp::shutdown();
  return 0;
}
