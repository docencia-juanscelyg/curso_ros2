// Demostración de un callback lento que bloquea a los demás (módulo 2.5, C++).
//
// Qué hace
//   El nodo blocking_demo tiene dos timers:
//   - heartbeat (10 Hz): debería ejecutarse cada 100 ms. Mide el hueco real entre
//     dos ejecuciones, avisa si se retrasa y publica un contador en /heartbeat
//     (std_msgs/msg/UInt32) para poder medirlo con `ros2 topic hz`.
//   - slow_work (cada 3 s): simula un procesamiento pesado que tarda 2 s.
//   Con los parámetros eliges el executor y los callback groups.
//
// Parámetros (idénticos a la versión Python)
//   executor (string, "single"): "single" o "multi".
//   num_threads (int, 4): hilos del executor multihilo.
//   callback_groups (string, "none"): "none", "separate" o "reentrant".
//   heartbeat_hz (10.0), slow_period (3.0), slow_duration (2.0).
//
// Conceptos de ROS 2 que demuestra
//   - rclcpp::executors::SingleThreadedExecutor y MultiThreadedExecutor.
//   - Callback groups: create_callback_group(MutuallyExclusive / Reentrant).
//   - Crear el executor a mano en lugar de usar rclcpp::spin().
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m2_5_executors_cpp
//   source install/setup.bash
//   ros2 run m2_5_executors_cpp blocking_demo
//   ros2 run m2_5_executors_cpp blocking_demo --ros-args -p executor:=multi -p callback_groups:=separate
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html

#include <algorithm>
#include <chrono>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/u_int32.hpp"

using namespace std::chrono_literals;

class BlockingDemo : public rclcpp::Node
{
public:
  BlockingDemo()
  : Node("blocking_demo")
  {
    // --- Parámetros ----------------------------------------------------------
    // 'executor' y 'num_threads' los usa main(), que crea el executor; los
    // declaramos en el nodo para poder darlos con --ros-args -p.
    executor_kind_ = declare_parameter<std::string>("executor", "single");
    num_threads_ = declare_parameter<int64_t>("num_threads", 4);
    group_mode_ = declare_parameter<std::string>("callback_groups", "none");
    const double heartbeat_hz = declare_parameter<double>("heartbeat_hz", 10.0);
    const double slow_period = declare_parameter<double>("slow_period", 3.0);
    slow_duration_ = declare_parameter<double>("slow_duration", 2.0);

    if (executor_kind_ != "single" && executor_kind_ != "multi") {
      throw std::invalid_argument("executor debe ser 'single' o 'multi'");
    }
    if (group_mode_ != "none" && group_mode_ != "separate" && group_mode_ != "reentrant") {
      throw std::invalid_argument("callback_groups debe ser 'none', 'separate' o 'reentrant'");
    }

    // --- Callback groups -----------------------------------------------------
    // MutuallyExclusive: como mucho un callback del grupo a la vez.
    // Reentrant: cualquier número a la vez.
    // Un puntero nulo significa «grupo por defecto del nodo», que es
    // MutuallyExclusive: con él, los dos timers nunca se solapan, aunque el
    // executor tenga varios hilos.
    // Los grupos son shared_ptr que guardamos como miembros: el nodo solo
    // guarda referencias débiles (weak_ptr) a ellos, así que si se destruyen,
    // el executor deja de ver sus callbacks.
    // ERROR TÍPICO: crear el grupo en una variable local del constructor.
    if (group_mode_ == "separate") {
      heartbeat_group_ = create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive);
      slow_group_ = create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive);
    } else if (group_mode_ == "reentrant") {
      heartbeat_group_ = create_callback_group(rclcpp::CallbackGroupType::Reentrant);
      slow_group_ = heartbeat_group_;
    }

    // --- Publicador y timers -------------------------------------------------
    heartbeat_pub_ = create_publisher<std_msgs::msg::UInt32>("heartbeat", 10);
    period_ms_ = 1000.0 / heartbeat_hz;
    // steady_clock: reloj monótono (nunca va hacia atrás). Medimos tiempo real,
    // no el tiempo de ROS (que podría ser simulado).
    last_beat_ = std::chrono::steady_clock::now();

    // Lambdas que capturan `this`: más legibles que std::bind (no hacen falta
    // placeholders) y el compilador comprueba la firma. El tercer argumento de
    // create_wall_timer es el callback group (nullptr = grupo por defecto).
    heartbeat_timer_ = create_wall_timer(
      std::chrono::duration<double>(1.0 / heartbeat_hz),
      [this]() {heartbeat_callback();}, heartbeat_group_);
    slow_timer_ = create_wall_timer(
      std::chrono::duration<double>(slow_period),
      [this]() {slow_callback();}, slow_group_);
  }

  const std::string & executor_kind() const {return executor_kind_;}
  int64_t num_threads() const {return num_threads_;}
  const std::string & group_mode() const {return group_mode_;}

private:
  void heartbeat_callback()
  {
    const auto now = std::chrono::steady_clock::now();
    const double gap_ms = std::chrono::duration<double, std::milli>(now - last_beat_).count();
    last_beat_ = now;
    ++beats_;
    max_gap_ms_ = std::max(max_gap_ms_, gap_ms);

    // Un retraso de más del 50 % del periodo es anómalo: lo contamos al momento.
    if (gap_ms > 1.5 * period_ms_) {
      RCLCPP_WARN(
        get_logger(), "heartbeat #%u con retraso: %.0f ms (esperado %.0f ms)",
        beats_, gap_ms, period_ms_);
    }

    // Resumen una vez por segundo (cada 10 latidos a 10 Hz).
    const auto beats_per_second = static_cast<uint32_t>(std::lround(1000.0 / period_ms_));
    if (beats_ % beats_per_second == 0) {
      RCLCPP_INFO(
        get_logger(), "heartbeat #%u: hueco máximo en el último segundo = %.0f ms",
        beats_, max_gap_ms_);
      max_gap_ms_ = 0.0;
    }

    std_msgs::msg::UInt32 msg;
    msg.data = beats_;
    heartbeat_pub_->publish(msg);
  }

  void slow_callback()
  {
    RCLCPP_INFO(get_logger(), "slow_work: empieza (%.1f s)", slow_duration_);
    // Simula cálculo pesado. En C++ no hay GIL: con varios hilos, el trabajo de
    // CPU sí se ejecuta en paralelo de verdad.
    // ERROR TÍPICO: hacer trabajo largo en un callback con el executor de un
    // solo hilo; todos los demás callbacks del nodo se quedan esperando.
    std::this_thread::sleep_for(std::chrono::duration<double>(slow_duration_));
    RCLCPP_INFO(get_logger(), "slow_work: termina");
  }

  std::string executor_kind_;
  int64_t num_threads_{4};
  std::string group_mode_;
  double slow_duration_{2.0};
  double period_ms_{100.0};
  uint32_t beats_{0};
  double max_gap_ms_{0.0};
  std::chrono::steady_clock::time_point last_beat_;
  rclcpp::CallbackGroup::SharedPtr heartbeat_group_;
  rclcpp::CallbackGroup::SharedPtr slow_group_;
  rclcpp::Publisher<std_msgs::msg::UInt32>::SharedPtr heartbeat_pub_;
  rclcpp::TimerBase::SharedPtr heartbeat_timer_;
  rclcpp::TimerBase::SharedPtr slow_timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // std::make_shared crea el nodo en memoria compartida: el executor y el
  // propio nodo guardan shared_ptr a él (Node::SharedPtr).
  auto node = std::make_shared<BlockingDemo>();

  // En lugar de rclcpp::spin(node) creamos el executor a mano para elegir su
  // tipo. Ambos derivan de rclcpp::Executor, así que lo manejamos con un
  // puntero a la clase base.
  // (Rolling también ofrece rclcpp::executors::EventsCBGExecutor, que reduce
  // el uso de CPU; lo pruebas en el reto del módulo.)
  std::shared_ptr<rclcpp::Executor> executor;
  if (node->executor_kind() == "multi") {
    executor = std::make_shared<rclcpp::executors::MultiThreadedExecutor>(
      rclcpp::ExecutorOptions(), static_cast<size_t>(node->num_threads()));
  } else {
    executor = std::make_shared<rclcpp::executors::SingleThreadedExecutor>();
  }
  executor->add_node(node);
  RCLCPP_INFO(
    node->get_logger(), "executor=%s, callback_groups=%s",
    node->executor_kind().c_str(), node->group_mode().c_str());

  // spin() bloquea hasta Ctrl+C; con MultiThreadedExecutor, reparte el
  // trabajo entre num_threads hilos.
  executor->spin();
  rclcpp::shutdown();
  return 0;
}
