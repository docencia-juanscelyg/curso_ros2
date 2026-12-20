// obstacle_tracker.cpp: seguidor del obstáculo más cercano del proyecto P2 (C++).
//
// Qué hace
//   Busca en cada /scan la lectura válida más cercana, la convierte en un punto
//   de laser_link y lo transforma al frame fijo (odom) con TF2. Publica el
//   punto en /nearest_obstacle (PointStamped) y una esfera en
//   /nearest_obstacle_marker para RViz.
//
// Conceptos de ROS 2 que demuestra
//   - tf2_ros::Buffer + TransformListener + tf2_geometry_msgs (módulo 2.1).
//   - Esperar la TF del instante del dato con un timeout. En C++ el listener
//     recibe /tf en su propio hilo, así que esperar dentro de un callback
//     funciona con rclcpp::spin (en Python hace falta un executor multihilo).
//
// Cómo compilar y ejecutar
//   colcon build --symlink-install --packages-select p2_diff_robot_cpp
//   ros2 launch p2_diff_robot_cpp p2.launch.py
//   ros2 topic echo /nearest_obstacle
//
// Documentación:
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Listener-Cpp.html

#include <cmath>
#include <limits>
#include <memory>
#include <string>

#include "geometry_msgs/msg/point_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"
#include "tf2/exceptions.hpp"
#include "tf2_geometry_msgs/tf2_geometry_msgs.hpp"
#include "tf2_ros/buffer.hpp"
#include "tf2_ros/transform_listener.hpp"
#include "visualization_msgs/msg/marker.hpp"

using geometry_msgs::msg::PointStamped;
using sensor_msgs::msg::LaserScan;
using visualization_msgs::msg::Marker;

namespace p2_diff_robot_cpp
{

class ObstacleTracker : public rclcpp::Node
{
public:
  ObstacleTracker()
  : rclcpp::Node("obstacle_tracker")
  {
    target_frame_ = declare_parameter("target_frame", "odom");
    tf_timeout_ = tf2::durationFromSec(declare_parameter("tf_timeout", 0.1));

    // El Buffer usa el reloj del nodo (simulado con use_sim_time). El listener
    // crea por defecto su propio nodo y su hilo para recibir /tf y /tf_static.
    // ERROR TÍPICO: declarar el Buffer como variable local del callback; se
    // crea vacío cada vez y ninguna transformación está disponible nunca.
    tf_buffer_ = std::make_unique<tf2_ros::Buffer>(get_clock());
    tf_listener_ = std::make_shared<tf2_ros::TransformListener>(*tf_buffer_);

    point_pub_ = create_publisher<PointStamped>("nearest_obstacle", 10);
    marker_pub_ = create_publisher<Marker>("nearest_obstacle_marker", 10);
    scan_sub_ = create_subscription<LaserScan>(
      "scan", rclcpp::SensorDataQoS(),
      [this](const LaserScan & scan) {on_scan(scan);});
    RCLCPP_INFO(get_logger(), "Siguiendo el obstáculo más cercano en %s", target_frame_.c_str());
  }

private:
  void on_scan(const LaserScan & scan)
  {
    int best_i = -1;
    double best_r = std::numeric_limits<double>::infinity();
    for (std::size_t i = 0; i < scan.ranges.size(); ++i) {
      const double r = scan.ranges[i];
      if (std::isfinite(r) && r >= scan.range_min && r <= scan.range_max && r < best_r) {
        best_i = static_cast<int>(i);
        best_r = r;
      }
    }
    if (best_i < 0) {
      return;  // nada a la vista
    }

    // Polares -> cartesianas en el frame del láser.
    const double angle = scan.angle_min + best_i * scan.angle_increment;
    PointStamped local;
    local.header = scan.header;  // copia (en C++ los mensajes se copian por valor)
    local.point.x = best_r * std::cos(angle);
    local.point.y = best_r * std::sin(angle);

    // Transformar en el instante del scan, esperando hasta tf_timeout a que
    // llegue la TF odom -> base_footprint de ese instante (se publica a 30 Hz).
    // Si no llega, se usa la más reciente (sello 0 = "la última").
    PointStamped world;
    try {
      world = tf_buffer_->transform(local, target_frame_, tf_timeout_);
    } catch (const tf2::TransformException &) {
      try {
        PointStamped latest = local;
        latest.header.stamp = rclcpp::Time(0, 0, get_clock()->get_clock_type());
        world = tf_buffer_->transform(latest, target_frame_);
        ++fallbacks_;
      } catch (const tf2::TransformException & ex) {
        RCLCPP_WARN_THROTTLE(
          get_logger(), *get_clock(), 2000, "Sin TF %s -> %s: %s",
          scan.header.frame_id.c_str(), target_frame_.c_str(), ex.what());
        return;
      }
    }
    world.header.stamp = scan.header.stamp;
    point_pub_->publish(world);
    marker_pub_->publish(make_marker(world));
    RCLCPP_INFO_THROTTLE(
      get_logger(), *get_clock(), 2000,
      "Obstáculo a %.2f m (%+.0f°) -> %s (%.2f, %.2f); aproximaciones con la TF más "
      "reciente: %d", best_r, angle * 180.0 / M_PI, target_frame_.c_str(),
      world.point.x, world.point.y, fallbacks_);
  }

  static Marker make_marker(const PointStamped & point)
  {
    Marker marker;
    marker.header = point.header;
    marker.ns = "nearest_obstacle";
    marker.id = 0;
    marker.type = Marker::SPHERE;
    marker.action = Marker::ADD;
    marker.pose.position = point.point;
    marker.pose.orientation.w = 1.0;
    marker.scale.x = marker.scale.y = marker.scale.z = 0.15;
    marker.color.r = 0.9f;
    marker.color.g = 0.1f;
    marker.color.b = 0.1f;
    marker.color.a = 0.9f;
    return marker;
  }

  std::string target_frame_;
  tf2::Duration tf_timeout_;
  int fallbacks_{0};
  std::unique_ptr<tf2_ros::Buffer> tf_buffer_;
  std::shared_ptr<tf2_ros::TransformListener> tf_listener_;
  rclcpp::Publisher<PointStamped>::SharedPtr point_pub_;
  rclcpp::Publisher<Marker>::SharedPtr marker_pub_;
  rclcpp::Subscription<LaserScan>::SharedPtr scan_sub_;
};

}  // namespace p2_diff_robot_cpp

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<p2_diff_robot_cpp::ObstacleTracker>());
  rclcpp::shutdown();
  return 0;
}
