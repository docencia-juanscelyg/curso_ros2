// Pruebas unitarias de parse_waypoints (sin ROS), equivalentes a
// m3_2_nav2_py/test/test_waypoints.py.

#include <gtest/gtest.h>

#include <stdexcept>
#include <vector>

#include "m3_2_nav2_cpp/waypoints.hpp"

using m3_2_nav2_cpp::parse_waypoints;

TEST(ParseWaypoints, TwoWaypoints)
{
  const auto wps = parse_waypoints({1.0, 2.0, 0.0, -1.0, -2.0, 3.14});
  ASSERT_EQ(wps.size(), 2u);
  EXPECT_DOUBLE_EQ(std::get<0>(wps[1]), -1.0);
  EXPECT_DOUBLE_EQ(std::get<2>(wps[1]), 3.14);
}

TEST(ParseWaypoints, RejectsIncompleteLists)
{
  EXPECT_THROW(parse_waypoints({}), std::invalid_argument);
  EXPECT_THROW(parse_waypoints({1.0, 2.0}), std::invalid_argument);
  EXPECT_THROW(parse_waypoints({1.0, 2.0, 0.0, 4.0}), std::invalid_argument);
}
