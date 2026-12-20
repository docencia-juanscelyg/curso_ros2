// Servidor de la acción /charge_battery (módulo 1.6, versión C++).
//
// Qué hace
//   Simula el cargador de la batería de un robot. Ofrece la acción /charge_battery
//   (curso_interfaces/action/ChargeBattery):
//   - La batería empieza al 20 %. Carga a 5 %/s y envía feedback a 2 Hz (+2,5 % cada vez).
//   - RECHAZA objetivos > 100 o menores que la carga actual, y objetivos nuevos si
//     ya hay uno en curso (un solo cargador).
//   - ACEPTA la cancelación: deja de cargar y devuelve el porcentaje alcanzado.
//
// Conceptos de ROS 2 que demuestra
//   - rclcpp_action::create_server con sus tres callbacks: handle_goal (aceptar o
//     rechazar), handle_cancel (aceptar o rechazar la cancelación) y handle_accepted
//     (arrancar la ejecución).
//   - Ejecutar la tarea larga en un hilo propio para no bloquear el executor (el
//     patrón del tutorial oficial de C++).
//   - publish_feedback y los resultados succeed / canceled.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-up-to m1_6_actions_cpp
//   source install/setup.bash
//   ros2 run m1_6_actions_cpp battery_charger
//   ros2 action send_goal --feedback /charge_battery curso_interfaces/action/ChargeBattery "{target_percentage: 50.0}"
//
// Documentación oficial
//   - Acciones (conceptos): https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Actions.html
//   - Tutorial:
//     https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html

#include <algorithm>
#include <chrono>
#include <memory>
#include <mutex>
#include <thread>

#include "curso_interfaces/action/charge_battery.hpp"
#include "rclcpp/rclcpp.hpp"
// rclcpp_action es una biblioteca aparte: hay que declararla en package.xml y CMake.
#include "rclcpp_action/rclcpp_action.hpp"

using namespace std::chrono_literals;

// Constantes de la simulación (mismas que en la versión Python).
constexpr double kInitialPercentage = 20.0;  // carga inicial [%]
constexpr double kChargeRate = 5.0;          // velocidad de carga [%/s]
constexpr double kFeedbackPeriod = 0.5;      // periodo del feedback [s] -> 2 Hz

class BatteryCharger : public rclcpp::Node
{
public:
  using ChargeBattery = curso_interfaces::action::ChargeBattery;
  // ServerGoalHandle representa UN objetivo concreto en el servidor: con él se
  // lee la petición, se publica feedback y se termina (succeed/canceled/abort).
  using GoalHandle = rclcpp_action::ServerGoalHandle<ChargeBattery>;

  BatteryCharger()
  : Node("battery_charger"), percentage_(kInitialPercentage), busy_(false)
  {
    // --- Servidor de acción -------------------------------------------------
    // Los tres callbacks son lambdas que capturan [this]; es la forma del
    // tutorial oficial y evita la sintaxis de std::bind con _1, _2.
    action_server_ = rclcpp_action::create_server<ChargeBattery>(
      this, "/charge_battery",
      [this](const rclcpp_action::GoalUUID & uuid,
      std::shared_ptr<const ChargeBattery::Goal> goal) {
        (void)uuid;
        return this->handle_goal(goal);
      },
      [this](const std::shared_ptr<GoalHandle> goal_handle) {
        (void)goal_handle;
        // ERROR TÍPICO: devolver REJECT aquí "por defecto": el cliente nunca
        // podrá cancelar el objetivo.
        RCLCPP_INFO(this->get_logger(), "Petición de cancelación recibida: aceptada");
        return rclcpp_action::CancelResponse::ACCEPT;
      },
      [this](const std::shared_ptr<GoalHandle> goal_handle) {
        // handle_accepted debe volver RÁPIDO: si ejecutáramos aquí la carga,
        // bloquearíamos el executor y no se atenderían ni la cancelación ni
        // otros objetivos. Por eso lanzamos la ejecución en un hilo propio.
        std::thread{[this, goal_handle]() {this->execute(goal_handle);}}.detach();
      });
    RCLCPP_INFO(
      this->get_logger(), "Acción /charge_battery lista. Batería al %.1f %%", percentage_);
  }

private:
  // Decide si se acepta un objetivo. Debe ser rápido: no ejecuta la tarea.
  rclcpp_action::GoalResponse handle_goal(std::shared_ptr<const ChargeBattery::Goal> goal)
  {
    const double target = goal->target_percentage;
    // El mutex protege el estado compartido entre el hilo del executor y el
    // hilo de ejecución de la carga.
    std::lock_guard<std::mutex> lock(mutex_);
    if (busy_) {
      RCLCPP_WARN(this->get_logger(), "Objetivo %.1f %% rechazado: ya estoy cargando", target);
      return rclcpp_action::GoalResponse::REJECT;
    }
    if (target > 100.0 || target < percentage_) {
      RCLCPP_WARN(
        this->get_logger(), "Objetivo %.1f %% rechazado: debe estar entre %.1f y 100",
        target, percentage_);
      return rclcpp_action::GoalResponse::REJECT;
    }
    busy_ = true;  // ocupado desde ya: un segundo objetivo se rechazará
    RCLCPP_INFO(this->get_logger(), "Objetivo %.1f %% aceptado", target);
    return rclcpp_action::GoalResponse::ACCEPT_AND_EXECUTE;
  }

  // Ejecuta la carga (en su propio hilo).
  void execute(const std::shared_ptr<GoalHandle> goal_handle)
  {
    const double target = goal_handle->get_goal()->target_percentage;
    const auto start = std::chrono::steady_clock::now();
    auto feedback = std::make_shared<ChargeBattery::Feedback>();
    auto result = std::make_shared<ChargeBattery::Result>();

    // rclcpp::ok() pasa a false con Ctrl+C: así el hilo termina ordenadamente.
    while (rclcpp::ok()) {
      // 1) ¿Nos han pedido cancelar?
      if (goal_handle->is_canceling()) {
        fill_result(result, start);
        goal_handle->canceled(result);
        RCLCPP_INFO(this->get_logger(), "Carga cancelada al %.1f %%", percentage_);
        break;
      }
      // 2) ¿Hemos llegado?
      if (percentage_ >= target) {
        fill_result(result, start);
        goal_handle->succeed(result);
        RCLCPP_INFO(this->get_logger(), "Carga completada: %.1f %%", percentage_);
        break;
      }
      // 3) Avanzamos y publicamos el feedback.
      std::this_thread::sleep_for(std::chrono::duration<double>(kFeedbackPeriod));
      // La cancelación pudo llegar durante la espera: si es así, volvemos al
      // principio del bucle sin publicar feedback (el objetivo ya no está en
      // estado "executing" y rclcpp_action avisaría de ello).
      if (goal_handle->is_canceling()) {
        continue;
      }
      {
        // percentage_ también lo lee handle_goal desde el hilo del executor.
        std::lock_guard<std::mutex> lock(mutex_);
        percentage_ = std::min(target, percentage_ + kChargeRate * kFeedbackPeriod);
        feedback->current_percentage = static_cast<float>(percentage_);
      }
      goal_handle->publish_feedback(feedback);
      RCLCPP_INFO(this->get_logger(), "Cargando... %.1f %%", percentage_);
    }
    std::lock_guard<std::mutex> lock(mutex_);
    busy_ = false;
  }

  void fill_result(
    std::shared_ptr<ChargeBattery::Result> result,
    std::chrono::steady_clock::time_point start)
  {
    result->final_percentage = static_cast<float>(percentage_);
    result->elapsed_seconds = std::chrono::duration<float>(
      std::chrono::steady_clock::now() - start).count();
  }

  rclcpp_action::Server<ChargeBattery>::SharedPtr action_server_;
  double percentage_;
  bool busy_;
  std::mutex mutex_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // Basta el executor de un solo hilo: la tarea larga corre en su propio hilo.
  rclcpp::spin(std::make_shared<BatteryCharger>());
  rclcpp::shutdown();
  return 0;
}
