// Solución del ejercicio 3 del módulo 2.5: llamada síncrona dentro de un callback (C++).
//
// Qué hace
//   El nodo sync_caller ofrece el servicio /get_status (std_srvs/srv/Trigger) y,
//   cada segundo, desde el callback de un timer, se llama a sí mismo y ESPERA la
//   respuesta (future.wait_for) como mucho `timeout` segundos.
//   - Executor de un hilo, o varios hilos con todo en el grupo por defecto: la
//     espera agota el tiempo (interbloqueo).
//   - executor:=multi y callback_groups:=separate: el timer va en su propio
//     grupo, otro hilo atiende el servicio y la respuesta, y funciona.
//   Parámetros: executor (single/multi), callback_groups (none/separate), timeout (2.0).
//
// Conceptos de ROS 2 que demuestra
//   - rclcpp no tiene call() síncrono: esperar el future dentro de un callback
//     equivale a lo mismo y bloquea igual.
//   - MultiThreadedExecutor + callback groups separados.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m2_5_ej3_sync_call_cpp
//   ros2 run m2_5_ej3_sync_call_cpp sync_caller
//   ros2 run m2_5_ej3_sync_call_cpp sync_caller --ros-args -p executor:=multi -p callback_groups:=separate
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/services/Working-with-services/Sync-Vs-Async.html
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html

#include <chrono>
#include <future>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "std_srvs/srv/trigger.hpp"

using Trigger = std_srvs::srv::Trigger;

class SyncCaller : public rclcpp::Node
{
public:
  SyncCaller()
  : Node("sync_caller")
  {
    executor_kind_ = declare_parameter<std::string>("executor", "single");
    group_mode_ = declare_parameter<std::string>("callback_groups", "none");
    timeout_ = declare_parameter<double>("timeout", 2.0);

    // Servidor y cliente en el grupo por defecto; el timer, aparte si se pide.
    if (group_mode_ == "separate") {
      timer_group_ = create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive);
    }

    // Lambdas en lugar de std::bind: sin placeholders y con la firma visible.
    srv_ = create_service<Trigger>(
      "/get_status",
      [this](const Trigger::Request::SharedPtr, Trigger::Response::SharedPtr response) {
        ++requests_;
        response->success = true;
        response->message = "todo en orden (petición #" + std::to_string(requests_) + ")";
      });
    client_ = create_client<Trigger>("/get_status");
    timer_ = create_wall_timer(std::chrono::seconds(1), [this]() {timer_callback();}, timer_group_);
  }

  const std::string & executor_kind() const {return executor_kind_;}
  const std::string & group_mode() const {return group_mode_;}

private:
  void timer_callback()
  {
    RCLCPP_INFO(get_logger(), "Llamando a /get_status de forma síncrona...");
    const auto start = std::chrono::steady_clock::now();
    auto future = client_->async_send_request(std::make_shared<Trigger::Request>());
    // ERROR TÍPICO: esperar el future dentro de un callback con el executor de
    // un solo hilo. La respuesta la entrega el executor, que está aquí parado.
    if (future.wait_for(std::chrono::duration<double>(timeout_)) != std::future_status::ready) {
      // Liberamos la petición pendiente para no acumularlas.
      client_->remove_pending_request(future);
      RCLCPP_ERROR(
        get_logger(),
        "Sin respuesta en %.1f s: interbloqueo (nadie puede atender el servicio ni la respuesta)",
        timeout_);
      return;
    }
    const double elapsed_ms = std::chrono::duration<double, std::milli>(
      std::chrono::steady_clock::now() - start).count();
    RCLCPP_INFO(
      get_logger(), "Respuesta en %.1f ms: %s", elapsed_ms, future.get()->message.c_str());
  }

  std::string executor_kind_;
  std::string group_mode_;
  double timeout_{2.0};
  int requests_{0};
  rclcpp::CallbackGroup::SharedPtr timer_group_;
  rclcpp::Service<Trigger>::SharedPtr srv_;
  rclcpp::Client<Trigger>::SharedPtr client_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<SyncCaller>();
  std::shared_ptr<rclcpp::Executor> executor;
  if (node->executor_kind() == "multi") {
    executor = std::make_shared<rclcpp::executors::MultiThreadedExecutor>(
      rclcpp::ExecutorOptions(), 4);
  } else {
    executor = std::make_shared<rclcpp::executors::SingleThreadedExecutor>();
  }
  executor->add_node(node);
  RCLCPP_INFO(
    node->get_logger(), "executor=%s, callback_groups=%s",
    node->executor_kind().c_str(), node->group_mode().c_str());
  executor->spin();
  rclcpp::shutdown();
  return 0;
}
