// Solución del ejercicio 2 del módulo 3.6: hardware simulado con inercia de motor.
//
// Qué hace
//   Igual que DiffBotSimHardware (m3_6_ros2_control_cpp), pero la rueda no
//   alcanza al instante la velocidad ordenada: responde como un sistema de
//   primer orden con constante de tiempo tau (parámetro time_constant del URDF):
//
//     dv/dt = (v_ordenada - v) / tau
//
//   Tras un escalón, la rueda llega al 63 % de la velocidad ordenada en tau
//   segundos y al 95 % en 3·tau. Con tau = 0 se comporta como el hardware ideal.
//
// Conceptos de ROS 2 que demuestra
//   - Parámetros del hardware en el URDF (<param> dentro de <hardware>),
//     leídos en on_init con get_hardware_info().hardware_parameters.
//   - Que la odometría de diff_drive_controller usa el ESTADO medido
//     (open_loop: false): con inercia, la odometría se queda por detrás de la
//     orden, como en un robot real.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m3_6_ej2_motor_lag_cpp
//   source install/setup.bash
//   ros2 launch m3_6_ej2_motor_lag_cpp motor_lag_sim.launch.py time_constant:=0.5
//
// Documentación oficial
//   https://control.ros.org/rolling/doc/ros2_control/hardware_interface/doc/writing_new_hardware_component.html

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <exception>
#include <string>
#include <vector>

#include "hardware_interface/system_interface.hpp"
#include "hardware_interface/types/hardware_component_interface_params.hpp"
#include "hardware_interface/types/hardware_interface_type_values.hpp"
#include "pluginlib/class_list_macros.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_lifecycle/state.hpp"

namespace m3_6_ej2_motor_lag_cpp
{

class MotorLagHardware : public hardware_interface::SystemInterface
{
public:
  hardware_interface::CallbackReturn on_init(
    const hardware_interface::HardwareComponentInterfaceParams & params) override
  {
    if (hardware_interface::SystemInterface::on_init(params) !=
      hardware_interface::CallbackReturn::SUCCESS)
    {
      return hardware_interface::CallbackReturn::ERROR;
    }
    // Los <param> de <hardware> llegan como texto: hay que convertirlos.
    // ERROR TÍPICO: suponer que el parámetro existe. Si falta en el URDF,
    // .at() lanza una excepción; mejor un valor por defecto y un aviso.
    const auto & hw_params = get_hardware_info().hardware_parameters;
    const auto it = hw_params.find("time_constant");
    if (it == hw_params.end()) {
      RCLCPP_WARN(get_logger(), "Falta time_constant: se usa 0 (motor ideal)");
    } else {
      try {
        time_constant_ = std::stod(it->second);
      } catch (const std::exception &) {
        RCLCPP_FATAL(get_logger(), "time_constant no es un número: '%s'", it->second.c_str());
        return hardware_interface::CallbackReturn::ERROR;
      }
    }
    if (time_constant_ < 0.0) {
      RCLCPP_FATAL(get_logger(), "time_constant debe ser >= 0");
      return hardware_interface::CallbackReturn::ERROR;
    }
    for (const auto & joint : get_hardware_info().joints) {
      joints_.push_back(joint.name);
    }
    commanded_.assign(joints_.size(), 0.0);
    velocity_.assign(joints_.size(), 0.0);
    position_.assign(joints_.size(), 0.0);
    RCLCPP_INFO(
      get_logger(), "MotorLagHardware: %zu ruedas, time_constant = %.3f s",
      joints_.size(), time_constant_);
    return hardware_interface::CallbackReturn::SUCCESS;
  }

  hardware_interface::CallbackReturn on_activate(const rclcpp_lifecycle::State &) override
  {
    for (std::size_t i = 0; i < joints_.size(); ++i) {
      commanded_[i] = velocity_[i] = position_[i] = 0.0;
      set_state(joints_[i] + "/" + hardware_interface::HW_IF_POSITION, 0.0);
      set_state(joints_[i] + "/" + hardware_interface::HW_IF_VELOCITY, 0.0);
      set_command(joints_[i] + "/" + hardware_interface::HW_IF_VELOCITY, 0.0);
    }
    return hardware_interface::CallbackReturn::SUCCESS;
  }

  hardware_interface::return_type read(
    const rclcpp::Time &, const rclcpp::Duration & period) override
  {
    const double dt = period.seconds();
    // Factor de la discretización exacta del primer orden: alpha = 1 - e^(-dt/tau).
    // Con tau = 0, alpha = 1: la velocidad salta a la ordenada.
    const double alpha = time_constant_ > 0.0 ? 1.0 - std::exp(-dt / time_constant_) : 1.0;
    for (std::size_t i = 0; i < joints_.size(); ++i) {
      velocity_[i] += alpha * (commanded_[i] - velocity_[i]);
      position_[i] += velocity_[i] * dt;
      set_state(joints_[i] + "/" + hardware_interface::HW_IF_POSITION, position_[i]);
      set_state(joints_[i] + "/" + hardware_interface::HW_IF_VELOCITY, velocity_[i]);
    }
    return hardware_interface::return_type::OK;
  }

  hardware_interface::return_type write(const rclcpp::Time &, const rclcpp::Duration &) override
  {
    for (std::size_t i = 0; i < joints_.size(); ++i) {
      commanded_[i] = get_command<double>(joints_[i] + "/" + hardware_interface::HW_IF_VELOCITY);
    }
    return hardware_interface::return_type::OK;
  }

private:
  double time_constant_{0.0};
  std::vector<std::string> joints_;
  std::vector<double> commanded_;
  std::vector<double> velocity_;
  std::vector<double> position_;
};

}  // namespace m3_6_ej2_motor_lag_cpp

PLUGINLIB_EXPORT_CLASS(
  m3_6_ej2_motor_lag_cpp::MotorLagHardware, hardware_interface::SystemInterface)
