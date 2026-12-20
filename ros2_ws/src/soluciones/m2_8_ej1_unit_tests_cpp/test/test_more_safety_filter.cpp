// Tests unitarios adicionales de safety_filter (solución 2.8, ejercicio 1).
//
// Qué hace
//   Los mismos casos límite que test_more_safety_filter.py de Python:
//   lecturas no válidas, lidar de 0 a 2π, marcha atrás, borde del sector,
//   propiedad "nunca acelera al acercarse" y configuración propia.
//
// Conceptos que demuestra
//   - gtest: TEST(), EXPECT_* (sigue tras fallar) frente a ASSERT_* (corta
//     el test), EXPECT_DOUBLE_EQ y TEST_P para casos parametrizados.
//   - Enlazar una biblioteca exportada por otro paquete
//     (m2_8_testing_cpp::safety_filter).
//
// Cómo ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-up-to m2_8_ej1_unit_tests_cpp
//   colcon test --packages-select m2_8_ej1_unit_tests_cpp
//   colcon test-result --verbose
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Cpp.html

#include <gtest/gtest.h>

#include <cmath>
#include <limits>
#include <numbers>
#include <utility>
#include <vector>

#include "m2_8_testing_cpp/safety_filter.hpp"

namespace
{

using m2_8_testing_cpp::min_range_in_sector;
using m2_8_testing_cpp::safe_linear_velocity;
using m2_8_testing_cpp::SafetyConfig;

constexpr double kDeg = std::numbers::pi / 180.0;
constexpr double kInf = std::numeric_limits<double>::infinity();
constexpr float kInfF = std::numeric_limits<float>::infinity();
constexpr float kNanF = std::numeric_limits<float>::quiet_NaN();

// Atajo: lidar típico (0.12–10 m) y sector de ±30 grados, ángulos en grados.
double sector(const std::vector<float> & ranges, double angle_min_deg)
{
  return min_range_in_sector(
    ranges, angle_min_deg * kDeg, 1.0 * kDeg, 0.12, 10.0, 30.0 * kDeg);
}

TEST(MoreSafetyFilter, InvalidReadingsAreIgnored)
{
  // Cinco haces frontales (-2°..2°): solo 0.8 es válida; 0.05 < range_min.
  const std::vector<float> ranges{kNanF, kInfF, 0.05F, 0.8F, -kInfF};
  EXPECT_NEAR(sector(ranges, -2.0), 0.8, 1e-6);
}

TEST(MoreSafetyFilter, AllInvalidMeansNoObstacle)
{
  const std::vector<float> ranges{kNanF, kInfF, 0.0F, 50.0F};
  const double distance = sector(ranges, -2.0);
  EXPECT_EQ(distance, kInf);
  EXPECT_DOUBLE_EQ(safe_linear_velocity(0.5, distance, SafetyConfig{}), 0.5);
}

TEST(MoreSafetyFilter, LidarFromZeroToTwoPi)
{
  // ERROR TÍPICO: suponer que angle_min siempre vale -π. El haz de 350°
  // (= -10°) está delante; sin normalizar el ángulo se ignoraría.
  std::vector<float> ranges(360, 5.0F);
  ranges[350] = 0.3F;
  EXPECT_NEAR(sector(ranges, 0.0), 0.3, 1e-6);
}

TEST(MoreSafetyFilter, ReverseIsAllowedWithObstacleAhead)
{
  EXPECT_DOUBLE_EQ(safe_linear_velocity(-0.2, 0.1, SafetyConfig{}), -0.2);
}

TEST(MoreSafetyFilter, SectorEdge)
{
  // ERROR TÍPICO: probar justo en 30.0°: con coma flotante el resultado
  // depende de redondeos. Probamos medio grado a cada lado del borde.
  EXPECT_NEAR(sector({0.5F}, 29.5), 0.5, 1e-6);
  EXPECT_NEAR(sector({0.5F}, -29.5), 0.5, 1e-6);
  EXPECT_EQ(sector({0.5F}, 30.5), kInf);
  EXPECT_EQ(sector({0.5F}, -30.5), kInf);
}

TEST(MoreSafetyFilter, VelocityNeverIncreasesWhenCloser)
{
  // Test de propiedad: barremos la distancia de 3 m a 0 m.
  const SafetyConfig config{};
  double previous = kInf;
  for (int step = 300; step >= 0; --step) {
    const double allowed = safe_linear_velocity(0.5, step / 100.0, config);
    ASSERT_GE(allowed, 0.0) << "distancia " << step / 100.0;
    ASSERT_LE(allowed, previous) << "distancia " << step / 100.0;
    previous = allowed;
  }
}

// Casos parametrizados: (distancia, velocidad esperada) con stop 0.2 y
// slow 0.5. Equivale a @pytest.mark.parametrize.
class CustomConfig : public ::testing::TestWithParam<std::pair<double, double>> {};

TEST_P(CustomConfig, ScalesBetweenStopAndSlow)
{
  const auto [distance, expected] = GetParam();
  const SafetyConfig config{0.2, 0.5, 30.0 * kDeg};
  EXPECT_NEAR(safe_linear_velocity(0.5, distance, config), expected, 1e-9);
}

INSTANTIATE_TEST_SUITE_P(
  Distances, CustomConfig,
  ::testing::Values(
    std::pair{0.1, 0.0}, std::pair{0.2, 0.0}, std::pair{0.35, 0.25},
    std::pair{0.5, 0.5}, std::pair{2.0, 0.5}));

}  // namespace
