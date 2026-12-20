// Nodo con un timer a 2 Hz (solución 1.2, ejercicio 1, versión C++).
//
// Qué hace
//   El nodo "heartbeat" escribe dos veces por segundo "latido N" junto con el
//   tiempo transcurrido desde que arrancó, medido con el reloj del nodo.
//
// Conceptos de ROS 2 que demuestra
//   - Timers: create_wall_timer(periodo, callback).
//   - Reloj del nodo: get_clock()->now() y diferencia de instantes (Duration).
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m1_2_ej1_heartbeat_cpp
//   source install/setup.bash
//   ros2 run m1_2_ej1_heartbeat_cpp heartbeat
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/About-Nodes.html

#include <chrono>
#include <memory>

#include "rclcpp/rclcpp.hpp"

using namespace std::chrono_literals;

class Heartbeat : public rclcpp::Node
{
public:
  Heartbeat()
  : Node("heartbeat"), beats_(0)
  {
    // Instante de arranque con el reloj del nodo (funciona también con tiempo
    // simulado, use_sim_time, que verás en la fase 2).
    start_time_ = this->get_clock()->now();
    // 2 Hz -> periodo de 500 ms. Los literales de <chrono> evitan confundir
    // segundos con milisegundos.
    // ERROR TÍPICO: escribir create_wall_timer(500, ...). No compila (o, con
    // otros tipos, significaría 500 s): el periodo debe llevar unidades.
    timer_ = this->create_wall_timer(500ms, [this]() {this->on_timer();});
  }

private:
  void on_timer()
  {
    ++beats_;
    // Restar dos rclcpp::Time da un rclcpp::Duration; seconds() lo pasa a double.
    const double elapsed = (this->get_clock()->now() - start_time_).seconds();
    RCLCPP_INFO(this->get_logger(), "latido %zu (t = %.2f s)", beats_, elapsed);
  }

  rclcpp::TimerBase::SharedPtr timer_;
  rclcpp::Time start_time_;
  size_t beats_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<Heartbeat>());
  rclcpp::shutdown();
  return 0;
}
