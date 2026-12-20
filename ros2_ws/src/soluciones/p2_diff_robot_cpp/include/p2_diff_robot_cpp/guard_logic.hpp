// guard_logic.hpp: lógica pura del guardián de colisiones del proyecto P2 (sin ROS).
//
// Separar la lógica del nodo permite probarla con gtest en milisegundos, sin
// arrancar ROS ni el simulador (módulo 2.8). Es la misma lógica que
// p2_diff_robot_py/guard_logic.py, función por función.
// Convenios: ángulos en radianes, distancias en metros; el ángulo 0 del láser
// mira hacia delante (REP 103).
// Documentación: https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Testing.html

#ifndef P2_DIFF_ROBOT_CPP__GUARD_LOGIC_HPP_
#define P2_DIFF_ROBOT_CPP__GUARD_LOGIC_HPP_

#include <cmath>
#include <utility>
#include <vector>

namespace p2_diff_robot_cpp
{

/// Parámetros del guardián (los mismos que declara el nodo).
struct GuardLimits
{
  double stop_distance{0.45};
  double slow_distance{1.0};
  double sector_half_angle{30.0 * M_PI / 180.0};
  double max_linear{0.5};
  double max_angular{1.5};
};

/// Distancia mínima válida en el sector [-half_angle, half_angle].
/// Ignora NaN, infinitos y valores fuera de [range_min, range_max]. Si no hay
/// ninguna lectura válida devuelve infinito: camino libre hasta donde ve el sensor.
double min_range_in_sector(
  const std::vector<float> & ranges, double angle_min, double angle_increment,
  double range_min, double range_max, double half_angle);

/// Velocidad segura (lineal, angular) para la distancia frontal dada.
/// Satura a los máximos; hacia delante: 0 por debajo de stop_distance y
/// reducción lineal hasta slow_distance. Marcha atrás y giros, siempre.
std::pair<double, double> limit_command(
  double linear, double angular, double front_distance, const GuardLimits & limits);

}  // namespace p2_diff_robot_cpp

#endif  // P2_DIFF_ROBOT_CPP__GUARD_LOGIC_HPP_
