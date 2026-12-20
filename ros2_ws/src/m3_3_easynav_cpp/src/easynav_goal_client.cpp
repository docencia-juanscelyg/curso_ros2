// Cliente de EasyNav que recorre una secuencia de objetivos (módulo 3.3, C++).
//
// Qué hace
// --------
// easynav_goal_client manda a EasyNav, uno tras otro, los objetivos del
// parámetro `goals` usando el protocolo del topic /easynav_control
// (easynav_interfaces/msg/NavigationControl) a través de la clase
// easynav::GoalManagerClient, e informa de cada paso del protocolo:
//
//   REQUEST (nosotros) -> ACCEPT -> FEEDBACK ... FEEDBACK -> FINISHED
//                                                (o bien) -> FAILED / ERROR
//
// Tras un estado final hay que llamar a reset() antes de mandar otro objetivo.
// Mismo nombre de nodo, parámetros y mensajes que la versión Python
// (m3_3_easynav_py), para compararlas línea a línea.
//
// Parámetros: goals (lista plana x, y, yaw; por defecto
// [3.5, -0.5, 0.0, -3.0, 0.0, 3.14]), frame_id (map) y feedback_period (2.0 s).
//
// Conceptos que demuestra
// -----------------------
// - El protocolo de mando de EasyNav sobre un topic (no una acción).
// - easynav::GoalManagerClient (paquete easynav_system), que necesita un
//   rclcpp::Node::SharedPtr: por eso se crea después del constructor, con
//   shared_from_this().
// - Un nodo dirigido por un timer que consulta el estado del cliente.
//
// Cómo compilarlo y ejecutarlo
// ----------------------------
//   colcon build --symlink-install --packages-select m3_3_easynav_cpp
//   ros2 launch curso_navigation easynav.launch.py          # terminal 1
//   ros2 run m3_3_easynav_cpp easynav_goal_client           # terminal 2
//
// Documentación oficial
// ---------------------
//   https://easynavigation.github.io/latest/developer_guide/commanding.html

#include <chrono>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include "easynav_system/GoalManagerClient.hpp"
#include "geometry_msgs/msg/pose.hpp"
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "rclcpp/rclcpp.hpp"

using namespace std::chrono_literals;
using State = easynav::GoalManagerClient::State;

namespace m3_3_easynav_cpp
{

class EasyNavGoalClient : public rclcpp::Node
{
public:
  EasyNavGoalClient()
  : Node("easynav_goal_client")
  {
    declare_parameter("goals", std::vector<double>{3.5, -0.5, 0.0, -3.0, 0.0, 3.14});
    declare_parameter("frame_id", "map");
    declare_parameter("feedback_period", 2.0);

    const auto flat = get_parameter("goals").as_double_array();
    frame_id_ = get_parameter("frame_id").as_string();
    feedback_period_ = get_parameter("feedback_period").as_double();
    // ERROR TÍPICO: dar un número de valores que no es múltiplo de 3.
    if (flat.empty() || flat.size() % 3 != 0) {
      throw std::invalid_argument(
              "El parámetro goals debe ser una lista x, y, yaw, x, y, yaw...");
    }
    for (size_t i = 0; i < flat.size(); i += 3) {
      goals_.push_back({flat[i], flat[i + 1], flat[i + 2]});
    }

    // Un timer a 10 Hz hace avanzar la misión consultando el estado del
    // cliente: los callbacks del suscriptor de GoalManagerClient solo se
    // ejecutan si el executor está libre, así que nada de bucles con sleep.
    // Lambda en lugar de std::bind: más legible y sin placeholders.
    timer_ = create_wall_timer(100ms, [this]() {step();});
    RCLCPP_INFO(
      get_logger(), "%zu objetivos en el frame \"%s\". Esperando a EasyNav en "
      "/easynav_control...", goals_.size(), frame_id_.c_str());
  }

private:
  struct Goal
  {
    double x, y, yaw;
  };

  void send_next()
  {
    current_++;
    const auto & g = goals_[current_];
    geometry_msgs::msg::PoseStamped goal;
    goal.header.frame_id = frame_id_;
    goal.header.stamp = now();
    goal.pose.position.x = g.x;
    goal.pose.position.y = g.y;
    goal.pose.orientation.z = std::sin(g.yaw / 2.0);
    goal.pose.orientation.w = std::cos(g.yaw / 2.0);
    accepted_logged_ = false;
    has_last_pose_ = false;
    covered_ = 0.0;
    client_->send_goal(goal);
    RCLCPP_INFO(
      get_logger(), "[%d/%zu] REQUEST -> (%.2f, %.2f, yaw %.2f)", current_ + 1,
      goals_.size(), g.x, g.y, g.yaw);
  }

  void step()
  {
    // GoalManagerClient pide un rclcpp::Node::SharedPtr para crear su
    // publicador y su suscriptor en ESTE nodo. shared_from_this() no funciona
    // dentro del constructor (el shared_ptr aún no existe): lo creamos aquí,
    // en el primer ciclo del timer.
    // ERROR TÍPICO: llamar a shared_from_this() en el constructor ->
    // excepción std::bad_weak_ptr al arrancar.
    if (!client_) {
      client_ = std::make_shared<easynav::GoalManagerClient>(shared_from_this());
      return;
    }

    if (current_ < 0) {
      // ERROR TÍPICO: publicar el objetivo nada más arrancar; si EasyNav aún no
      // está suscrito, el mensaje se pierde y nadie responde. is_connected()
      // comprueba que hay más de un suscriptor (el nuestro + EasyNav).
      if (client_->is_connected()) {
        send_next();
      }
      return;
    }

    const State state = client_->get_state();
    if (state == State::ACCEPTED_AND_NAVIGATING) {
      if (!accepted_logged_) {
        accepted_logged_ = true;
        RCLCPP_INFO(get_logger(), "ACCEPT: EasyNav acepta el objetivo y empieza a navegar");
      }
      log_feedback();
    } else if (state == State::NAVIGATION_FINISHED) {
      const auto & result = client_->get_result();
      const double secs = rclcpp::Duration(result.navigation_time).seconds();
      finished_++;
      RCLCPP_INFO(
        get_logger(), "FINISHED: \"%s\" en %.1f s, %.2f m recorridos, a %.2f m del objetivo",
        result.status_message.c_str(), secs, covered_, result.distance_to_goal);
      next_or_finish();
    } else if (state == State::NAVIGATION_FAILED || state == State::NAVIGATION_REJECTED ||  // NOLINT
      state == State::NAVIGATION_CANCELLED || state == State::ERROR)
    {
      RCLCPP_ERROR(
        get_logger(), "Navegación terminada sin éxito: \"%s\"",
        client_->get_result().status_message.c_str());
      next_or_finish();
    }
  }

  void log_feedback()
  {
    const auto & fb = client_->get_feedback();
    const auto & pose = fb.current_pose.pose;
    // EasyNav aún no rellena distance_covered (ToDo en GoalManager.cpp): la
    // calculamos sumando los desplazamientos entre feedbacks sucesivos.
    if (has_last_pose_) {
      covered_ += std::hypot(
        pose.position.x - last_pose_.position.x, pose.position.y - last_pose_.position.y);
    }
    last_pose_ = pose;
    has_last_pose_ = true;
    const double t = now().seconds();
    if (t - last_feedback_log_ >= feedback_period_) {
      last_feedback_log_ = t;
      RCLCPP_INFO(
        get_logger(), "FEEDBACK: t=%5.1f s  pose=(%5.2f, %5.2f)  quedan %.2f m  recorridos %.2f m",
        rclcpp::Duration(fb.navigation_time).seconds(), pose.position.x, pose.position.y,
        fb.distance_to_goal, covered_);
    }
  }

  void next_or_finish()
  {
    // ERROR TÍPICO: olvidar reset(). En un estado final, el cliente ignora
    // cualquier send_goal().
    client_->reset();
    if (current_ + 1 < static_cast<int>(goals_.size())) {
      send_next();
    } else {
      timer_->cancel();
      RCLCPP_INFO(
        get_logger(), "Misión terminada: %d/%zu objetivos alcanzados. Ctrl+C para salir.",
        finished_, goals_.size());
    }
  }

  std::vector<Goal> goals_;
  std::string frame_id_;
  double feedback_period_{2.0};
  // Smart pointers: el cliente y el timer los comparte el nodo con rclcpp; se
  // destruyen solos cuando el nodo deja de existir.
  easynav::GoalManagerClient::SharedPtr client_;
  rclcpp::TimerBase::SharedPtr timer_;
  int current_{-1};
  bool accepted_logged_{false};
  bool has_last_pose_{false};
  geometry_msgs::msg::Pose last_pose_;
  double covered_{0.0};
  double last_feedback_log_{0.0};
  int finished_{0};
};

}  // namespace m3_3_easynav_cpp

int main(int argc, char ** argv)
{
  // rclcpp::init prepara el contexto de ROS 2; spin atiende timers y
  // suscripciones hasta Ctrl+C; shutdown libera el contexto.
  rclcpp::init(argc, argv);
  auto node = std::make_shared<m3_3_easynav_cpp::EasyNavGoalClient>();
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
