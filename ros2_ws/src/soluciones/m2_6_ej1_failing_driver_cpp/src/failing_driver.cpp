// Driver gestionado que falla a propósito (solución del ejercicio 1 del módulo 2.6, C++).
//
// Qué hace
//   failing_driver es un lidar simulado como nodo lifecycle, igual que
//   lidar_driver, pero con dos fallos que se activan por parámetro:
//   - connect_failures (int, 2): número de veces que on_configure devuelve
//     FAILURE («el lidar no responde») antes de conectar. Una transición que
//     devuelve FAILURE NO cambia el estado: el nodo sigue en unconfigured.
//   - crash_on_activate (bool, false): on_activate lanza una excepción. Una
//     excepción no es un FAILURE: el nodo pasa por ErrorProcessing y se llama a
//     on_error, que decide si vuelve a unconfigured (SUCCESS) o a finalized
//     (FAILURE).
//   Cuando conecta, publica en /scan una sala circular de 2 m a 10 Hz.
//
// Conceptos de ROS 2 que demuestra
//   - FAILURE frente a ERROR/excepción en las transiciones.
//   - Reintentar configure sin reiniciar el proceso.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m2_6_ej1_failing_driver_cpp
//   ros2 run m2_6_ej1_failing_driver_cpp failing_driver
//   ros2 lifecycle set /failing_driver configure    # en otra terminal, varias veces
//   ros2 run m2_6_ej1_failing_driver_cpp failing_driver --ros-args -p crash_on_activate:=true
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html
//   https://design.ros2.org/articles/node_lifecycle.html

#include <chrono>
#include <memory>
#include <numbers>
#include <stdexcept>

#include "lifecycle_msgs/msg/state.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_lifecycle/lifecycle_node.hpp"
#include "rclcpp_lifecycle/lifecycle_publisher.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

using CallbackReturn = rclcpp_lifecycle::node_interfaces::LifecycleNodeInterface::CallbackReturn;
using LaserScan = sensor_msgs::msg::LaserScan;

class FailingDriver : public rclcpp_lifecycle::LifecycleNode
{
public:
  FailingDriver()
  : LifecycleNode("failing_driver")
  {
    declare_parameter<int64_t>("connect_failures", 2);
    declare_parameter<bool>("crash_on_activate", false);
  }

  CallbackReturn on_configure(const rclcpp_lifecycle::State &) override
  {
    // attempts_ es estado interno del «hardware» simulado, no un parámetro.
    ++attempts_;
    if (attempts_ <= get_parameter("connect_failures").as_int()) {
      // FAILURE = «no he podido, pero no ha pasado nada grave». El nodo se
      // queda en unconfigured, sin recursos a medio crear.
      // ERROR TÍPICO: crear el publicador ANTES de comprobar el hardware y
      // devolver FAILURE sin liberarlo.
      RCLCPP_WARN(
        get_logger(), "on_configure: el lidar no responde (intento %ld); devuelvo FAILURE",
        static_cast<long>(attempts_));
      return CallbackReturn::FAILURE;
    }
    scan_pub_ = create_publisher<LaserScan>("scan", 10);
    RCLCPP_INFO(
      get_logger(), "on_configure: lidar conectado al intento %ld", static_cast<long>(attempts_));
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_activate(const rclcpp_lifecycle::State & state) override
  {
    if (get_parameter("crash_on_activate").as_bool()) {
      // Una excepción NO es un FAILURE: rclcpp_lifecycle la captura, la escribe
      // en el log y lleva el nodo a ErrorProcessing, donde se llama a on_error.
      throw std::runtime_error("cable del lidar desconectado");
    }
    LifecycleNode::on_activate(state);
    timer_ = create_wall_timer(std::chrono::milliseconds(100), [this]() {publish_scan();});
    RCLCPP_INFO(get_logger(), "on_activate: publicando en /scan");
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_deactivate(const rclcpp_lifecycle::State & state) override
  {
    timer_.reset();  // los timers no son entidades gestionadas
    RCLCPP_INFO(get_logger(), "on_deactivate: publicación detenida");
    return LifecycleNode::on_deactivate(state);
  }

  CallbackReturn on_cleanup(const rclcpp_lifecycle::State &) override
  {
    release();
    RCLCPP_INFO(get_logger(), "on_cleanup: recursos liberados");
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_shutdown(const rclcpp_lifecycle::State & state) override
  {
    release();
    RCLCPP_INFO(
      get_logger(), "on_shutdown: apagado desde el estado \"%s\"", state.label().c_str());
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_error(const rclcpp_lifecycle::State & state) override
  {
    // Dejamos el nodo limpio y devolvemos SUCCESS: vuelve a unconfigured y se
    // puede reintentar. Con FAILURE iría a finalized (hay que reiniciar).
    release();
    RCLCPP_ERROR(
      get_logger(),
      "on_error: falló una transición desde \"%s\"; recursos liberados, vuelvo a unconfigured",
      state.label().c_str());
    return CallbackReturn::SUCCESS;
  }

private:
  void release()
  {
    timer_.reset();
    scan_pub_.reset();
  }

  void publish_scan()
  {
    LaserScan msg;
    msg.header.stamp = now();
    msg.header.frame_id = "laser_link";
    msg.angle_min = static_cast<float>(-std::numbers::pi);
    msg.angle_increment = static_cast<float>(2.0 * std::numbers::pi / 360.0);
    msg.angle_max = msg.angle_min + msg.angle_increment * 359.0f;
    msg.range_min = 0.12f;
    msg.range_max = 10.0f;
    msg.ranges.assign(360, 2.0f);
    scan_pub_->publish(msg);
  }

  int64_t attempts_{0};
  rclcpp_lifecycle::LifecyclePublisher<LaserScan>::SharedPtr scan_pub_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<FailingDriver>();

  // Igual que en lidar_driver: con Ctrl+C, apagado ordenado (on_shutdown)
  // justo antes de que se invalide el contexto. weak_ptr para no alargar la
  // vida del nodo.
  std::weak_ptr<FailingDriver> weak_node = node;
  rclcpp::contexts::get_global_default_context()->add_pre_shutdown_callback(
    [weak_node]() {
      if (auto n = weak_node.lock()) {
        if (n->get_current_state().id() != lifecycle_msgs::msg::State::PRIMARY_STATE_FINALIZED) {
          n->shutdown();
        }
      }
    });

  rclcpp::spin(node->get_node_base_interface());
  rclcpp::shutdown();
  return 0;
}
