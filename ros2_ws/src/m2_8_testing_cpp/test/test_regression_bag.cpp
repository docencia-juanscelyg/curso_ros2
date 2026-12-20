// Test de regresión con un bag (gtest + rosbag2_cpp).
//
// Lee test/data/safety_regression (el MISMO bag que usa m2_8_testing_py,
// generado con su script scripts/generate_regression_bag.py), pasa cada par
// (/scan, /cmd_vel_in) por la lógica C++ y compara con /cmd_vel_expected, la
// salida de referencia. Como la referencia la calculó la versión Python, este
// test comprueba además que las dos implementaciones se comportan igual.
// Documentación:
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Recording-A-Bag-From-Your-Own-Node-CPP.html

#include <gtest/gtest.h>

#include <limits>
#include <optional>
#include <string>

#include "geometry_msgs/msg/twist_stamped.hpp"
#include "m2_8_testing_cpp/safety_filter.hpp"
#include "rclcpp/serialization.hpp"
#include "rosbag2_cpp/reader.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

// REGRESSION_BAG_DIR lo define CMakeLists.txt con la ruta del bag en el código fuente.
TEST(Regression, LogicMatchesRecordedReference)
{
  rosbag2_cpp::Reader reader;
  reader.open(std::string(REGRESSION_BAG_DIR));

  // Una serialización por tipo: convierte los bytes CDR del bag en mensajes.
  rclcpp::Serialization<sensor_msgs::msg::LaserScan> scan_serialization;
  rclcpp::Serialization<geometry_msgs::msg::TwistStamped> twist_serialization;

  const m2_8_testing_cpp::SafetyConfig config;
  double distance = std::numeric_limits<double>::infinity();
  std::optional<geometry_msgs::msg::TwistStamped> computed;
  int compared = 0;

  while (reader.has_next()) {
    auto bag_msg = reader.read_next();
    rclcpp::SerializedMessage serialized(*bag_msg->serialized_data);
    if (bag_msg->topic_name == "/scan") {
      sensor_msgs::msg::LaserScan scan;
      scan_serialization.deserialize_message(&serialized, &scan);
      distance = m2_8_testing_cpp::min_range_in_sector(
        scan.ranges, scan.angle_min, scan.angle_increment, scan.range_min, scan.range_max,
        config.sector_half_angle);
    } else if (bag_msg->topic_name == "/cmd_vel_in") {
      geometry_msgs::msg::TwistStamped cmd;
      twist_serialization.deserialize_message(&serialized, &cmd);
      computed = geometry_msgs::msg::TwistStamped();
      computed->twist.linear.x =
        m2_8_testing_cpp::safe_linear_velocity(cmd.twist.linear.x, distance, config);
      computed->twist.angular.z = cmd.twist.angular.z;
    } else if (bag_msg->topic_name == "/cmd_vel_expected") {
      geometry_msgs::msg::TwistStamped expected;
      twist_serialization.deserialize_message(&serialized, &expected);
      ASSERT_TRUE(computed.has_value()) << "El bag tiene una salida sin entrada previa";
      // ERROR TÍPICO: comparar doubles con EXPECT_EQ; usa una tolerancia.
      EXPECT_NEAR(computed->twist.linear.x, expected.twist.linear.x, 1e-9);
      EXPECT_NEAR(computed->twist.angular.z, expected.twist.angular.z, 1e-9);
      ++compared;
    }
  }
  EXPECT_EQ(compared, 80);
}
