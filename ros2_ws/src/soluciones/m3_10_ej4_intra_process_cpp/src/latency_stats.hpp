// latency_stats.hpp — Estadísticas de latencia y QoS común para el par
// ping/pong (solución del ejercicio 4 del módulo 3.10; copia de m3_10_performance_cpp).
//
// Qué hace:
//   - summarize() resume un vector de latencias (en ms): número de muestras,
//     media, percentiles p50/p95/p99 y máximo.
//   - format_summary() lo convierte en una línea de texto idéntica a la de la
//     versión Python (latency_stats.py), para comparar salidas línea a línea.
//   - qos_from_parameters() declara reliability y depth en el nodo y devuelve
//     el QoS: ping y pong deben usar el mismo.
//
// Por qué percentiles y no solo la media:
//   En robótica importa el peor caso. La media esconde los picos; p99 y el
//   máximo los muestran. Se usa el rango más cercano (nearest-rank): el
//   percentil p es el elemento ceil(p/100 * n) de la lista ordenada (contando
//   desde 1). No interpola y da lo mismo en Python y en C++.
//
// Solo cabecera (funciones inline): la comparten latency_ping, latency_pong y
// el test, sin necesidad de compilar una biblioteca.
//
// Documentación oficial:
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html

#ifndef LATENCY_STATS_HPP_
#define LATENCY_STATS_HPP_

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>

#include "rclcpp/rclcpp.hpp"

namespace m3_10_ej4_intra_process_cpp
{

struct Summary
{
  std::size_t n {0};
  double mean {std::numeric_limits<double>::quiet_NaN()};
  double p50 {std::numeric_limits<double>::quiet_NaN()};
  double p95 {std::numeric_limits<double>::quiet_NaN()};
  double p99 {std::numeric_limits<double>::quiet_NaN()};
  double maximum {std::numeric_limits<double>::quiet_NaN()};
};

// Percentil p (0-100) por rango más cercano; el vector debe estar ordenado.
inline double percentile(const std::vector<double> & sorted, double p)
{
  if (sorted.empty()) {
    return std::numeric_limits<double>::quiet_NaN();
  }
  // ERROR TÍPICO: usar static_cast<size_t>(p / 100 * n) como índice. Con
  // n=100 y p=99 da 99, el ÚLTIMO elemento (el máximo), no el p99.
  const auto rank = std::max<std::size_t>(
    1, static_cast<std::size_t>(std::ceil(p / 100.0 * static_cast<double>(sorted.size()))));
  return sorted[rank - 1];
}

// Recibe el vector por valor: lo ordenamos sin tocar el del llamante.
inline Summary summarize(std::vector<double> values)
{
  Summary s;
  if (values.empty()) {
    return s;
  }
  std::sort(values.begin(), values.end());
  s.n = values.size();
  s.mean = std::accumulate(values.begin(), values.end(), 0.0) / static_cast<double>(s.n);
  s.p50 = percentile(values, 50);
  s.p95 = percentile(values, 95);
  s.p99 = percentile(values, 99);
  s.maximum = values.back();
  return s;
}

inline std::string format_summary(const Summary & s)
{
  char buffer[160];
  std::snprintf(
    buffer, sizeof(buffer), "n=%zu media=%.3f p50=%.3f p95=%.3f p99=%.3f max=%.3f ms",
    s.n, s.mean, s.p50, s.p95, s.p99, s.maximum);
  return buffer;
}

// Declara reliability y depth en el nodo y construye el QoS.
inline rclcpp::QoS qos_from_parameters(rclcpp::Node & node)
{
  const auto reliability = node.declare_parameter<std::string>("reliability", "reliable");
  const auto depth = node.declare_parameter<int64_t>("depth", 10);
  if (depth < 1) {
    throw std::invalid_argument("depth debe ser >= 1");
  }
  rclcpp::QoS qos(rclcpp::KeepLast(static_cast<std::size_t>(depth)));
  if (reliability == "reliable") {
    qos.reliable();
  } else if (reliability == "best_effort") {
    qos.best_effort();
  } else {
    throw std::invalid_argument(
            "reliability='" + reliability + "' no es válido; usa reliable o best_effort");
  }
  return qos;
}

}  // namespace m3_10_ej4_intra_process_cpp

#endif  // LATENCY_STATS_HPP_
