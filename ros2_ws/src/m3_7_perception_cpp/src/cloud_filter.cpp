// Filtro de nubes de puntos con PCL: recorte por distancia y altura + rejilla de
// vóxeles (módulo 3.7, C++).
//
// Qué hace
//   Recibe la nube de la cámara RGB-D (/depth_camera/points, 76 800 puntos por
//   imagen de 320x240) y publica en /depth_camera/points_filtered una nube mucho
//   más pequeña:
//     1. Quita los puntos no válidos (NaN: píxeles sin profundidad).
//     2. Se queda con los puntos entre min_range y max_range metros de la cámara.
//     3. Quita los puntos con z < min_z (el suelo; la nube está en
//        depth_camera_link, con Z hacia arriba y la cámara a 0.165 m del suelo).
//     4. Rejilla de vóxeles (pcl::VoxelGrid): sustituye los puntos de cada cubo
//        de voxel_size metros por su centroide.
//
// Conceptos de ROS 2 que demuestra
//   - PCL (Point Cloud Library) y pcl_conversions: de sensor_msgs/PointCloud2 a
//     pcl::PointCloud<pcl::PointXYZ> y vuelta.
//   - Mismo comportamiento que la versión Python (numpy), para compararlas.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m3_7_perception_cpp
//   source install/setup.bash
//   ros2 launch m3_7_perception_cpp perception_sim.launch.py
//
// Documentación oficial
//   https://pointclouds.org/documentation/tutorials/voxel_grid.html
//   https://docs.ros.org/en/rolling/p/sensor_msgs/msg/PointCloud2.html

#include <cmath>
#include <memory>

#include "pcl/filters/voxel_grid.h"
#include "pcl/point_cloud.h"
#include "pcl/point_types.h"
#include "pcl_conversions/pcl_conversions.h"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/point_cloud2.hpp"

class CloudFilter : public rclcpp::Node
{
public:
  CloudFilter()
  : Node("cloud_filter")
  {
    min_range_ = declare_parameter<double>("min_range", 0.2);
    max_range_ = declare_parameter<double>("max_range", 3.0);
    min_z_ = declare_parameter<double>("min_z", -0.12);
    voxel_size_ = declare_parameter<double>("voxel_size", 0.05);

    // Nubes: perfil de sensores (best effort): son grandes y llegan 10 por segundo.
    // ConstSharedPtr en el callback: recibimos el mensaje sin copiarlo.
    sub_ = create_subscription<sensor_msgs::msg::PointCloud2>(
      "/depth_camera/points", rclcpp::SensorDataQoS(),
      [this](sensor_msgs::msg::PointCloud2::ConstSharedPtr msg) {on_cloud(*msg);});
    pub_ = create_publisher<sensor_msgs::msg::PointCloud2>(
      "/depth_camera/points_filtered", rclcpp::SensorDataQoS());

    RCLCPP_INFO(
      get_logger(), "cloud_filter listo: %.2f-%.2f m, z >= %.2f m, vóxel %.2f m",
      min_range_, max_range_, min_z_, voxel_size_);
  }

private:
  void on_cloud(const sensor_msgs::msg::PointCloud2 & msg)
  {
    // De PointCloud2 a PCL: solo los campos x, y, z (el rgb se descarta).
    // pcl::PointCloud<T>::Ptr es un std::shared_ptr: los filtros de PCL lo
    // reciben así para no copiar la nube.
    auto input = std::make_shared<pcl::PointCloud<pcl::PointXYZ>>();
    pcl::fromROSMsg(msg, *input);

    // 1-3. Recorte en un solo recorrido. Se podría encadenar pcl::PassThrough
    // (un eje cada vez), pero la distancia a la cámara no es un eje.
    auto cropped = std::make_shared<pcl::PointCloud<pcl::PointXYZ>>();
    cropped->reserve(input->size());
    for (const auto & p : input->points) {
      if (!std::isfinite(p.x) || !std::isfinite(p.y) || !std::isfinite(p.z)) {
        continue;
      }
      const double dist = std::sqrt(p.x * p.x + p.y * p.y + p.z * p.z);
      if (dist >= min_range_ && dist <= max_range_ && p.z >= min_z_) {
        cropped->push_back(p);
      }
    }

    // 4. VoxelGrid: centroide de los puntos de cada vóxel.
    // ERROR TÍPICO: un vóxel demasiado pequeño en una nube grande: PCL avisa
    // ("Leaf size is too small for the input dataset") y no filtra nada.
    pcl::PointCloud<pcl::PointXYZ> output;
    if (!cropped->empty() && voxel_size_ > 0.0) {
      pcl::VoxelGrid<pcl::PointXYZ> voxel;
      voxel.setInputCloud(cropped);
      const float leaf = static_cast<float>(voxel_size_);
      voxel.setLeafSize(leaf, leaf, leaf);
      voxel.filter(output);
    } else {
      output = *cropped;
    }

    // De vuelta a PointCloud2 con el MISMO header (frame y stamp).
    sensor_msgs::msg::PointCloud2 out_msg;
    pcl::toROSMsg(output, out_msg);
    out_msg.header = msg.header;
    pub_->publish(out_msg);
    RCLCPP_INFO_THROTTLE(
      get_logger(), *get_clock(), 2000, "Nube: %zu puntos -> %zu tras el filtro",
      input->size(), output.size());
  }

  double min_range_;
  double max_range_;
  double min_z_;
  double voxel_size_;
  rclcpp::Subscription<sensor_msgs::msg::PointCloud2>::SharedPtr sub_;
  rclcpp::Publisher<sensor_msgs::msg::PointCloud2>::SharedPtr pub_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<CloudFilter>());
  rclcpp::shutdown();
  return 0;
}
