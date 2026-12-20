// Implementación de la lógica pura del filtro de seguridad (módulo 2.8, C++).
// Ver include/m2_8_testing_cpp/safety_filter.hpp.
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Cpp.html

#include "m2_8_testing_cpp/safety_filter.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <limits>

namespace m2_8_testing_cpp
{

double min_range_in_sector(
  const std::vector<float> & ranges, double angle_min, double angle_increment,
  double range_min, double range_max, double half_angle)
{
  double closest = std::numeric_limits<double>::infinity();
  for (std::size_t i = 0; i < ranges.size(); ++i) {
    // Normalizamos el ángulo a [-pi, pi]: algunos lidares barren de 0 a 2*pi.
    // ERROR TÍPICO: no normalizar; con esos lidares el sector frontal sale vacío.
    double angle = angle_min + static_cast<double>(i) * angle_increment;
    angle = std::atan2(std::sin(angle), std::cos(angle));
    if (std::abs(angle) > half_angle) {
      continue;
    }
    const double distance = ranges[i];
    // std::isfinite descarta NaN e infinito (el lidar da inf si no choca con nada).
    if (!std::isfinite(distance) || distance < range_min || distance > range_max) {
      continue;
    }
    closest = std::min(closest, distance);
  }
  return closest;
}

double safe_linear_velocity(
  double requested, double obstacle_distance, const SafetyConfig & config)
{
  if (requested <= 0.0) {
    return requested;
  }
  if (obstacle_distance <= config.stop_distance) {
    return 0.0;
  }
  if (obstacle_distance >= config.slow_distance) {
    return requested;
  }
  const double scale = (obstacle_distance - config.stop_distance) /
    (config.slow_distance - config.stop_distance);
  return requested * scale;
}

}  // namespace m2_8_testing_cpp
