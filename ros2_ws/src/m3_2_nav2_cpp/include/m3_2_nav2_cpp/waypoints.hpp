// waypoints.hpp — Conversión del parámetro «waypoints» (módulo 3.2, C++).
//
// Función pura (sin ROS) en una cabecera aparte para poder probarla con gtest
// (test/test_waypoints.cpp) sin arrancar ningún nodo.
//
// Documentación oficial:
//   Tests con gtest: https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Cpp.html

#ifndef M3_2_NAV2_CPP__WAYPOINTS_HPP_
#define M3_2_NAV2_CPP__WAYPOINTS_HPP_

#include <cstddef>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

namespace m3_2_nav2_cpp
{

using Waypoint = std::tuple<double, double, double>;

// Convierte [x1, y1, yaw1, x2, ...] en {(x1, y1, yaw1), ...}.
// Lanza std::invalid_argument si la longitud no es múltiplo de 3.
inline std::vector<Waypoint> parse_waypoints(const std::vector<double> & flat)
{
  if (flat.empty() || flat.size() % 3 != 0) {
    throw std::invalid_argument(
            "«waypoints» debe tener 3 números por waypoint (x, y, yaw); tiene " +
            std::to_string(flat.size()));
  }
  std::vector<Waypoint> waypoints;
  for (std::size_t i = 0; i < flat.size(); i += 3) {
    waypoints.emplace_back(flat[i], flat[i + 1], flat[i + 2]);
  }
  return waypoints;
}

}  // namespace m3_2_nav2_cpp

#endif  // M3_2_NAV2_CPP__WAYPOINTS_HPP_
