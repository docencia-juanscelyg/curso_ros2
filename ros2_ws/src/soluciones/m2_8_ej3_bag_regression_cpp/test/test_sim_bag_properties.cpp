// Regresión con un bag real de simulación (solución 2.8, ejercicio 3).
//
// Qué hace
//   Lee test/data/sim_braking (8 s de /scan y /cmd_vel grabados en la
//   simulación mientras el robot avanzaba a 0.5 m/s hacia una pared) y
//   comprueba las mismas cuatro propiedades que la versión Python:
//   1. La velocidad filtrada está en [0, 0.5].
//   2. Si el último scan ve un obstáculo a <= stop_distance, la velocidad es 0.
//   3. El robot nunca se acerca a menos de 0.35 m de la pared.
//   4. El robot frena: al final va a menos de 0.05 m/s.
//
// Conceptos que demuestra
//   - Tests de propiedades con datos reales (sin salida de referencia exacta).
//   - rosbag2_cpp::Reader y rclcpp::Serialization para deserializar.
//   - Un fixture de gtest (TEST_F) que lee el bag una sola vez.
//
// Cómo ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-up-to m2_8_ej3_bag_regression_cpp
//   colcon test --packages-select m2_8_ej3_bag_regression_cpp
//   colcon test-result --verbose
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Recording-A-Bag-From-Your-Own-Node-CPP.html

#include <gtest/gtest.h>

#include <algorithm>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#include "geometry_msgs/msg/twist_stamped.hpp"
#include "m2_8_testing_cpp/safety_filter.hpp"
#include "rclcpp/serialization.hpp"
#include "rosbag2_cpp/reader.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

namespace
{

constexpr double kRequested = 0.5;      // velocidad pedida en la grabación [m/s]
constexpr double kMinClearance = 0.35;  // distancia mínima aceptable [m]

// Pares (distancia frontal del último scan, velocidad filtrada).
using Samples = std::vector<std::pair<double, double>>;

class SimBag : public ::testing::Test
{
protected:
  // SetUpTestSuite se ejecuta una vez para todos los tests del fixture: leer
  // el bag en cada test sería repetir trabajo.
  static void SetUpTestSuite()
  {
    rosbag2_cpp::Reader reader;
    reader.open(std::string(SIM_BAG_DIR));
    rclcpp::Serialization<sensor_msgs::msg::LaserScan> scan_serialization;
    rclcpp::Serialization<geometry_msgs::msg::TwistStamped> twist_serialization;
    const m2_8_testing_cpp::SafetyConfig config;
    double distance = std::numeric_limits<double>::infinity();

    while (reader.has_next()) {
      auto bag_msg = reader.read_next();
      rclcpp::SerializedMessage serialized(*bag_msg->serialized_data);
      if (bag_msg->topic_name == "/scan") {
        sensor_msgs::msg::LaserScan scan;
        scan_serialization.deserialize_message(&serialized, &scan);
        distance = m2_8_testing_cpp::min_range_in_sector(
          scan.ranges, scan.angle_min, scan.angle_increment, scan.range_min,
          scan.range_max, config.sector_half_angle);
      } else if (bag_msg->topic_name == "/cmd_vel") {
        // ERROR TÍPICO: emparejar cada orden con un scan cualquiera. El bag
        // está en orden de llegada: el último scan es el que tenía el nodo.
        geometry_msgs::msg::TwistStamped twist;
        twist_serialization.deserialize_message(&serialized, &twist);
        samples_.emplace_back(distance, twist.twist.linear.x);
      }
    }
  }

  static Samples samples_;
};

Samples SimBag::samples_;

TEST_F(SimBag, HasAllMessages)
{
  EXPECT_EQ(samples_.size(), 80U);
}

TEST_F(SimBag, SpeedWithinLimits)
{
  for (const auto & [distance, speed] : samples_) {
    EXPECT_GE(speed, 0.0) << "a " << distance << " m";
    EXPECT_LE(speed, kRequested + 1e-9) << "a " << distance << " m";
  }
}

TEST_F(SimBag, StopsInsideStopDistance)
{
  const double stop = m2_8_testing_cpp::SafetyConfig{}.stop_distance;
  int inside = 0;
  for (const auto & [distance, speed] : samples_) {
    if (distance <= stop) {
      ++inside;
      EXPECT_EQ(speed, 0.0) << "con un obstáculo a " << distance << " m";
    }
  }
  // Si el bag no llega a la distancia de parada, el test no demostraría nada.
  EXPECT_GT(inside, 0) << "El bag no llega a la distancia de parada";
}

TEST_F(SimBag, KeepsMinimumClearance)
{
  ASSERT_FALSE(samples_.empty());
  const auto closest = std::min_element(
    samples_.begin(), samples_.end(),
    [](const auto & a, const auto & b) {return a.first < b.first;});
  EXPECT_GE(closest->first, kMinClearance);
}

TEST_F(SimBag, RobotBrakes)
{
  ASSERT_FALSE(samples_.empty());
  EXPECT_NEAR(samples_.front().second, kRequested, 1e-9);
  EXPECT_LT(samples_.back().second, 0.05);
}

}  // namespace
