// Tests unitarios de las métricas del benchmark (sin ROS ni simulador).
// Mismos casos que m3_5_benchmark_py/test/test_metrics.py.

#include <gtest/gtest.h>

#include <cmath>
#include <numbers>

#include "m3_5_benchmark_cpp/metrics.hpp"

using m3_5_benchmark_cpp::angle_diff;
using m3_5_benchmark_cpp::TrialMetrics;
using m3_5_benchmark_cpp::yaw_from_quaternion;

TEST(Metrics, YawFromQuaternion)
{
  const double s = std::sin(std::numbers::pi / 4.0);
  EXPECT_NEAR(yaw_from_quaternion(0.0, 0.0, s, s), std::numbers::pi / 2.0, 1e-9);
}

TEST(Metrics, AngleDiffWraps)
{
  EXPECT_NEAR(angle_diff(3.1, -3.1), 6.2 - 2.0 * std::numbers::pi, 1e-9);
  EXPECT_LT(std::abs(angle_diff(3.1, -3.1)), 0.1);
}

TEST(Metrics, PathLengthAndReaction)
{
  TrialMetrics m;
  m.reset(10.0);
  m.add_odom(0.0, 0.0);
  m.add_odom(3.0, 4.0);
  m.add_cmd(10.1, 0.0, 0.0);
  m.add_cmd(10.3, 0.2, 0.0);
  EXPECT_NEAR(m.path_length(), 5.0, 1e-9);
  ASSERT_TRUE(m.reaction_time().has_value());
  EXPECT_NEAR(*m.reaction_time(), 0.3, 1e-9);
}

TEST(Metrics, AccelerationsAndPeriods)
{
  TrialMetrics m;
  m.reset(0.0);
  m.add_cmd(0.0, 0.0, 0.0);
  m.add_cmd(0.1, 0.1, 0.5);
  m.add_cmd(0.3, 0.1, 0.5);
  m.add_cmd(0.3, 0.2, 0.5);  // misma marca de tiempo: se ignora para Δ/Δt
  EXPECT_EQ(m.cmd_count(), 4u);
  EXPECT_NEAR(m.cmd_period_mean(), 0.15, 1e-9);
  EXPECT_NEAR(m.cmd_period_max(), 0.2, 1e-9);
  EXPECT_NEAR(m.mean_abs_linear_acc(), 0.5, 1e-9);
  EXPECT_NEAR(m.mean_abs_angular_acc(), 2.5, 1e-9);
}

TEST(Metrics, ResetClearsPreviousTrial)
{
  TrialMetrics m;
  m.reset(0.0);
  m.add_odom(0.0, 0.0);
  m.add_odom(1.0, 0.0);
  m.reset(5.0);
  EXPECT_EQ(m.path_length(), 0.0);
  EXPECT_FALSE(m.reaction_time().has_value());
  EXPECT_EQ(m.cmd_count(), 0u);
}
