// Benchmark de navegación: misma ruta, mismas métricas, cualquier stack (módulo 3.5, C++).
//
// Qué hace
//   Recorre `runs` veces una ruta de objetivos (parámetro `waypoints`) enviando
//   cada uno con la acción nav2_msgs/action/NavigateToPose. Nav2 la ofrece de
//   serie y EasyNav a través de su puente (easynav_nav2_bridge): el mismo cliente
//   compara los dos stacks sin cambiar una línea. Mide, con el reloj del nodo
//   (el de Gazebo), éxito, duración, latencia de reacción, distancia recorrida,
//   error final (TF map -> base_footprint), suavidad y regularidad de /cmd_vel,
//   y publica un m3_5_benchmark_interfaces/msg/NavTrial por objetivo en
//   /benchmark/trials. Mismo comportamiento y nombres que la versión Python.
//
// Conceptos de ROS 2 que demuestra
//   - Cliente de acción asíncrono (rclcpp_action::Client): async_send_goal con
//     SendGoalOptions (callbacks de respuesta y de resultado) y async_cancel_goal.
//   - Una máquina de estados dirigida por callbacks y un timer (sin bloquear).
//   - TF2 (tf2_ros::Buffer::lookupTransform) para medir el error final en map.
//   - Un mensaje propio para guardar resultados en un bag.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-up-to m3_5_benchmark_cpp
//   source install/setup.bash
//   ros2 run m3_5_benchmark_cpp nav_benchmark --ros-args -p use_sim_time:=true -p stack:=nav2
//   ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=nav2 language:=cpp
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html
//   https://easynavigation.github.io/latest/developer_guide/commanding.html

#include <chrono>
#include <cmath>
#include <memory>
#include <string>
#include <tuple>
#include <vector>

#include "geometry_msgs/msg/twist_stamped.hpp"
#include "m3_5_benchmark_cpp/metrics.hpp"
#include "m3_5_benchmark_interfaces/msg/nav_trial.hpp"
#include "nav2_msgs/action/navigate_to_pose.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"
#include "tf2/exceptions.hpp"
#include "tf2_ros/buffer.hpp"
#include "tf2_ros/transform_listener.hpp"

using namespace std::chrono_literals;
using NavigateToPose = nav2_msgs::action::NavigateToPose;
using GoalHandle = rclcpp_action::ClientGoalHandle<NavigateToPose>;
using m3_5_benchmark_interfaces::msg::NavTrial;

class NavBenchmark : public rclcpp::Node
{
public:
  NavBenchmark()
  : Node("nav_benchmark")
  {
    // --- Parámetros -------------------------------------------------------
    // Ruta: lista plana [x0, y0, yaw0, x1, y1, yaw1, ...] en el frame map.
    const auto flat = declare_parameter<std::vector<double>>(
      "waypoints", {3.5, -0.5, 0.0, -3.5, 2.8, 3.1416, -3.0, 0.0, 0.0});
    runs_ = declare_parameter<int>("runs", 3);
    stack_ = declare_parameter<std::string>("stack", "unknown");
    goal_timeout_ = declare_parameter<double>("goal_timeout", 120.0);
    delay_ = declare_parameter<double>("start_delay", 5.0);
    inter_goal_delay_ = declare_parameter<double>("inter_goal_delay", 1.0);
    const auto action_name = declare_parameter<std::string>("action_name", "navigate_to_pose");
    global_frame_ = declare_parameter<std::string>("global_frame", "map");
    robot_frame_ = declare_parameter<std::string>("robot_frame", "base_footprint");

    // ERROR TÍPICO: un número de valores que no es múltiplo de 3. Mejor fallar
    // al arrancar con un mensaje claro que a mitad del experimento.
    if (flat.empty() || flat.size() % 3 != 0) {
      throw std::invalid_argument("waypoints debe tener 3 valores (x, y, yaw) por objetivo");
    }
    for (std::size_t i = 0; i < flat.size(); i += 3) {
      waypoints_.emplace_back(flat[i], flat[i + 1], flat[i + 2]);
    }

    // --- Comunicación -----------------------------------------------------
    // Cliente de la acción: mismo nombre en Nav2 y en el puente de EasyNav.
    client_ = rclcpp_action::create_client<NavigateToPose>(this, action_name);
    // Lambdas en lugar de std::bind: más legibles y el compilador comprueba la
    // firma del callback directamente.
    cmd_sub_ = create_subscription<geometry_msgs::msg::TwistStamped>(
      "/cmd_vel", 10, [this](const geometry_msgs::msg::TwistStamped & msg) {on_cmd(msg);});
    odom_sub_ = create_subscription<nav_msgs::msg::Odometry>(
      "/odom", 10, [this](const nav_msgs::msg::Odometry & msg) {on_odom(msg);});
    // Resultados: reliable con historial amplio (si el bag arranca un poco tarde,
    // no se pierde ninguno ya publicado).
    trial_pub_ = create_publisher<NavTrial>("/benchmark/trials", 50);
    // TF: el TransformListener de C++ tiene su propio hilo para rellenar el buffer.
    tf_buffer_ = std::make_unique<tf2_ros::Buffer>(get_clock());
    tf_listener_ = std::make_shared<tf2_ros::TransformListener>(*tf_buffer_);

    // Un timer a 10 Hz (reloj del nodo: con use_sim_time, el de Gazebo) hace
    // avanzar la máquina de estados. Nada bloquea.
    timer_ = create_timer(100ms, [this]() {on_timer();});

    RCLCPP_INFO(
      get_logger(), "nav_benchmark [%s]: %zu objetivos x %d repeticiones; esperando a la acción "
      "'%s'...", stack_.c_str(), waypoints_.size(), runs_, action_name.c_str());
  }

  bool done() const {return done_;}

private:
  double now_s() {return now().seconds();}

  void on_timer()
  {
    if (done_) {
      return;
    }
    if (!server_ready_) {
      // action_server_is_ready() no bloquea (a diferencia de wait_for_action_server()).
      if (client_->action_server_is_ready()) {
        server_ready_ = true;
        wait_start_ = now_s();
        RCLCPP_INFO(
          get_logger(), "Servidor de acción disponible; primer objetivo en %.0f s", delay_);
      }
      return;
    }
    if (!goal_handle_ && !goal_active_ && !waiting_) {
      if (now_s() - wait_start_ >= delay_) {
        send_next_goal();
      }
      return;
    }
    if (goal_active_ && !timed_out_ && now_s() - metrics_.start_time() > goal_timeout_) {
      // Un objetivo que no termina no debe colgar el experimento: se cancela.
      timed_out_ = true;
      RCLCPP_WARN(
        get_logger(), "Objetivo %u sin terminar tras %.0f s: se cancela", goal_index_,
        goal_timeout_);
      client_->async_cancel_goal(goal_handle_);
    }
  }

  void send_next_goal()
  {
    const auto [x, y, yaw] = waypoints_[goal_index_];
    NavigateToPose::Goal goal;
    goal.pose.header.frame_id = global_frame_;
    goal.pose.header.stamp = now();
    goal.pose.pose.position.x = x;
    goal.pose.pose.position.y = y;
    goal.pose.pose.orientation.z = std::sin(yaw / 2.0);
    goal.pose.pose.orientation.w = std::cos(yaw / 2.0);
    waiting_ = true;
    RCLCPP_INFO(
      get_logger(), "[run %u] objetivo %u: (%.2f, %.2f, %.2f)", run_, goal_index_, x, y, yaw);

    // async_send_goal no bloquea: los callbacks llegan por el executor.
    // ERROR TÍPICO: esperar el futuro con spin_until_future_complete() dentro de
    // un callback: el nodo se bloquea esperándose a sí mismo (módulo 2.5).
    rclcpp_action::Client<NavigateToPose>::SendGoalOptions options;
    options.goal_response_callback = [this](GoalHandle::SharedPtr handle) {
        waiting_ = false;
        if (!handle && !accepted_any_) {
          // La acción existe antes de que el stack esté listo: bt_navigator de
          // Nav2 la crea al configurarse pero rechaza objetivos hasta activarse.
          // Un rechazo antes del primer objetivo aceptado no cuenta: se reintenta.
          // ERROR TÍPICO: suponer que action_server_is_ready() == «el stack está listo».
          RCLCPP_INFO(
            get_logger(), "Objetivo rechazado: el stack aún no está activo; reintento en 2 s");
          wait_start_ = now_s();
          delay_ = 2.0;
          return;
        }
        if (!handle) {
          metrics_.reset(now_s());
          finish_trial("REJECTED", false);
          return;
        }
        goal_handle_ = handle;
        accepted_any_ = true;
        goal_active_ = true;
        timed_out_ = false;
        // El intento empieza al aceptarse el objetivo.
        metrics_.reset(now_s());
      };
    options.result_callback = [this](const GoalHandle::WrappedResult & result) {
        std::string status;
        switch (result.code) {
          case rclcpp_action::ResultCode::SUCCEEDED: status = "SUCCEEDED"; break;
          case rclcpp_action::ResultCode::ABORTED: status = "ABORTED"; break;
          case rclcpp_action::ResultCode::CANCELED: status = "CANCELED"; break;
          default: status = "UNKNOWN"; break;
        }
        if (timed_out_) {
          status = "TIMEOUT";
        }
        finish_trial(status, result.code == rclcpp_action::ResultCode::SUCCEEDED);
      };
    client_->async_send_goal(goal, options);
  }

  void on_cmd(const geometry_msgs::msg::TwistStamped & msg)
  {
    if (!goal_active_) {
      return;
    }
    // Marca de tiempo del mensaje si la trae; si viene a cero, la de llegada.
    const double stamp = rclcpp::Time(msg.header.stamp).seconds();
    metrics_.add_cmd(stamp > 0.0 ? stamp : now_s(), msg.twist.linear.x, msg.twist.angular.z);
  }

  void on_odom(const nav_msgs::msg::Odometry & msg)
  {
    if (goal_active_) {
      metrics_.add_odom(msg.pose.pose.position.x, msg.pose.pose.position.y);
    }
  }

  void finish_trial(const std::string & status, bool success)
  {
    goal_active_ = false;
    goal_handle_.reset();
    const auto [x, y, yaw] = waypoints_[goal_index_];

    NavTrial trial;
    trial.header.stamp = now();
    trial.header.frame_id = global_frame_;
    trial.stack = stack_;
    trial.language = "cpp";
    trial.run = run_;
    trial.goal_index = goal_index_;
    trial.goal_x = x;
    trial.goal_y = y;
    trial.goal_yaw = yaw;
    trial.success = success;
    trial.status = status;
    trial.duration = now_s() - metrics_.start_time();
    trial.reaction_latency = metrics_.reaction_time().value_or(-1.0);
    trial.path_length = metrics_.path_length();
    std::tie(trial.final_error, trial.final_yaw_error) = final_errors(x, y, yaw);
    trial.mean_abs_linear_acc = metrics_.mean_abs_linear_acc();
    trial.mean_abs_angular_acc = metrics_.mean_abs_angular_acc();
    trial.cmd_period_mean = metrics_.cmd_period_mean();
    trial.cmd_period_max = metrics_.cmd_period_max();
    trial.cmd_count = metrics_.cmd_count();
    trial_pub_->publish(trial);
    results_.push_back(trial);

    RCLCPP_INFO(
      get_logger(), "[run %u] objetivo %u: %s en %.1f s, %.2f m, error %.2f m, reacción %.2f s, "
      "periodo cmd %.0f/%.0f ms", trial.run, trial.goal_index, status.c_str(), trial.duration,
      trial.path_length, trial.final_error, trial.reaction_latency,
      trial.cmd_period_mean * 1000.0, trial.cmd_period_max * 1000.0);

    // Siguiente objetivo (o siguiente repetición).
    if (++goal_index_ >= waypoints_.size()) {
      goal_index_ = 0;
      ++run_;
    }
    if (run_ >= static_cast<unsigned int>(runs_)) {
      print_summary();
      done_ = true;
    } else {
      wait_start_ = now_s();
      delay_ = inter_goal_delay_;
    }
  }

  std::pair<double, double> final_errors(double x, double y, double yaw)
  {
    try {
      // TimePointZero = «la transformada más reciente disponible».
      const auto tf = tf_buffer_->lookupTransform(global_frame_, robot_frame_, tf2::TimePointZero);
      const auto & t = tf.transform.translation;
      const auto & q = tf.transform.rotation;
      const double robot_yaw = m3_5_benchmark_cpp::yaw_from_quaternion(q.x, q.y, q.z, q.w);
      return {std::hypot(x - t.x, y - t.y),
        std::abs(m3_5_benchmark_cpp::angle_diff(yaw, robot_yaw))};
    } catch (const tf2::TransformException & ex) {
      RCLCPP_WARN(get_logger(), "Sin TF para el error final: %s", ex.what());
      return {-1.0, -1.0};
    }
  }

  void print_summary()
  {
    std::size_t ok = 0;
    double total = 0.0;
    for (const auto & r : results_) {
      if (r.success) {
        ++ok;
        total += r.duration;
      }
    }
    RCLCPP_INFO(
      get_logger(), "Fin [%s]: %zu/%zu objetivos alcanzados (%.0f %%), duración media %.1f s",
      stack_.c_str(), ok, results_.size(), 100.0 * static_cast<double>(ok) /
      static_cast<double>(results_.size()), ok ? total / static_cast<double>(ok) : 0.0);
  }

  // Parámetros
  std::vector<std::tuple<double, double, double>> waypoints_;
  int runs_;
  std::string stack_, global_frame_, robot_frame_;
  double goal_timeout_, delay_, inter_goal_delay_;
  // Estado
  unsigned int run_{0}, goal_index_{0};
  bool server_ready_{false}, waiting_{false}, goal_active_{false}, timed_out_{false}, done_{false};
  bool accepted_any_{false};
  double wait_start_{0.0};
  GoalHandle::SharedPtr goal_handle_;
  m3_5_benchmark_cpp::TrialMetrics metrics_;
  std::vector<NavTrial> results_;
  // ROS
  rclcpp_action::Client<NavigateToPose>::SharedPtr client_;
  rclcpp::Subscription<geometry_msgs::msg::TwistStamped>::SharedPtr cmd_sub_;
  rclcpp::Subscription<nav_msgs::msg::Odometry>::SharedPtr odom_sub_;
  rclcpp::Publisher<NavTrial>::SharedPtr trial_pub_;
  std::unique_ptr<tf2_ros::Buffer> tf_buffer_;
  std::shared_ptr<tf2_ros::TransformListener> tf_listener_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // make_shared: el nodo vive en un SharedPtr porque el executor y los
  // callbacks necesitan compartirlo.
  auto node = std::make_shared<NavBenchmark>();
  // spin_once en bucle en lugar de spin(): el proceso termina solo cuando el
  // experimento acaba, y así el launch puede cerrarse.
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  while (rclcpp::ok() && !node->done()) {
    executor.spin_once(100ms);
  }
  rclcpp::shutdown();
  return 0;
}
