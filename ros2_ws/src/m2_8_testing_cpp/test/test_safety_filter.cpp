// Tests unitarios de la lógica del filtro de seguridad (gtest).
//
// Son rápidos y no necesitan ROS: la biblioteca safety_filter solo usa la
// biblioteca estándar. Mismos casos que test/test_safety_filter.py de Python.
// Documentación: https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Cpp.html

#include <gtest/gtest.h>

#include <cmath>
#include <limits>
#include <numbers>
#include <vector>

#include "m2_8_testing_cpp/safety_filter.hpp"

namespace
{

using m2_8_testing_cpp::min_range_in_sector;
using m2_8_testing_cpp::safe_linear_velocity;
using m2_8_testing_cpp::SafetyConfig;

constexpr double kDeg = std::numbers::pi / 180.0;
const SafetyConfig kConfig{0.4, 1.0, 30.0 * kDeg};

// Lidar de 360 haces (1 grado) de -180 a 179 grados con un obstáculo de ±10
// grados frente al robot.
std::vector<float> make_scan(float front, float side = 5.0F)
{
  std::vector<float> ranges(360, side);
  for (int deg = -10; deg <= 10; ++deg) {
    ranges[static_cast<std::size_t>(deg + 180)] = front;
  }
  return ranges;
}

double sector(const std::vector<float> & ranges)
{
  return min_range_in_sector(ranges, -std::numbers::pi, kDeg, 0.12, 10.0,
      kConfig.sector_half_angle);
}

}  // namespace

TEST(MinRangeInSector, DetectsFrontObstacle)
{
  // EXPECT_NEAR y no EXPECT_EQ: comparar floats exactamente es frágil.
  EXPECT_NEAR(sector(make_scan(0.8F)), 0.8, 1e-6);
}

TEST(MinRangeInSector, IgnoresObstaclesOutsideSector)
{
  auto ranges = make_scan(5.0F);
  ranges[90 + 180] = 0.2F;  // muy cerca, pero a 90 grados
  EXPECT_NEAR(sector(ranges), 5.0, 1e-6);
}

TEST(MinRangeInSector, WithoutValidReadingsIsInfinite)
{
  const std::vector<float> ranges(360, std::numeric_limits<float>::infinity());
  EXPECT_TRUE(std::isinf(sector(ranges)));
}

// Test parametrizado: una tabla de (distancia, velocidad esperada) y un único
// cuerpo de test. Equivale a @pytest.mark.parametrize.
class SafeVelocityProfile : public ::testing::TestWithParam<std::pair<double, double>> {};

TEST_P(SafeVelocityProfile, MatchesExpected)
{
  const auto [distance, expected] = GetParam();
  EXPECT_NEAR(safe_linear_velocity(0.5, distance, kConfig), expected, 1e-9);
}

INSTANTIATE_TEST_SUITE_P(
  Profile, SafeVelocityProfile,
  ::testing::Values(
    std::pair{0.2, 0.0},    // dentro de la zona de parada
    std::pair{0.4, 0.0},    // justo en el límite: parada
    std::pair{0.7, 0.25},   // a mitad del frenado
    std::pair{1.0, 0.5},    // en el límite de frenado: libre
    std::pair{3.0, 0.5}));  // lejos: libre

TEST(SafeVelocity, NoObstacle)
{
  EXPECT_NEAR(
    safe_linear_velocity(0.5, std::numeric_limits<double>::infinity(), kConfig), 0.5, 1e-9);
}
