// test_guard_logic.cpp: tests unitarios (gtest) de la lógica del guardián.
// Son los mismos casos que test/test_guard_logic.py de la versión Python.

#include <gtest/gtest.h>

#include <cmath>
#include <limits>
#include <vector>

#include "p2_diff_robot_cpp/guard_logic.hpp"

using p2_diff_robot_cpp::GuardLimits;
using p2_diff_robot_cpp::limit_command;
using p2_diff_robot_cpp::min_range_in_sector;

namespace
{
constexpr double kInf = std::numeric_limits<double>::infinity();
constexpr double kStep = 2.0 * M_PI / 360.0;

GuardLimits limits()
{
  GuardLimits l;
  l.stop_distance = 0.5;
  l.slow_distance = 1.0;
  return l;
}

// Scan de 360° (1° por muestra): `front` en los índices ±35 y `side` en el resto.
std::vector<float> scan_with(float front, float side = std::numeric_limits<float>::infinity())
{
  std::vector<float> r(360);
  for (int i = 0; i < 360; ++i) {
    r[i] = (i < 35 || i > 360 - 35) ? front : side;
  }
  return r;
}
}  // namespace

TEST(MinRangeInSector, IgnoresObstaclesOutside) {
  EXPECT_EQ(min_range_in_sector(scan_with(kInf, 0.2f), 0.0, kStep, 0.12, 10.0, M_PI / 6), kInf);
}

TEST(MinRangeInSector, FindsFrontObstacle) {
  const auto ranges = scan_with(0.8f);
  // Con angle_min = -pi, el índice 0 está DETRÁS del robot.
  EXPECT_EQ(min_range_in_sector(ranges, -M_PI, kStep, 0.12, 10.0, M_PI / 6), kInf);
  EXPECT_NEAR(min_range_in_sector(ranges, 0.0, kStep, 0.12, 10.0, M_PI / 6), 0.8, 1e-6);
}

TEST(MinRangeInSector, IgnoresInvalidReadings) {
  for (float bad : {0.0f, std::nanf(""), std::numeric_limits<float>::infinity(), 50.0f}) {
    EXPECT_EQ(min_range_in_sector(scan_with(bad), 0.0, kStep, 0.12, 10.0, 0.5), kInf);
  }
}

TEST(LimitCommand, ForwardSpeedProfile) {
  const std::vector<std::pair<double, double>> cases{
    {kInf, 0.4}, {2.0, 0.4}, {1.0, 0.4}, {0.75, 0.2}, {0.5, 0.0}, {0.3, 0.0}};
  for (const auto & [distance, expected] : cases) {
    const auto [v, w] = limit_command(0.4, 0.3, distance, limits());
    EXPECT_NEAR(v, expected, 1e-9) << "distancia " << distance;
    EXPECT_NEAR(w, 0.3, 1e-9);
  }
}

TEST(LimitCommand, ReverseAndRotationAlwaysAllowed) {
  const auto [v, w] = limit_command(-0.3, 1.0, 0.1, limits());
  EXPECT_NEAR(v, -0.3, 1e-9);
  EXPECT_NEAR(w, 1.0, 1e-9);
}

TEST(LimitCommand, Saturation) {
  const auto [v, w] = limit_command(3.0, -9.0, kInf, limits());
  EXPECT_NEAR(v, 0.5, 1e-9);
  EXPECT_NEAR(w, -1.5, 1e-9);
}
