// Difunde el árbol TF de un robot simulado (módulo 2.1, versión C++).
//
// Qué hace
//   Crea el nodo "frame_broadcaster", que publica dos transformaciones:
//   - Estática base_link -> laser_link: dónde está montado el láser. No cambia
//     nunca, así que se publica una sola vez en /tf_static.
//   - Dinámica odom -> base_link: el robot recorre un círculo, así que se
//     publica en /tf periódicamente (rate_hz veces por segundo).
//
// Parámetros (idénticos a la versión Python)
//   radius (1.0 m), angular_speed (0.5 rad/s), rate_hz (20.0),
//   publish_laser_tf (true), laser_x (0.12 m), laser_z (0.115 m).
//
// Conceptos de ROS 2 que demuestra
//   - tf2_ros::StaticTransformBroadcaster frente a tf2_ros::TransformBroadcaster.
//   - geometry_msgs::msg::TransformStamped y tf2::Quaternion::setRPY.
//   - Convenciones de frames de REP 105 (odom, base_link) y REP 103.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m2_1_tf2_cpp
//   source install/setup.bash
//   ros2 run m2_1_tf2_cpp frame_broadcaster
//   ros2 run tf2_ros tf2_echo odom laser_link          (en otra terminal)
//
// Documentación oficial
//   - Broadcaster estático:
//     https://docs.ros.org/en/lyrical/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Static-Broadcaster-Cpp.html
//   - Broadcaster dinámico:
//     https://docs.ros.org/en/lyrical/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Broadcaster-Cpp.html

#include <chrono>
#include <cmath>
#include <memory>
#include <numbers>  // std::numbers::pi (C++20), más portable que M_PI

#include "geometry_msgs/msg/transform_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
// tf2::Quaternion: cuaternión con utilidades (setRPY, normalize...).
#include "tf2/LinearMath/Quaternion.hpp"
#include "tf2_ros/static_transform_broadcaster.hpp"
#include "tf2_ros/transform_broadcaster.hpp"

class FrameBroadcaster : public rclcpp::Node
{
public:
  FrameBroadcaster()
  : Node("frame_broadcaster")
  {
    // --- Parámetros ------------------------------------------------------------
    radius_ = this->declare_parameter<double>("radius", 1.0);
    angular_speed_ = this->declare_parameter<double>("angular_speed", 0.5);
    const double rate_hz = this->declare_parameter<double>("rate_hz", 20.0);
    const bool publish_laser_tf = this->declare_parameter<bool>("publish_laser_tf", true);
    const double laser_x = this->declare_parameter<double>("laser_x", 0.12);
    const double laser_z = this->declare_parameter<double>("laser_z", 0.115);

    // --- TF estática: base_link -> laser_link ----------------------------------
    // El broadcaster estático publica en /tf_static con durabilidad transient
    // local: los nodos que arranquen más tarde también la reciben. Se pasa el
    // nodo por referencia (*this): el constructor recibe sus "interfaces"
    // (parámetros y topics) y crea con ellas el publicador.
    // ERROR TÍPICO: copiar `make_shared<StaticTransformBroadcaster>(this)` de
    // tutoriales antiguos. En Lyrical el constructor con puntero está obsoleto
    // (dentro de make_shared ni siquiera se ve el aviso): usa NodeInterfaces.
    // ERROR TÍPICO: publicar una TF fija con TransformBroadcaster en un timer.
    // Llena /tf de mensajes repetidos y caduca si el nodo se detiene.
    static_broadcaster_ = std::make_unique<tf2_ros::StaticTransformBroadcaster>(*this);
    if (publish_laser_tf) {
      geometry_msgs::msg::TransformStamped laser;
      laser.header.stamp = this->now();
      laser.header.frame_id = "base_link";   // frame padre
      laser.child_frame_id = "laser_link";   // frame hijo
      laser.transform.translation.x = laser_x;
      laser.transform.translation.z = laser_z;
      laser.transform.rotation.w = 1.0;      // sin giro (cuaternión unidad)
      static_broadcaster_->sendTransform(laser);
      RCLCPP_INFO(
        this->get_logger(), "TF estática base_link -> laser_link publicada (x=%.3f, z=%.3f)",
        laser_x, laser_z);
    }

    // --- TF dinámica: odom -> base_link ----------------------------------------
    // std::unique_ptr: el nodo es el único dueño del broadcaster; se destruye
    // con él. No hace falta compartirlo, así que no usamos shared_ptr.
    broadcaster_ = std::make_unique<tf2_ros::TransformBroadcaster>(*this);
    start_time_ = this->now();

    // Lambda en lugar de std::bind: es más legible, el compilador comprueba la
    // firma y no hay que escribir placeholders. Capturamos `this` para acceder
    // a los miembros; es seguro porque el timer muere antes que el nodo.
    const auto period = std::chrono::duration<double>(1.0 / rate_hz);
    timer_ = this->create_wall_timer(
      std::chrono::duration_cast<std::chrono::nanoseconds>(period),
      [this]() {this->on_timer();});
    RCLCPP_INFO(
      this->get_logger(),
      "Publicando odom -> base_link: círculo de radio %.2f m a %.2f rad/s (%.1f Hz)",
      radius_, angular_speed_, rate_hz);
  }

private:
  void on_timer()
  {
    const rclcpp::Time now = this->now();
    const double theta = angular_speed_ * (now - start_time_).seconds();

    geometry_msgs::msg::TransformStamped t;
    // El stamp indica en qué instante es válida la transformación.
    // ERROR TÍPICO: dejarlo a cero. Al publicar, tf2 la trata como una TF
    // antiquísima y los listeners la descartan.
    t.header.stamp = now;
    t.header.frame_id = "odom";
    t.child_frame_id = "base_link";
    t.transform.translation.x = radius_ * std::cos(theta);
    t.transform.translation.y = radius_ * std::sin(theta);

    // setRPY(roll, pitch, yaw) construye el cuaternión a partir de ángulos.
    // El robot mira en la dirección del movimiento: tangente al círculo.
    // ERROR TÍPICO: escribir el ángulo directamente en rotation.z.
    tf2::Quaternion q;
    q.setRPY(0.0, 0.0, theta + std::numbers::pi / 2.0);
    t.transform.rotation.x = q.x();
    t.transform.rotation.y = q.y();
    t.transform.rotation.z = q.z();
    t.transform.rotation.w = q.w();
    broadcaster_->sendTransform(t);
  }

  double radius_;
  double angular_speed_;
  rclcpp::Time start_time_;
  std::unique_ptr<tf2_ros::StaticTransformBroadcaster> static_broadcaster_;
  std::unique_ptr<tf2_ros::TransformBroadcaster> broadcaster_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // rclcpp::Node::SharedPtr (= std::shared_ptr<rclcpp::Node>): el nodo lo
  // comparten main y el executor; se destruye cuando ambos lo sueltan.
  rclcpp::Node::SharedPtr node = std::make_shared<FrameBroadcaster>();
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
