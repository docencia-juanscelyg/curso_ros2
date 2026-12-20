// Hardware simulado de un robot diferencial para ros2_control (módulo 3.6, C++).
//
// Ver la cabecera (include/m3_6_ros2_control_cpp/diffbot_sim_hardware.hpp) para
// la descripción, los conceptos que demuestra y cómo ejecutarlo.
//
// Documentación oficial
//   https://control.ros.org/rolling/doc/ros2_control/hardware_interface/doc/writing_new_hardware_component.html

#include "m3_6_ros2_control_cpp/diffbot_sim_hardware.hpp"

#include <cstddef>
#include <string>

#include "hardware_interface/types/hardware_interface_type_values.hpp"
#include "pluginlib/class_list_macros.hpp"

namespace m3_6_ros2_control_cpp
{

hardware_interface::CallbackReturn DiffBotSimHardware::on_init(
  const hardware_interface::HardwareComponentInterfaceParams & params)
{
  // Primero, la implementación de la clase base: guarda la información del URDF
  // (info_) y crea las interfaces declaradas en el bloque <ros2_control>.
  // ERROR TÍPICO: olvidar esta llamada. Las interfaces no existirían y el
  // controller_manager fallaría al activar diff_drive_controller.
  if (hardware_interface::SystemInterface::on_init(params) !=
    hardware_interface::CallbackReturn::SUCCESS)
  {
    return hardware_interface::CallbackReturn::ERROR;
  }

  // Comprobamos que cada articulación tiene exactamente lo que sabemos simular:
  // un mando de velocidad y dos estados (posición y velocidad). Fallar aquí,
  // al arrancar, es mucho mejor que comportarse de forma rara después.
  for (const auto & joint : get_hardware_info().joints) {
    if (joint.command_interfaces.size() != 1 ||
      joint.command_interfaces[0].name != hardware_interface::HW_IF_VELOCITY)
    {
      RCLCPP_FATAL(
        get_logger(), "La articulación '%s' debe tener un único mando de velocidad",
        joint.name.c_str());
      return hardware_interface::CallbackReturn::ERROR;
    }
    if (joint.state_interfaces.size() != 2) {
      RCLCPP_FATAL(
        get_logger(), "La articulación '%s' debe tener los estados position y velocity",
        joint.name.c_str());
      return hardware_interface::CallbackReturn::ERROR;
    }
    joints_.push_back(joint.name);
  }
  commanded_velocity_.assign(joints_.size(), 0.0);
  position_.assign(joints_.size(), 0.0);

  RCLCPP_INFO(
    get_logger(), "DiffBotSimHardware listo con %zu ruedas", joints_.size());
  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn DiffBotSimHardware::on_activate(
  const rclcpp_lifecycle::State & /*previous_state*/)
{
  // Estado inicial conocido: ruedas paradas en la posición 0. En un driver
  // real, aquí se habilitarían los motores (y se leería su posición actual).
  for (std::size_t i = 0; i < joints_.size(); ++i) {
    commanded_velocity_[i] = 0.0;
    position_[i] = 0.0;
    // Los nombres completos de las interfaces son "<articulación>/<interfaz>".
    set_state(joints_[i] + "/" + hardware_interface::HW_IF_POSITION, 0.0);
    set_state(joints_[i] + "/" + hardware_interface::HW_IF_VELOCITY, 0.0);
    set_command(joints_[i] + "/" + hardware_interface::HW_IF_VELOCITY, 0.0);
  }
  RCLCPP_INFO(get_logger(), "Hardware activado: las ruedas aceptan órdenes");
  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn DiffBotSimHardware::on_deactivate(
  const rclcpp_lifecycle::State & /*previous_state*/)
{
  // En un driver real: frenar y deshabilitar los motores.
  commanded_velocity_.assign(joints_.size(), 0.0);
  RCLCPP_INFO(get_logger(), "Hardware desactivado: ruedas paradas");
  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::return_type DiffBotSimHardware::read(
  const rclcpp::Time & /*time*/, const rclcpp::Duration & period)
{
  // Simulación ideal: la rueda gira a la velocidad ordenada y su ángulo es la
  // integral de esa velocidad. period es el tiempo desde el ciclo anterior
  // (1 / update_rate del controller_manager, 10 ms a 100 Hz).
  // Esto se ejecuta en el hilo de tiempo real del controller_manager:
  // ERROR TÍPICO: reservar memoria, escribir logs sin limitar o bloquear aquí.
  // Por eso los vectores se dimensionan en on_init y no se tocan después.
  const double dt = period.seconds();
  for (std::size_t i = 0; i < joints_.size(); ++i) {
    position_[i] += commanded_velocity_[i] * dt;
    set_state(joints_[i] + "/" + hardware_interface::HW_IF_POSITION, position_[i]);
    set_state(joints_[i] + "/" + hardware_interface::HW_IF_VELOCITY, commanded_velocity_[i]);
  }
  return hardware_interface::return_type::OK;
}

hardware_interface::return_type DiffBotSimHardware::write(
  const rclcpp::Time & /*time*/, const rclcpp::Duration & /*period*/)
{
  // Lo que diff_drive_controller dejó en las interfaces de mando durante
  // update(). En un driver real, aquí se enviaría por el bus (CAN, serie...).
  for (std::size_t i = 0; i < joints_.size(); ++i) {
    commanded_velocity_[i] =
      get_command<double>(joints_[i] + "/" + hardware_interface::HW_IF_VELOCITY);
  }
  return hardware_interface::return_type::OK;
}

}  // namespace m3_6_ros2_control_cpp

// Registra la clase en pluginlib: el controller_manager la encontrará por el
// nombre m3_6_ros2_control_cpp/DiffBotSimHardware (ver m3_6_ros2_control_cpp.xml).
// ERROR TÍPICO: olvidar esta macro o el pluginlib_export_plugin_description_file
// del CMakeLists: el error es "According to the loaded plugin descriptions the
// class ... does not exist".
PLUGINLIB_EXPORT_CLASS(
  m3_6_ros2_control_cpp::DiffBotSimHardware, hardware_interface::SystemInterface)
