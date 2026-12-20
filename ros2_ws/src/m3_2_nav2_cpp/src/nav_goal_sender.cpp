// nav_goal_sender.cpp — Recorre una lista de waypoints con la acción
// NavigateToPose de Nav2 (módulo 3.2, C++).
//
// Qué hace:
//   Lee del parámetro «waypoints» una lista plana [x1, y1, yaw1, x2, ...] (en el
//   frame «frame_id», por defecto map) y envía cada waypoint, uno tras otro,
//   como objetivo de la acción nav2_msgs/action/NavigateToPose:
//   - Mientras navega, informa del feedback cada feedback_period segundos.
//   - Al terminar cada objetivo informa del resultado y pasa al siguiente.
//   - Al final escribe un resumen y el programa termina.
//   El nombre de la acción es un parámetro (action_name): con el puente
//   easynav_nav2_bridge (módulo 3.5) el mismo nodo manda objetivos a EasyNav.
//
// Conceptos de ROS 2 que demuestra:
//   - Cliente de acción (rclcpp_action::Client) con SendGoalOptions: callbacks
//     de respuesta, feedback y resultado, sin bloquear nunca (módulos 1.6 y 2.5).
//   - La acción NavigateToPose de Nav2: objetivo, feedback y resultado.
//   - Terminar un nodo cuando acaba su trabajo con std::promise/std::future y
//     rclcpp::spin_until_future_complete.
//
// Cómo compilarlo y ejecutarlo:
//   colcon build --symlink-install --packages-select m3_2_nav2_cpp
//   source install/setup.bash
//   ros2 launch curso_navigation nav2.launch.py          # en otra terminal
//   ros2 run m3_2_nav2_cpp nav_goal_sender --ros-args -p use_sim_time:=true
//     (opcional: añadir -p waypoints:="[3.5, -0.5, 0.0, -3.0, 0.0, 3.14]")
// ERROR TÍPICO: terminar una línea de comentario // con una barra invertida:
// el preprocesador la une con la siguiente (aviso -Wcomment).
//
// Documentación oficial:
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html
//   https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/

#include <chrono>
#include <cmath>
#include <cstddef>
#include <future>
#include <memory>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

#include "action_msgs/msg/goal_status.hpp"
#include "lifecycle_msgs/msg/state.hpp"
#include "lifecycle_msgs/srv/get_state.hpp"
#include "m3_2_nav2_cpp/waypoints.hpp"
#include "nav2_msgs/action/navigate_to_pose.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"

using NavigateToPose = nav2_msgs::action::NavigateToPose;
using GoalHandle = rclcpp_action::ClientGoalHandle<NavigateToPose>;
using m3_2_nav2_cpp::parse_waypoints;
using m3_2_nav2_cpp::Waypoint;

class NavGoalSender : public rclcpp::Node
{
public:
  NavGoalSender()
  : Node("nav_goal_sender")
  {
    // --- Parámetros --------------------------------------------------------
    // Por defecto: cruzar la puerta hasta la sala este y volver al inicio.
    waypoints_ = parse_waypoints(
      declare_parameter("waypoints", std::vector<double>{3.5, -0.5, 0.0, -3.0, 0.0, 3.14}));
    frame_id_ = declare_parameter("frame_id", std::string("map"));
    const auto action_name = declare_parameter("action_name", std::string("navigate_to_pose"));
    feedback_period_ = declare_parameter("feedback_period", 2.0);
    // BT XML opcional (ruta absoluta); vacío = el BT por defecto de bt_navigator.
    behavior_tree_ = declare_parameter("behavior_tree", std::string(""));
    // Nodo gestionado (lifecycle) que sirve la acción: se espera a que esté
    // «active». Vacío = no comprobarlo (p. ej. con el puente de EasyNav).
    const auto navigator_node = declare_parameter("navigator_node", std::string("bt_navigator"));

    // --- Cliente de acción -------------------------------------------------
    client_ = rclcpp_action::create_client<NavigateToPose>(this, action_name);
    if (!navigator_node.empty()) {
      state_client_ = create_client<lifecycle_msgs::srv::GetState>(navigator_node + "/get_state");
    }
    last_feedback_log_ = now();
    start_time_ = now();
    goal_start_ = now();

    // Esperamos a Nav2 con un timer en lugar de wait_for_action_server()
    // bloqueante: el nodo sigue respondiendo (parámetros, /clock...).
    // ERROR TÍPICO: comprobar solo que el servidor de la acción existe.
    // bt_navigator lo crea al CONFIGURARSE, pero rechaza los objetivos hasta
    // que el lifecycle manager lo ACTIVA: hay que esperar al estado «active».
    // Lambdas en vez de std::bind: más cortas y sin placeholders.
    wait_timer_ = create_timer(std::chrono::seconds(1), [this]() {wait_for_server();});
    RCLCPP_INFO(
      get_logger(), "%zu waypoints en «%s»; esperando la acción /%s...", waypoints_.size(),
      frame_id_.c_str(), action_name.c_str());
  }

  // Future que se completa al terminar todos los waypoints: main() hace spin
  // hasta que esté listo y entonces el programa acaba.
  std::shared_future<void> done() {return done_.get_future().share();}

private:
  // Arranca el recorrido cuando la acción existe y el navegador está activo.
  void wait_for_server()
  {
    if (!client_->action_server_is_ready()) {
      return;
    }
    if (!state_client_) {
      start();
      return;
    }
    // Pregunta asíncrona al servicio <navigator_node>/get_state del nodo
    // gestionado; la respuesta llega a la lambda.
    if (state_request_pending_ || !state_client_->service_is_ready()) {
      return;
    }
    state_request_pending_ = true;
    state_client_->async_send_request(
      std::make_shared<lifecycle_msgs::srv::GetState::Request>(),
      [this](rclcpp::Client<lifecycle_msgs::srv::GetState>::SharedFuture future) {
        state_request_pending_ = false;
        if (future.get()->current_state.id == lifecycle_msgs::msg::State::PRIMARY_STATE_ACTIVE) {
          start();
        }
      });
  }

  // Detiene la espera y envía el primer waypoint.
  void start()
  {
    wait_timer_->cancel();
    RCLCPP_INFO(get_logger(), "Nav2 activo: empieza el recorrido");
    start_time_ = now();
    send_next();
  }

  // Envía el siguiente waypoint o termina si ya no quedan.
  void send_next()
  {
    if (index_ >= waypoints_.size()) {
      finish();
      return;
    }
    const auto [x, y, yaw] = waypoints_[index_];
    NavigateToPose::Goal goal;
    goal.pose.header.frame_id = frame_id_;
    goal.pose.header.stamp = now();
    goal.pose.pose.position.x = x;
    goal.pose.pose.position.y = y;
    goal.pose.pose.orientation.z = std::sin(yaw / 2.0);
    goal.pose.pose.orientation.w = std::cos(yaw / 2.0);
    goal.behavior_tree = behavior_tree_;
    RCLCPP_INFO(
      get_logger(), "Waypoint %zu/%zu: enviando (%.2f, %.2f, %.2f rad)", index_ + 1,
      waypoints_.size(), x, y, yaw);
    goal_start_ = now();
    // El primer informe de feedback llegará feedback_period s después.
    last_feedback_log_ = goal_start_;

    // Asíncrono: async_send_goal vuelve al momento; las tres fases de la acción
    // llegan por callbacks, así el executor sigue procesando el feedback.
    rclcpp_action::Client<NavigateToPose>::SendGoalOptions options;
    options.goal_response_callback = [this](const GoalHandle::SharedPtr & handle) {
        if (!handle) {
          RCLCPP_ERROR(get_logger(), "Waypoint %zu: objetivo RECHAZADO", index_ + 1);
          ++index_;
          send_next();
        }
      };
    options.feedback_callback = [this](
      GoalHandle::SharedPtr, const std::shared_ptr<const NavigateToPose::Feedback> fb) {
        on_feedback(*fb);
      };
    options.result_callback = [this](const GoalHandle::WrappedResult & result) {
        on_result(result);
      };
    client_->async_send_goal(goal, options);
  }

  // Informa del progreso como mucho una vez cada feedback_period segundos.
  void on_feedback(const NavigateToPose::Feedback & fb)
  {
    const auto stamp = now();
    if ((stamp - last_feedback_log_).seconds() < feedback_period_) {
      return;
    }
    last_feedback_log_ = stamp;
    const double nav_time = rclcpp::Duration(fb.navigation_time).seconds();
    RCLCPP_INFO(
      get_logger(), "  quedan %.2f m | %.1f s navegando | %d recuperaciones",
      fb.distance_remaining, nav_time, fb.number_of_recoveries);
  }

  // Informa del resultado del waypoint y pasa al siguiente.
  void on_result(const GoalHandle::WrappedResult & result)
  {
    const double elapsed = (now() - goal_start_).seconds();
    if (result.code == rclcpp_action::ResultCode::SUCCEEDED) {
      ++succeeded_;
      RCLCPP_INFO(get_logger(), "Waypoint %zu: SUCCEEDED en %.1f s", index_ + 1, elapsed);
    } else {
      // error_code y error_msg los rellena el servidor de Nav2 que falló
      // (planificador, controlador...): son la primera pista al depurar.
      const char * name = result.code == rclcpp_action::ResultCode::ABORTED ? "ABORTED" :
        result.code == rclcpp_action::ResultCode::CANCELED ? "CANCELED" : "UNKNOWN";
      RCLCPP_WARN(
        get_logger(), "Waypoint %zu: %s en %.1f s (error_code=%u, «%s»)", index_ + 1, name,
        elapsed, result.result->error_code, result.result->error_msg.c_str());
    }
    ++index_;
    send_next();
  }

  // Escribe el resumen y completa la promesa para terminar el programa.
  void finish()
  {
    RCLCPP_INFO(
      get_logger(), "Recorrido terminado: %zu/%zu waypoints alcanzados en %.1f s", succeeded_,
      waypoints_.size(), (now() - start_time_).seconds());
    done_.set_value();
  }

  std::vector<Waypoint> waypoints_;
  std::string frame_id_;
  std::string behavior_tree_;
  double feedback_period_;
  std::size_t index_{0};
  std::size_t succeeded_{0};
  rclcpp::Time last_feedback_log_;
  rclcpp::Time start_time_;
  rclcpp::Time goal_start_;
  std::promise<void> done_;
  // El SharedPtr del cliente debe vivir tanto como el nodo: si se destruye,
  // los callbacks del objetivo en curso no se llaman nunca.
  rclcpp_action::Client<NavigateToPose>::SharedPtr client_;
  rclcpp::Client<lifecycle_msgs::srv::GetState>::SharedPtr state_client_;
  bool state_request_pending_{false};
  rclcpp::TimerBase::SharedPtr wait_timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // rclcpp::Node::SharedPtr: spin_until_future_complete comparte la propiedad
  // del nodo con el executor interno.
  auto node = std::make_shared<NavGoalSender>();
  auto done = node->done();
  rclcpp::spin_until_future_complete(node, done);
  rclcpp::shutdown();
  return 0;
}
