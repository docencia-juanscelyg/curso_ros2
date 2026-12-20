// Patrulla con pausa sobre EasyNav (módulo 3.3, reto 4, C++).
//
// Qué hace
// --------
// easynav_patrol recorre en bucle los puntos de `waypoints` mandándolos uno a
// uno a EasyNav por /easynav_control (con easynav::GoalManagerClient), `laps`
// vueltas (0 = sin fin). Ofrece dos servicios std_srvs/srv/Trigger:
//   ~/pause   pausa la navegación en curso (el robot se para y conserva el objetivo)
//   ~/resume  la reanuda
// Si un punto falla, lo anota y sigue con el siguiente.
// Mismo nombre de nodo, parámetros, servicios y mensajes que la versión Python.
//
// Conceptos que demuestra
// -----------------------
// - Las órdenes PAUSE y RESUME del protocolo de EasyNav.
// - Exponer una funcionalidad de EasyNav como servicios ROS 2 propios.
// - Una máquina de estados dirigida por un timer, sin bloquear el executor.
//
// Cómo compilarlo y ejecutarlo
// ----------------------------
//   colcon build --symlink-install --packages-select m3_3_ej4_patrol_cpp
//   ros2 launch curso_navigation easynav.launch.py               # terminal 1
//   ros2 run m3_3_ej4_patrol_cpp easynav_patrol                  # terminal 2
//   ros2 service call /easynav_patrol/pause std_srvs/srv/Trigger   # terminal 3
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
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "std_srvs/srv/trigger.hpp"

using namespace std::chrono_literals;
using State = easynav::GoalManagerClient::State;
using Trigger = std_srvs::srv::Trigger;

namespace m3_3_ej4_patrol_cpp
{

// Devuelve "1 vuelta" o "n vueltas".
static std::string vueltas(int n)
{
  return std::to_string(n) + (n == 1 ? " vuelta" : " vueltas");
}

class EasyNavPatrol : public rclcpp::Node
{
public:
  EasyNavPatrol()
  : Node("easynav_patrol")
  {
    declare_parameter("waypoints", std::vector<double>{3.0, -1.0, 0.0, -3.0, 0.0, 3.14});
    declare_parameter("laps", 2);
    declare_parameter("frame_id", "map");

    const auto flat = get_parameter("waypoints").as_double_array();
    if (flat.empty() || flat.size() % 3 != 0) {
      throw std::invalid_argument("waypoints debe ser una lista x, y, yaw, x, y, yaw...");
    }
    for (size_t i = 0; i < flat.size(); i += 3) {
      waypoints_.push_back({flat[i], flat[i + 1], flat[i + 2]});
    }
    laps_ = static_cast<int>(get_parameter("laps").as_int());
    frame_id_ = get_parameter("frame_id").as_string();

    // Nombres privados (~/): /easynav_patrol/pause y /easynav_patrol/resume.
    // Lambdas con la firma (request, response) de un servicio de rclcpp.
    pause_srv_ = create_service<Trigger>(
      "~/pause", [this](const Trigger::Request::SharedPtr, Trigger::Response::SharedPtr res) {
        on_pause(*res);
      });
    resume_srv_ = create_service<Trigger>(
      "~/resume", [this](const Trigger::Request::SharedPtr, Trigger::Response::SharedPtr res) {
        on_resume(*res);
      });

    timer_ = create_wall_timer(100ms, [this]() {step();});
    const std::string laps = laps_ <= 0 ? "sin fin" : vueltas(laps_);
    RCLCPP_INFO(
      get_logger(), "Patrulla de %zu puntos, %s. Esperando a EasyNav...", waypoints_.size(),
      laps.c_str());
  }

private:
  struct Waypoint
  {
    double x, y, yaw;
  };

  bool navigating() const
  {
    return client_ && client_->get_state() == State::ACCEPTED_AND_NAVIGATING;
  }

  void on_pause(Trigger::Response & res)
  {
    // ERROR TÍPICO: pausar sin comprobar el estado. Sin navegación activa,
    // EasyNav responde REJECT y el cliente pasa a un estado de error.
    if (!navigating()) {
      res.success = false;
      res.message = "No hay ninguna navegación en curso";
    } else if (client_->is_paused()) {
      res.success = false;
      res.message = "La patrulla ya está en pausa";
    } else {
      // La confirmación (PAUSED) llega después por /easynav_control: aquí solo
      // se pide, sin esperar dentro del callback (bloquearía el executor).
      client_->pause();
      res.success = true;
      res.message = "Pausa pedida";
    }
  }

  void on_resume(Trigger::Response & res)
  {
    if (!navigating() || !client_->is_paused()) {
      res.success = false;
      res.message = "La patrulla no está en pausa";
    } else {
      client_->resume();
      res.success = true;
      res.message = "Reanudación pedida";
    }
  }

  void send_next()
  {
    index_++;
    if (index_ == static_cast<int>(waypoints_.size())) {
      index_ = 0;
      lap_++;
    }
    const auto & w = waypoints_[index_];
    geometry_msgs::msg::PoseStamped goal;
    goal.header.frame_id = frame_id_;
    goal.header.stamp = now();
    goal.pose.position.x = w.x;
    goal.pose.position.y = w.y;
    goal.pose.orientation.z = std::sin(w.yaw / 2.0);
    goal.pose.orientation.w = std::cos(w.yaw / 2.0);
    client_->send_goal(goal);
    RCLCPP_INFO(
      get_logger(), "Vuelta %d, punto %d/%zu: (%.2f, %.2f)", lap_, index_ + 1,
      waypoints_.size(), w.x, w.y);
  }

  void step()
  {
    // Como en m3_3_easynav_cpp: GoalManagerClient necesita shared_from_this(),
    // que no existe dentro del constructor.
    if (!client_) {
      client_ = std::make_shared<easynav::GoalManagerClient>(shared_from_this());
      return;
    }
    if (index_ < 0) {
      if (client_->is_connected()) {
        send_next();
      }
      return;
    }

    const State state = client_->get_state();
    if (state == State::ACCEPTED_AND_NAVIGATING) {
      const bool paused = client_->is_paused();
      if (paused != was_paused_) {
        was_paused_ = paused;
        RCLCPP_INFO(get_logger(), paused ? "PAUSED: robot parado" : "RESUMED: seguimos");
      }
      return;
    }
    if (state == State::NAVIGATION_FINISHED) {
      reached_++;
      RCLCPP_INFO(
        get_logger(), "Punto alcanzado en %d s", client_->get_result().navigation_time.sec);
    } else if (state == State::NAVIGATION_FAILED || state == State::NAVIGATION_REJECTED ||  // NOLINT
      state == State::NAVIGATION_CANCELLED || state == State::ERROR)
    {
      failed_++;
      RCLCPP_WARN(
        get_logger(), "Punto fallido: \"%s\". Paso al siguiente",
        client_->get_result().status_message.c_str());
    } else {
      return;  // SENT_GOAL: esperando la aceptación
    }

    client_->reset();
    was_paused_ = false;
    const bool last_of_lap = index_ == static_cast<int>(waypoints_.size()) - 1;
    if (last_of_lap && laps_ > 0 && lap_ >= laps_) {
      timer_->cancel();
      RCLCPP_INFO(
        get_logger(), "Patrulla terminada: %s, %d puntos alcanzados, %d fallidos. "
        "Ctrl+C para salir.", vueltas(lap_).c_str(), reached_, failed_);
    } else {
      send_next();
    }
  }

  std::vector<Waypoint> waypoints_;
  int laps_{2};
  std::string frame_id_;
  easynav::GoalManagerClient::SharedPtr client_;
  rclcpp::Service<Trigger>::SharedPtr pause_srv_;
  rclcpp::Service<Trigger>::SharedPtr resume_srv_;
  rclcpp::TimerBase::SharedPtr timer_;
  int index_{-1};
  int lap_{1};
  int reached_{0};
  int failed_{0};
  bool was_paused_{false};
};

}  // namespace m3_3_ej4_patrol_cpp

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<m3_3_ej4_patrol_cpp::EasyNavPatrol>();
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
