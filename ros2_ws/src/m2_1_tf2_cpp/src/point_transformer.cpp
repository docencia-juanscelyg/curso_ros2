// Transforma un punto del frame del láser al frame odom (módulo 2.1, C++).
//
// Qué hace
//   Crea el nodo "point_transformer". Simula que el láser detecta un obstáculo
//   justo delante, a obstacle_distance metros (punto expresado en laser_link).
//   Cada 1/rate_hz segundos consulta a tf2 la transformación laser_link -> odom,
//   la aplica al punto y publica el resultado (geometry_msgs/msg/PointStamped)
//   en /obstacle_in_odom. Si la transformación aún no existe, avisa y reintenta.
//
// Parámetros (idénticos a la versión Python)
//   obstacle_distance (1.0 m), source_frame (laser_link), target_frame (odom),
//   rate_hz (2.0).
//
// Conceptos de ROS 2 que demuestra
//   - tf2_ros::Buffer y tf2_ros::TransformListener.
//   - Buffer::lookupTransform(destino, origen, tiempo) y tf2::TransformException.
//   - tf2::doTransform (tf2_geometry_msgs) para aplicar una transformación.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m2_1_tf2_cpp
//   source install/setup.bash
//   ros2 launch m2_1_tf2_cpp tf2_demo.launch.py
//   ros2 topic echo /obstacle_in_odom                  (en otra terminal)
//
// Documentación oficial
//   - Listener:
//     https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Listener-Cpp.html
//   - tf2 y el tiempo:
//     https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Learning-About-Tf2-And-Time-Cpp.html

#include <chrono>
#include <memory>
#include <string>

#include "geometry_msgs/msg/point_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "tf2/exceptions.hpp"
#include "tf2_ros/buffer.hpp"
#include "tf2_ros/transform_listener.hpp"
// Esta cabecera aporta las especializaciones de tf2::doTransform para los
// mensajes de geometry_msgs (PointStamped, PoseStamped, Vector3Stamped...).
// ERROR TÍPICO: olvidarla. El error de compilación ("no matching function for
// call to doTransform") es largo y no menciona la cabecera que falta.
#include "tf2_geometry_msgs/tf2_geometry_msgs.hpp"

class PointTransformer : public rclcpp::Node
{
public:
  PointTransformer()
  : Node("point_transformer")
  {
    distance_ = this->declare_parameter<double>("obstacle_distance", 1.0);
    source_frame_ = this->declare_parameter<std::string>("source_frame", "laser_link");
    target_frame_ = this->declare_parameter<std::string>("target_frame", "odom");
    const double rate_hz = this->declare_parameter<double>("rate_hz", 2.0);

    // --- Buffer + listener -------------------------------------------------------
    // El Buffer guarda el historial de transformaciones (10 s por defecto) y
    // necesita el reloj del nodo para saber qué hora es (o la de la simulación
    // si use_sim_time es true). El TransformListener se suscribe a /tf y
    // /tf_static y rellena el Buffer desde su propio hilo.
    // ERROR TÍPICO: declarar el listener como variable local del constructor:
    // se destruye al salir y el Buffer se queda vacío para siempre.
    tf_buffer_ = std::make_unique<tf2_ros::Buffer>(this->get_clock());
    tf_listener_ = std::make_shared<tf2_ros::TransformListener>(*tf_buffer_);

    publisher_ = this->create_publisher<geometry_msgs::msg::PointStamped>("obstacle_in_odom", 10);

    // Lambda en vez de std::bind: más legible y con la firma comprobada por el
    // compilador. Capturar `this` es seguro: el timer pertenece al nodo.
    const auto period = std::chrono::duration<double>(1.0 / rate_hz);
    timer_ = this->create_wall_timer(
      std::chrono::duration_cast<std::chrono::nanoseconds>(period),
      [this]() {this->on_timer();});
    RCLCPP_INFO(
      this->get_logger(), "point_transformer: obstáculo a %.2f m en %s, publicado en %s",
      distance_, source_frame_.c_str(), target_frame_.c_str());
  }

private:
  void on_timer()
  {
    // --- El dato, en su frame de origen -----------------------------------------
    geometry_msgs::msg::PointStamped point;
    point.header.frame_id = source_frame_;
    point.point.x = distance_;   // delante del láser (X adelante, REP 103)

    // --- Consultar la transformación ---------------------------------------------
    // lookupTransform(DESTINO, ORIGEN, tiempo). tf2::TimePointZero significa
    // "la más reciente disponible".
    // ERROR TÍPICO: invertir DESTINO y ORIGEN. No da error: devuelve la
    // transformación inversa y el punto aparece en un sitio absurdo.
    geometry_msgs::msg::TransformStamped transform;
    try {
      transform = tf_buffer_->lookupTransform(target_frame_, source_frame_, tf2::TimePointZero);
    } catch (const tf2::TransformException & ex) {
      // Normal al arrancar o si falta un eslabón de la cadena: avisamos como
      // mucho cada 2 s (RCLCPP_WARN_THROTTLE) y reintentamos en el próximo ciclo.
      RCLCPP_WARN_THROTTLE(
        this->get_logger(), *this->get_clock(), 2000,
        "No se puede transformar %s -> %s todavía: %s",
        source_frame_.c_str(), target_frame_.c_str(), ex.what());
      return;
    }

    // --- Aplicar la transformación -----------------------------------------------
    geometry_msgs::msg::PointStamped result;
    tf2::doTransform(point, result, transform);
    publisher_->publish(result);
    RCLCPP_INFO(
      this->get_logger(), "Obstáculo (%.2f, %.2f) en %s -> (%.2f, %.2f) en %s",
      point.point.x, point.point.y, source_frame_.c_str(),
      result.point.x, result.point.y, target_frame_.c_str());
  }

  double distance_;
  std::string source_frame_;
  std::string target_frame_;
  std::unique_ptr<tf2_ros::Buffer> tf_buffer_;
  std::shared_ptr<tf2_ros::TransformListener> tf_listener_;
  rclcpp::Publisher<geometry_msgs::msg::PointStamped>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::Node::SharedPtr node = std::make_shared<PointTransformer>();
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
