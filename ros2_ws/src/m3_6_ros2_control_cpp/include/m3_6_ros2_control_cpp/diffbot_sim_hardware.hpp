// Hardware simulado de un robot diferencial para ros2_control (módulo 3.6, C++).
//
// Qué hace
//   Es un plugin hardware_interface::SystemInterface: el «driver» que el
//   controller_manager carga para hablar con los motores. Aquí no hay motores:
//   cada rueda gira exactamente a la velocidad que se le ordena y su posición
//   se integra en el tiempo. Sirve para probar controladores, launch y
//   herramientas sin Gazebo ni robot real.
//
//     diff_drive_controller --(velocity)--> [DiffBotSimHardware] --(position, velocity)--> controladores
//
// Conceptos de ROS 2 que demuestra
//   - Interfaces de mando (command) y de estado (state) de ros2_control.
//   - Ciclo de vida de un componente de hardware (on_init, on_activate...).
//   - El bucle read() -> update() -> write() del controller_manager.
//   - pluginlib: la clase se carga en tiempo de ejecución a partir de su nombre
//     (m3_6_ros2_control_cpp/DiffBotSimHardware) escrito en el URDF.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m3_6_ros2_control_cpp
//   source install/setup.bash
//   ros2 launch m3_6_ros2_control_cpp diffbot_sim.launch.py
//
// Documentación oficial
//   https://control.ros.org/rolling/doc/ros2_control/hardware_interface/doc/writing_new_hardware_component.html

#ifndef M3_6_ROS2_CONTROL_CPP__DIFFBOT_SIM_HARDWARE_HPP_
#define M3_6_ROS2_CONTROL_CPP__DIFFBOT_SIM_HARDWARE_HPP_

#include <string>
#include <vector>

#include "hardware_interface/system_interface.hpp"
#include "hardware_interface/types/hardware_component_interface_params.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_lifecycle/state.hpp"

namespace m3_6_ros2_control_cpp
{

class DiffBotSimHardware : public hardware_interface::SystemInterface
{
public:
  // Se llama una vez al cargar el plugin, con la información del bloque
  // <ros2_control> del URDF (articulaciones, interfaces y <param>).
  hardware_interface::CallbackReturn on_init(
    const hardware_interface::HardwareComponentInterfaceParams & params) override;

  // Al activarse: pone el estado a cero (el «robot» arranca parado).
  hardware_interface::CallbackReturn on_activate(
    const rclcpp_lifecycle::State & previous_state) override;

  // Al desactivarse: deja de mover las ruedas.
  hardware_interface::CallbackReturn on_deactivate(
    const rclcpp_lifecycle::State & previous_state) override;

  // read(): actualiza las interfaces de ESTADO (lo que «miden» los encoders).
  hardware_interface::return_type read(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;

  // write(): envía a los «motores» las interfaces de MANDO.
  hardware_interface::return_type write(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;

private:
  // Nombres de las articulaciones, leídos del URDF (left_wheel_joint, right_wheel_joint).
  std::vector<std::string> joints_;
  // Velocidad ordenada en el último write() y estado simulado de cada rueda.
  std::vector<double> commanded_velocity_;
  std::vector<double> position_;
};

}  // namespace m3_6_ros2_control_cpp

#endif  // M3_6_ROS2_CONTROL_CPP__DIFFBOT_SIM_HARDWARE_HPP_
