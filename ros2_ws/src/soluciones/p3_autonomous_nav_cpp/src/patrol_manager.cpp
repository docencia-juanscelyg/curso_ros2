// Gestor de patrulla autónoma independiente del stack de navegación (proyecto P3, C++).
//
// Qué hace
//   Patrulla una lista de waypoints con nombre (config/patrol.yaml) enviando cada
//   uno con la acción nav2_msgs/action/NavigateToPose. Funciona igual con Nav2 que
//   con EasyNav (a través de easynav_nav2_bridge). Mismo comportamiento, nombres y
//   parámetros que la versión Python:
//   - nodo gestionado: configure lee y valida la ruta, activate patrulla,
//     deactivate cancela el objetivo (el stack detiene el robot);
//   - servicio ~/pause (std_srvs/srv/SetBool): true pausa, false reanuda;
//   - topic patrol_status (curso_interfaces/msg/PatrolStatus, el mensaje de P1);
//   - reintentos y abandono de objetivos fallidos (PatrolPlan);
//   - no envía el primer objetivo hasta que el stack está listo: acción
//     disponible y TF global_frame -> robot_frame publicada por el localizador;
//     después espera start_delay segundos.
//
// Conceptos de ROS 2 que integra (todo el curso)
//   Parámetros desde YAML (1.7), servicios (1.5), acciones con feedback y
//   cancelación (1.6), mensajes propios (1.4), TF2 (2.1), nodos gestionados (2.6),
//   tiempo simulado (2.3) y navegación con Nav2 o EasyNav (3.2-3.5).
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-up-to p3_autonomous_nav_cpp
//   source install/setup.bash
//   ros2 launch p3_autonomous_nav_cpp p3.launch.py stack:=easynav
//   ros2 service call /patrol_manager/pause std_srvs/srv/SetBool "{data: true}"
//
// Documentación oficial
//   https://design.ros2.org/articles/node_lifecycle.html
//   https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/

#include <chrono>
#include <cmath>
#include <limits>
#include <memory>
#include <string>
#include <vector>

#include "action_msgs/msg/goal_status.hpp"
#include "curso_interfaces/msg/patrol_status.hpp"
#include "nav2_msgs/action/navigate_to_pose.hpp"
#include "p3_autonomous_nav_cpp/patrol_logic.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"
#include "rclcpp_lifecycle/lifecycle_node.hpp"
#include "std_srvs/srv/set_bool.hpp"
#include "tf2_ros/buffer.hpp"
#include "tf2_ros/transform_listener.hpp"

using namespace std::chrono_literals;
using CallbackReturn = rclcpp_lifecycle::node_interfaces::LifecycleNodeInterface::CallbackReturn;
using NavigateToPose = nav2_msgs::action::NavigateToPose;
using GoalHandle = rclcpp_action::ClientGoalHandle<NavigateToPose>;
using curso_interfaces::msg::PatrolStatus;
using p3_autonomous_nav_cpp::PatrolPlan;
using p3_autonomous_nav_cpp::Waypoint;

class PatrolManager : public rclcpp_lifecycle::LifecycleNode
{
public:
  PatrolManager()
  : LifecycleNode("patrol_manager")
  {
    // La ruta: una lista de nombres y un parámetro waypoints.<nombre> = [x, y, yaw].
    // ERROR TÍPICO: no declarar los parámetros que vienen del YAML; sin
    // declararlos, get_parameter lanza ParameterNotDeclaredException.
    for (const auto & name :
      declare_parameter<std::vector<std::string>>("waypoint_names", {"inicio"}))
    {
      declare_parameter<std::vector<double>>("waypoints." + name, {0.0, 0.0, 0.0});
    }
    declare_parameter<int>("laps", 0);              // 0 = sin fin
    declare_parameter<int>("max_retries", 1);
    declare_parameter<double>("goal_timeout", 180.0);
    declare_parameter<double>("status_rate_hz", 2.0);
    declare_parameter<std::string>("action_name", "navigate_to_pose");
    declare_parameter<std::string>("global_frame", "map");
    declare_parameter<std::string>("robot_frame", "base_footprint");
    declare_parameter<double>("start_delay", 2.0);    // [s] tras ver el stack listo

    // TF2 (módulo 2.1): solo para saber si el localizador ya publica
    // global_frame -> robot_frame. spin_thread = false: el listener usa el
    // executor del propio nodo, no un hilo aparte.
    tf_buffer_ = std::make_unique<tf2_ros::Buffer>(get_clock());
    tf_listener_ = std::make_unique<tf2_ros::TransformListener>(*tf_buffer_, this, false);
  }

  // --- Transiciones del ciclo de vida ----------------------------------------
  CallbackReturn on_configure(const rclcpp_lifecycle::State &) override
  {
    std::vector<Waypoint> waypoints;
    std::string route;
    // Copiamos la lista: as_string_array() devuelve una referencia a un objeto
    // temporal (el rclcpp::Parameter que devuelve get_parameter) y recorrerla
    // directamente en el for dejaría una referencia colgante.
    const std::vector<std::string> names = get_parameter("waypoint_names").as_string_array();
    for (const auto & name : names) {
      const auto v = get_parameter("waypoints." + name).as_double_array();
      // Validar aquí permite rechazar la transición: el nodo vuelve a
      // unconfigured en vez de patrullar con una ruta rota.
      if (v.size() != 3) {
        RCLCPP_ERROR(get_logger(), "waypoints.%s debe ser [x, y, yaw]", name.c_str());
        return CallbackReturn::FAILURE;
      }
      waypoints.push_back({name, v[0], v[1], v[2]});
      route += (route.empty() ? "" : " -> ") + name;
    }
    try {
      plan_ = std::make_unique<PatrolPlan>(
        waypoints, get_parameter("laps").as_int(), get_parameter("max_retries").as_int());
    } catch (const std::invalid_argument & ex) {
      RCLCPP_ERROR(get_logger(), "%s", ex.what());
      return CallbackReturn::FAILURE;
    }

    client_ = rclcpp_action::create_client<NavigateToPose>(
      this, get_parameter("action_name").as_string());
    // create_publisher de un LifecycleNode devuelve un LifecyclePublisher: solo
    // publica cuando el nodo está activo.
    status_pub_ = create_publisher<PatrolStatus>("patrol_status", 10);
    pause_srv_ = create_service<std_srvs::srv::SetBool>(
      "~/pause",
      [this](const std_srvs::srv::SetBool::Request::SharedPtr req,
      std_srvs::srv::SetBool::Response::SharedPtr res) {on_pause(*req, *res);});
    const auto laps = get_parameter("laps").as_int();
    RCLCPP_INFO(
      get_logger(), "Configurado: %s (%s vueltas)", route.c_str(),
      laps ? std::to_string(laps).c_str() : "sin fin");
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_activate(const rclcpp_lifecycle::State & state) override
  {
    // La clase base activa los publicadores gestionados.
    // ERROR TÍPICO: no llamarla; patrol_status no publicaría nada.
    LifecycleNode::on_activate(state);
    state_ = PatrolStatus::STATE_MOVING;
    goal_pending_ = true;
    // Timer de control (10 Hz) y de estado (status_rate_hz), con el reloj del
    // nodo (create_timer, no create_wall_timer): con use_sim_time, el de Gazebo.
    control_timer_ = create_timer(100ms, [this]() {on_control();});
    status_timer_ = create_timer(
      std::chrono::duration<double>(1.0 / get_parameter("status_rate_hz").as_double()),
      [this]() {publish_status();});
    RCLCPP_INFO(get_logger(), "Activo: patrullando");
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_deactivate(const rclcpp_lifecycle::State & state) override
  {
    cancel_goal();
    state_ = PatrolStatus::STATE_IDLE;
    publish_status();
    control_timer_.reset();
    status_timer_.reset();
    LifecycleNode::on_deactivate(state);
    RCLCPP_INFO(get_logger(), "Inactivo: patrulla detenida");
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_cleanup(const rclcpp_lifecycle::State &) override
  {
    release();
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_shutdown(const rclcpp_lifecycle::State &) override
  {
    cancel_goal();
    control_timer_.reset();
    status_timer_.reset();
    release();
    return CallbackReturn::SUCCESS;
  }

private:
  void release()
  {
    client_.reset();
    pause_srv_.reset();
    status_pub_.reset();
    plan_.reset();
  }

  double now_s() {return now().seconds();}

  void check_stack_ready()
  {
    const auto global_frame = get_parameter("global_frame").as_string();
    const auto robot_frame = get_parameter("robot_frame").as_string();
    // ERROR TÍPICO: enviar el objetivo en cuanto action_server_is_ready(). Con
    // EasyNav, easynav_nav2_bridge ofrece la acción antes de que EasyNav esté
    // activo, acepta el objetivo y este se pierde: el robot no se mueve y el
    // puente ignora los objetivos siguientes. Los localizadores de los dos
    // stacks solo publican map -> odom cuando están activos. canTransform sin
    // timeout no bloquea: se vuelve a mirar en el siguiente ciclo del timer.
    if (!client_->action_server_is_ready() ||
      !tf_buffer_->canTransform(global_frame, robot_frame, tf2::TimePointZero))
    {
      return;
    }
    stack_ready_ = true;
    const double delay = get_parameter("start_delay").as_double();
    retry_at_ = now_s() + delay;
    RCLCPP_INFO(
      get_logger(), "Stack listo (acción y TF %s -> %s); primer objetivo en %.0f s",
      global_frame.c_str(), robot_frame.c_str(), delay);
  }

  // --- Patrulla ----------------------------------------------------------------
  void on_control()
  {
    if (!plan_ || !client_ || state_ != PatrolStatus::STATE_MOVING) {
      return;
    }
    if (goal_pending_) {
      if (now_s() < retry_at_) {
        return;
      }
      if (!stack_ready_) {
        check_stack_ready();
        return;
      }
      // action_server_is_ready() no bloquea: si el servidor ha desaparecido,
      // lo intentamos en el siguiente ciclo.
      if (client_->action_server_is_ready()) {
        send_current_goal();
      }
      return;
    }
    if (goal_handle_ && now_s() - goal_start_ > get_parameter("goal_timeout").as_double()) {
      RCLCPP_WARN(get_logger(), "%s: timeout, se cancela", plan_->current().name.c_str());
      // El resultado (CANCELED) llegará a on_result y contará como fallo.
      client_->async_cancel_goal(goal_handle_);
      goal_start_ = std::numeric_limits<double>::infinity();   // no volver a cancelar
    }
  }

  void send_current_goal()
  {
    const auto & wp = plan_->current();
    NavigateToPose::Goal goal;
    goal.pose.header.frame_id = get_parameter("global_frame").as_string();
    goal.pose.header.stamp = now();
    goal.pose.pose.position.x = wp.x;
    goal.pose.pose.position.y = wp.y;
    goal.pose.pose.orientation.z = std::sin(wp.yaw / 2.0);
    goal.pose.pose.orientation.w = std::cos(wp.yaw / 2.0);
    goal_pending_ = false;
    // La distancia del objetivo anterior ya no vale: 0 hasta el primer feedback.
    distance_remaining_ = 0.0F;
    const unsigned int seq = ++goal_seq_;
    RCLCPP_INFO(get_logger(), "Hacia %s (%.2f, %.2f)", wp.name.c_str(), wp.x, wp.y);

    // Capturamos seq en las lambdas: si el objetivo se cancela (pausa) y se envía
    // otro, las respuestas del antiguo se reconocen y se ignoran.
    // ERROR TÍPICO: no distinguir objetivos viejos de nuevos; el CANCELED de una
    // pausa se interpretaría como un fallo del objetivo nuevo.
    rclcpp_action::Client<NavigateToPose>::SendGoalOptions options;
    options.goal_response_callback = [this, seq](GoalHandle::SharedPtr handle) {
        if (seq != goal_seq_) {
          return;
        }
        if (!handle && !accepted_any_) {
          // bt_navigator (Nav2) crea la acción al configurarse pero rechaza
          // objetivos hasta activarse: un rechazo al arrancar no es un fallo.
          RCLCPP_INFO(
            get_logger(), "Objetivo rechazado: el stack aún no está activo; reintento en 2 s");
          retry_at_ = now_s() + 2.0;
          goal_pending_ = true;
          return;
        }
        if (!handle) {
          RCLCPP_WARN(get_logger(), "Objetivo rechazado");
          handle_failure();
          return;
        }
        goal_handle_ = handle;
        accepted_any_ = true;
        goal_start_ = now_s();
      };
    options.feedback_callback = [this](GoalHandle::SharedPtr,
      const std::shared_ptr<const NavigateToPose::Feedback> feedback) {
        distance_remaining_ = feedback->distance_remaining;
      };
    options.result_callback = [this, seq](const GoalHandle::WrappedResult & result) {
        on_result(result, seq);
      };
    client_->async_send_goal(goal, options);
  }

  void on_result(const GoalHandle::WrappedResult & result, unsigned int seq)
  {
    if (seq != goal_seq_ || !plan_) {
      return;
    }
    goal_handle_.reset();
    if (state_ != PatrolStatus::STATE_MOVING) {
      return;   // cancelado por una pausa o una desactivación: no cuenta
    }
    const std::string name = plan_->current().name;
    if (result.code == rclcpp_action::ResultCode::SUCCEEDED) {
      RCLCPP_INFO(get_logger(), "%s alcanzado", name.c_str());
      plan_->on_success();
      if (plan_->finished()) {
        state_ = PatrolStatus::STATE_FINISHED;
        RCLCPP_INFO(
          get_logger(), "Patrulla terminada: %d vueltas, %d objetivos abandonados",
          plan_->laps_completed(), plan_->skipped());
        return;
      }
      goal_pending_ = true;
    } else {
      RCLCPP_WARN(
        get_logger(), "%s ha fallado (estado %d)", name.c_str(), static_cast<int>(result.code));
      handle_failure();
    }
  }

  void handle_failure()
  {
    const std::string failed = plan_->current().name;
    if (plan_->on_failure() == PatrolPlan::FailureAction::Skip) {
      RCLCPP_WARN(
        get_logger(), "Se abandona %s; siguiente: %s", failed.c_str(),
        plan_->current().name.c_str());
      if (plan_->finished()) {
        state_ = PatrolStatus::STATE_FINISHED;
        return;
      }
    }
    goal_pending_ = true;
  }

  void cancel_goal()
  {
    if (goal_handle_ && client_) {
      client_->async_cancel_goal(goal_handle_);
    }
    goal_handle_.reset();
    // Invalidamos el objetivo en curso: sus respuestas se ignorarán.
    ++goal_seq_;
  }

  void on_pause(const std_srvs::srv::SetBool::Request & req, std_srvs::srv::SetBool::Response & res)
  {
    if (state_ == PatrolStatus::STATE_FINISHED) {
      res.success = false;
      res.message = "la patrulla ya ha terminado";
    } else if (req.data && state_ == PatrolStatus::STATE_MOVING) {
      cancel_goal();
      state_ = PatrolStatus::STATE_PAUSED;
      res.success = true;
      res.message = "patrulla en pausa";
    } else if (!req.data && state_ == PatrolStatus::STATE_PAUSED) {
      state_ = PatrolStatus::STATE_MOVING;
      goal_pending_ = true;
      res.success = true;
      res.message = "patrulla reanudada";
    } else {
      res.success = false;
      res.message = "nada que hacer en este estado";
    }
    RCLCPP_INFO(
      get_logger(), "~/pause(%s): %s", req.data ? "True" : "False", res.message.c_str());
  }

  void publish_status()
  {
    if (!status_pub_ || !plan_) {
      return;
    }
    PatrolStatus msg;
    msg.stamp = now();
    msg.state = state_;
    msg.current_waypoint = static_cast<uint32_t>(plan_->index());
    msg.total_waypoints = static_cast<uint32_t>(plan_->waypoints().size());
    msg.laps_completed = static_cast<uint32_t>(plan_->laps_completed());
    // En P3 la distancia está en metros (feedback de NavigateToPose).
    msg.distance_to_waypoint = distance_remaining_;
    status_pub_->publish(msg);
  }

  std::unique_ptr<PatrolPlan> plan_;
  rclcpp_action::Client<NavigateToPose>::SharedPtr client_;
  rclcpp_lifecycle::LifecyclePublisher<PatrolStatus>::SharedPtr status_pub_;
  rclcpp::Service<std_srvs::srv::SetBool>::SharedPtr pause_srv_;
  rclcpp::TimerBase::SharedPtr control_timer_, status_timer_;
  GoalHandle::SharedPtr goal_handle_;
  uint8_t state_{PatrolStatus::STATE_IDLE};
  unsigned int goal_seq_{0};
  bool goal_pending_{false};
  double goal_start_{0.0};
  float distance_remaining_{0.0F};
  bool accepted_any_{false};
  bool stack_ready_{false};        // acción + TF del localizador disponibles
  double retry_at_{0.0};
  std::unique_ptr<tf2_ros::Buffer> tf_buffer_;
  std::unique_ptr<tf2_ros::TransformListener> tf_listener_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<PatrolManager>();
  // Antes de que Ctrl+C invalide el contexto, se lleva el nodo a finalized con
  // la transición shutdown (como en P2): sin esto, en Rolling el destructor de
  // LifecycleNode avisa "LifecycleNode is not shut down".
  std::weak_ptr<PatrolManager> weak_node = node;
  rclcpp::contexts::get_global_default_context()->add_pre_shutdown_callback(
    [weak_node]() {
      if (auto n = weak_node.lock()) {
        n->shutdown();
      }
    });
  // Un LifecycleNode no es un rclcpp::Node: se pasa su interfaz base a spin.
  rclcpp::spin(node->get_node_base_interface());
  rclcpp::shutdown();
  return 0;
}
