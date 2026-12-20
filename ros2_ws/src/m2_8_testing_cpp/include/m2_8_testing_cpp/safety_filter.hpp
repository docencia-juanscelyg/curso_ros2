// Lógica pura del filtro de seguridad (módulo 2.8, C++).
//
// Qué hace
//   Dos funciones sin ninguna dependencia de ROS (solo la biblioteca estándar):
//   - min_range_in_sector(): distancia mínima válida del lidar dentro de un
//     sector frontal.
//   - safe_linear_velocity(): velocidad lineal permitida según esa distancia.
//   Es la misma lógica que m2_8_testing_py/safety_filter.py, línea a línea.
//
// Conceptos que demuestra
//   Separar la lógica (tests unitarios con gtest, rápidos y sin ROS) del nodo
//   (tests de integración con launch_testing). Al no depender de rclcpp, la
//   biblioteca se compila y se prueba en milisegundos.
//
// Cómo probarlo
//   colcon build --symlink-install --packages-select m2_8_testing_cpp
//   colcon test --packages-select m2_8_testing_cpp && colcon test-result --verbose
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Cpp.html

#ifndef M2_8_TESTING_CPP__SAFETY_FILTER_HPP_
#define M2_8_TESTING_CPP__SAFETY_FILTER_HPP_

#include <numbers>
#include <vector>

namespace m2_8_testing_cpp
{

// Parámetros del filtro de seguridad (mismos valores por defecto que en Python).
struct SafetyConfig
{
  double stop_distance{0.4};                            // por debajo: parada [m]
  double slow_distance{1.0};                            // por encima: libre [m]
  double sector_half_angle{30.0 * std::numbers::pi / 180.0};  // semiancho [rad]
};

// Distancia mínima válida en el sector |ángulo| <= half_angle. Ignora NaN,
// infinitos y lecturas fuera de [range_min, range_max]. Si no hay ninguna
// válida devuelve +infinito (no hay obstáculo a la vista).
double min_range_in_sector(
  const std::vector<float> & ranges, double angle_min, double angle_increment,
  double range_min, double range_max, double half_angle);

// Velocidad lineal permitida: 0 por debajo de stop_distance, reducción lineal
// hasta slow_distance y la pedida por encima. Marcha atrás y parada no se limitan.
double safe_linear_velocity(
  double requested, double obstacle_distance, const SafetyConfig & config);

}  // namespace m2_8_testing_cpp

#endif  // M2_8_TESTING_CPP__SAFETY_FILTER_HPP_
