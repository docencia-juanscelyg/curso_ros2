// guard_logic.cpp: implementación de la lógica pura del guardián (ver guard_logic.hpp).
//
// Documentación oficial:
//   Tests con gtest: https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Cpp.html

#include "p2_diff_robot_cpp/guard_logic.hpp"

#include <algorithm>
#include <limits>

namespace p2_diff_robot_cpp
{

double min_range_in_sector(
  const std::vector<float> & ranges, double angle_min, double angle_increment,
  double range_min, double range_max, double half_angle)
{
  double best = std::numeric_limits<double>::infinity();
  for (std::size_t i = 0; i < ranges.size(); ++i) {
    // std::remainder lleva el ángulo a [-pi, pi], igual que math.remainder en Python.
    const double angle = std::remainder(
      angle_min + static_cast<double>(i) * angle_increment, 2.0 * M_PI);
    if (std::abs(angle) > half_angle) {
      continue;
    }
    const double r = ranges[i];
    // ERROR TÍPICO: usar std::min_element sin filtrar; un 0.0 o un NaN de una
    // lectura fallida detendría el robot aunque no haya nada delante.
    if (std::isfinite(r) && r >= range_min && r <= range_max) {
      best = std::min(best, r);
    }
  }
  return best;
}

std::pair<double, double> limit_command(
  double linear, double angular, double front_distance, const GuardLimits & limits)
{
  linear = std::clamp(linear, -limits.max_linear, limits.max_linear);
  angular = std::clamp(angular, -limits.max_angular, limits.max_angular);
  if (linear > 0.0) {
    if (front_distance <= limits.stop_distance) {
      linear = 0.0;
    } else if (front_distance < limits.slow_distance) {
      const double scale = (front_distance - limits.stop_distance) /
        (limits.slow_distance - limits.stop_distance);
      linear *= scale;
    }
  }
  return {linear, angular};
}

}  // namespace p2_diff_robot_cpp
