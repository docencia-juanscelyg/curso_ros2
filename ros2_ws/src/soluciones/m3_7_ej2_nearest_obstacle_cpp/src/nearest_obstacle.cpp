// Obstáculo más cercano a partir de la nube filtrada (módulo 3.7, ejercicio 2, C++).
//
// Qué hace
//   Se suscribe a la nube que publica cloud_filter (/depth_camera/points_filtered,
//   ya sin suelo ni puntos lejanos), busca el punto con menor distancia
//   horizontal a la cámara y publica:
//     - /nearest_obstacle (geometry_msgs/msg/PointStamped): ese punto, en el
//       frame de la nube (depth_camera_link).
//     - Un log cada 2 s con la distancia, y un aviso si baja de warning_distance.
//
//   /depth_camera/points_filtered --> nearest_obstacle --> /nearest_obstacle
//
// Conceptos de ROS 2 que demuestra
//   - Encadenar nodos de percepción: este nodo solo consume la salida de otro.
//   - sensor_msgs::PointCloud2ConstIterator: recorrer los campos de una nube sin
//     PCL (útil cuando solo hay que leer, no filtrar).
//   - PointStamped: un punto con header (el frame dice en qué sistema está).
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m3_7_ej2_nearest_obstacle_cpp
//   source install/setup.bash
//   # Terminal 1: simulación con cámara RGB-D + image_processor + cloud_filter
//   ros2 launch m3_7_perception_cpp perception_sim.launch.py
//   # Terminal 2
//   ros2 run m3_7_ej2_nearest_obstacle_cpp nearest_obstacle --ros-args -p use_sim_time:=true
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/p/sensor_msgs/msg/PointCloud2.html
//   https://docs.ros.org/en/rolling/p/geometry_msgs/msg/PointStamped.html

#include <cmath>
#include <limits>
#include <memory>

#include "geometry_msgs/msg/point_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/point_cloud2.hpp"
#include "sensor_msgs/point_cloud2_iterator.hpp"

class NearestObstacle : public rclcpp::Node
{
public:
  NearestObstacle()
  : Node("nearest_obstacle")
  {
    warning_distance_ = declare_parameter<double>("warning_distance", 0.5);

    // La nube filtrada se publica con QoS de sensores (best effort).
    // ERROR TÍPICO: suscribirse con QoS por defecto (reliable) a un topic best
    // effort: no llega ningún mensaje y no hay ningún error (módulo 2.4).
    // Lambda en lugar de std::bind: más corta y el compilador comprueba la firma.
    sub_ = create_subscription<sensor_msgs::msg::PointCloud2>(
      "/depth_camera/points_filtered", rclcpp::SensorDataQoS(),
      [this](sensor_msgs::msg::PointCloud2::ConstSharedPtr msg) {on_cloud(*msg);});
    // La salida es un único punto por nube: QoS por defecto (reliable, 10).
    pub_ = create_publisher<geometry_msgs::msg::PointStamped>("/nearest_obstacle", 10);

    RCLCPP_INFO(
      get_logger(), "nearest_obstacle listo: aviso por debajo de %.2f m", warning_distance_);
  }

private:
  void on_cloud(const sensor_msgs::msg::PointCloud2 & msg)
  {
    // Un iterador por campo: avanzan juntos, un punto cada vez. Leen
    // directamente del buffer binario del mensaje (sin copiarlo).
    // ERROR TÍPICO: pedir un campo que la nube no tiene (por ejemplo "rgb" en
    // la nube filtrada): el constructor lanza std::runtime_error.
    sensor_msgs::PointCloud2ConstIterator<float> it_x(msg, "x");
    sensor_msgs::PointCloud2ConstIterator<float> it_y(msg, "y");
    sensor_msgs::PointCloud2ConstIterator<float> it_z(msg, "z");

    double best = std::numeric_limits<double>::infinity();
    geometry_msgs::msg::PointStamped out;
    for (; it_x != it_x.end(); ++it_x, ++it_y, ++it_z) {
      // Distancia en el plano XY: la altura (z) no importa para chocar o no.
      const double dist = std::hypot(*it_x, *it_y);
      if (dist < best) {
        best = dist;
        out.point.x = *it_x;
        out.point.y = *it_y;
        out.point.z = *it_z;
      }
    }

    if (!std::isfinite(best)) {
      RCLCPP_INFO_THROTTLE(
        get_logger(), *get_clock(), 2000, "Nube vacía: sin obstáculos en el rango");
      return;
    }

    // Mismo header que la nube: mismo frame y mismo instante.
    out.header = msg.header;
    pub_->publish(out);

    if (best < warning_distance_) {
      RCLCPP_WARN_THROTTLE(
        get_logger(), *get_clock(), 2000,
        "Obstáculo más cercano a %.2f m en (%.2f, %.2f, %.2f): ¡demasiado cerca!",
        best, out.point.x, out.point.y, out.point.z);
    } else {
      RCLCPP_INFO_THROTTLE(
        get_logger(), *get_clock(), 2000,
        "Obstáculo más cercano a %.2f m en (%.2f, %.2f, %.2f)",
        best, out.point.x, out.point.y, out.point.z);
    }
  }

  double warning_distance_;
  rclcpp::Subscription<sensor_msgs::msg::PointCloud2>::SharedPtr sub_;
  rclcpp::Publisher<geometry_msgs::msg::PointStamped>::SharedPtr pub_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // std::make_shared crea el nodo y devuelve un rclcpp::Node::SharedPtr
  // (std::shared_ptr): spin lo comparte mientras procesa callbacks.
  rclcpp::spin(std::make_shared<NearestObstacle>());
  rclcpp::shutdown();
  return 0;
}
