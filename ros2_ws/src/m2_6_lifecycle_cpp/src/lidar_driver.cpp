// Driver de un lidar simulado como nodo gestionado (módulo 2.6, C++).
//
// Qué hace
//   lidar_driver es un nodo lifecycle que simula un lidar 2D. No publica nada
//   hasta que alguien lo lleva por sus estados:
//   - configure (unconfigured -> inactive): lee parámetros y crea el publicador
//     de /scan (sensor_msgs/msg/LaserScan).
//   - activate (inactive -> active): activa el publicador y arranca el timer.
//   - deactivate (active -> inactive): para el timer.
//   - cleanup (inactive -> unconfigured): libera el publicador.
//   - shutdown (cualquiera -> finalized): libera todo.
//   - on_error: se ejecuta si una transición lanza una excepción.
//   Parámetros (se leen en configure): frame_id (laser_link), rate_hz (10.0),
//   num_samples (360), range_min (0.12), range_max (10.0), room_radius (2.0).
//
// Conceptos de ROS 2 que demuestra
//   - rclcpp_lifecycle::LifecycleNode y sus callbacks on_<transición>.
//   - LifecyclePublisher: solo entrega mensajes cuando el nodo está activo.
//   - spin de un nodo lifecycle: rclcpp::spin(node->get_node_base_interface()).
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m2_6_lifecycle_cpp
//   ros2 run m2_6_lifecycle_cpp lidar_driver
//   ros2 lifecycle set /lidar_driver configure     # en otra terminal
//   ros2 lifecycle set /lidar_driver activate
//   ros2 launch m2_6_lifecycle_cpp lidar_driver.launch.py   # todo automático
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html
//   https://design.ros2.org/articles/node_lifecycle.html

#include <chrono>
#include <cmath>
#include <memory>
#include <numbers>
#include <string>

#include "lifecycle_msgs/msg/state.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_lifecycle/lifecycle_node.hpp"
#include "rclcpp_lifecycle/lifecycle_publisher.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

// Alias del tipo de retorno de los callbacks de transición: SUCCESS, FAILURE o ERROR.
using CallbackReturn = rclcpp_lifecycle::node_interfaces::LifecycleNodeInterface::CallbackReturn;
using LaserScan = sensor_msgs::msg::LaserScan;

class LidarDriver : public rclcpp_lifecycle::LifecycleNode
{
public:
  LidarDriver()
  : LifecycleNode("lidar_driver")
  {
    // Se DECLARAN aquí (para poder darlos desde fuera) y se LEEN en on_configure:
    // un cleanup + configure los vuelve a leer sin reiniciar el proceso.
    declare_parameter<std::string>("frame_id", "laser_link");
    declare_parameter<double>("rate_hz", 10.0);
    declare_parameter<int64_t>("num_samples", 360);
    declare_parameter<double>("range_min", 0.12);
    declare_parameter<double>("range_max", 10.0);
    declare_parameter<double>("room_radius", 2.0);
    RCLCPP_INFO(get_logger(), "Creado en estado unconfigured: esperando \"configure\"");
  }

  // --- unconfigured -> inactive ---------------------------------------------
  CallbackReturn on_configure(const rclcpp_lifecycle::State &) override
  {
    frame_id_ = get_parameter("frame_id").as_string();
    rate_hz_ = get_parameter("rate_hz").as_double();
    num_samples_ = get_parameter("num_samples").as_int();
    range_min_ = get_parameter("range_min").as_double();
    range_max_ = get_parameter("range_max").as_double();
    room_radius_ = get_parameter("room_radius").as_double();
    if (rate_hz_ <= 0.0 || num_samples_ < 2) {
      // FAILURE: la transición no se hace y el nodo vuelve a unconfigured.
      RCLCPP_ERROR(get_logger(), "rate_hz debe ser > 0 y num_samples >= 2");
      return CallbackReturn::FAILURE;
    }
    // En un LifecycleNode, create_publisher devuelve un LifecyclePublisher:
    // mientras el nodo no esté activo, publish() no envía nada.
    // QoS: profundidad 10 y fiable, como el resto de sensores del curso.
    scan_pub_ = create_publisher<LaserScan>("scan", 10);
    RCLCPP_INFO(
      // get_topic_name() da el nombre ya resuelto (con remapeos y namespace).
      get_logger(), "on_configure: publicador %s creado (frame %s, %.1f Hz, %ld muestras)",
      scan_pub_->get_topic_name(), frame_id_.c_str(), rate_hz_, static_cast<long>(num_samples_));
    return CallbackReturn::SUCCESS;
  }

  // --- inactive -> active ------------------------------------------------------
  CallbackReturn on_activate(const rclcpp_lifecycle::State & state) override
  {
    // ERROR TÍPICO: no llamar a LifecycleNode::on_activate(). La implementación
    // base activa las entidades gestionadas (el publicador); sin ella, el nodo
    // dice estar activo pero /scan no publica nada.
    LifecycleNode::on_activate(state);
    // Lambda en lugar de std::bind: más legible y el compilador comprueba la firma.
    timer_ = create_wall_timer(
      std::chrono::duration<double>(1.0 / rate_hz_), [this]() {publish_scan();});
    RCLCPP_INFO(get_logger(), "on_activate: publicando en %s", scan_pub_->get_topic_name());
    return CallbackReturn::SUCCESS;
  }

  // --- active -> inactive --------------------------------------------------------
  CallbackReturn on_deactivate(const rclcpp_lifecycle::State & state) override
  {
    // Los timers NO son entidades gestionadas: hay que pararlos a mano.
    timer_.reset();
    RCLCPP_INFO(get_logger(), "on_deactivate: publicación detenida");
    return LifecycleNode::on_deactivate(state);
  }

  // --- inactive -> unconfigured --------------------------------------------------
  CallbackReturn on_cleanup(const rclcpp_lifecycle::State &) override
  {
    release();
    RCLCPP_INFO(get_logger(), "on_cleanup: recursos liberados");
    return CallbackReturn::SUCCESS;
  }

  // --- cualquier estado primario -> finalized --------------------------------------
  CallbackReturn on_shutdown(const rclcpp_lifecycle::State & state) override
  {
    release();
    RCLCPP_INFO(
      get_logger(), "on_shutdown: apagado desde el estado \"%s\"", state.label().c_str());
    return CallbackReturn::SUCCESS;
  }

  // --- error en una transición -------------------------------------------------------
  CallbackReturn on_error(const rclcpp_lifecycle::State & state) override
  {
    // SUCCESS -> vuelve a unconfigured; FAILURE -> pasa a finalized.
    release();
    RCLCPP_ERROR(
      get_logger(), "on_error: falló una transición desde \"%s\"; vuelvo a unconfigured",
      state.label().c_str());
    return CallbackReturn::SUCCESS;
  }

private:
  void release()
  {
    // reset() suelta nuestro shared_ptr: si nadie más lo usa, se destruye y el
    // topic o el timer desaparecen.
    timer_.reset();
    scan_pub_.reset();
  }

  void publish_scan()
  {
    LaserScan msg;
    msg.header.stamp = now();
    msg.header.frame_id = frame_id_;
    msg.angle_min = static_cast<float>(-std::numbers::pi);
    msg.angle_increment = static_cast<float>(2.0 * std::numbers::pi / num_samples_);
    msg.angle_max = msg.angle_min + msg.angle_increment * static_cast<float>(num_samples_ - 1);
    msg.scan_time = static_cast<float>(1.0 / rate_hz_);
    msg.range_min = static_cast<float>(range_min_);
    msg.range_max = static_cast<float>(range_max_);
    msg.ranges.resize(static_cast<size_t>(num_samples_));
    for (int64_t i = 0; i < num_samples_; ++i) {
      const double angle = msg.angle_min + static_cast<double>(i) * msg.angle_increment;
      msg.ranges[static_cast<size_t>(i)] =
        static_cast<float>(room_radius_ + 0.3 * std::sin(3.0 * angle + phase_));
    }
    phase_ += 0.05;
    scan_pub_->publish(msg);
  }

  std::string frame_id_;
  double rate_hz_{10.0};
  int64_t num_samples_{360};
  double range_min_{0.12};
  double range_max_{10.0};
  double room_radius_{2.0};
  double phase_{0.0};
  rclcpp_lifecycle::LifecyclePublisher<LaserScan>::SharedPtr scan_pub_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<LidarDriver>();

  // Ctrl+C apaga el contexto de ROS, pero NO pasa por on_shutdown: el «hardware»
  // quedaría sin liberar (y rclcpp_lifecycle avisa: "LifecycleNode is not shut
  // down"). Un callback pre-shutdown se ejecuta justo ANTES de invalidar el
  // contexto, cuando el nodo aún puede hacer la transición shutdown.
  // Capturamos un weak_ptr para no alargar la vida del nodo desde el contexto.
  // ERROR TÍPICO: confiar en que el destructor del nodo llama a on_shutdown.
  std::weak_ptr<LidarDriver> weak_node = node;
  rclcpp::contexts::get_global_default_context()->add_pre_shutdown_callback(
    [weak_node]() {
      if (auto n = weak_node.lock()) {
        if (n->get_current_state().id() != lifecycle_msgs::msg::State::PRIMARY_STATE_FINALIZED) {
          n->shutdown();
        }
      }
    });

  // LifecycleNode no deriva de rclcpp::Node: rclcpp::spin necesita su interfaz
  // base (NodeBaseInterface), que es lo que de verdad usa el executor.
  // ERROR TÍPICO: rclcpp::spin(node) a secas no compila con un LifecycleNode.
  rclcpp::spin(node->get_node_base_interface());
  rclcpp::shutdown();
  return 0;
}
