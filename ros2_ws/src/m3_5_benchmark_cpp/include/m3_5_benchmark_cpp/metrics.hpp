// Cálculo de métricas de navegación sin ROS (módulo 3.5, C++).
//
// Qué hace
//   Agrupa las cuentas que hace nav_benchmark durante cada intento: distancia
//   recorrida, latencia de reacción, aceleraciones entre órdenes de velocidad
//   consecutivas (suavidad) y periodo entre órdenes (regularidad).
//   Son exactamente las mismas cuentas que m3_5_benchmark_py/metrics.py.
//
// Por qué está separado del nodo
//   No depende de rclcpp: se prueba con gtest sin ROS ni Gazebo
//   (test/test_metrics.cpp), como en el módulo 2.8. Es «header-only» (todo
//   inline) porque es pequeño y así no hace falta una biblioteca aparte.
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Cpp.html

#ifndef M3_5_BENCHMARK_CPP__METRICS_HPP_
#define M3_5_BENCHMARK_CPP__METRICS_HPP_

#include <algorithm>
#include <cmath>
#include <numeric>
#include <optional>
#include <vector>

namespace m3_5_benchmark_cpp
{

// Ángulo de guiñada (yaw) [rad] de un cuaternio unitario (rotación alrededor de Z).
inline double yaw_from_quaternion(double x, double y, double z, double w)
{
  return std::atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z));
}

// a - b normalizado a [-pi, pi].
// ERROR TÍPICO: restar ángulos sin normalizar (3.1 - (-3.1) = 6.2 rad, cuando
// los dos ángulos están a 0.08 rad el uno del otro).
inline double angle_diff(double a, double b)
{
  const double d = a - b;
  return std::atan2(std::sin(d), std::cos(d));
}

class TrialMetrics
{
public:
  explicit TrialMetrics(double min_cmd_speed = 1e-3)
  : min_cmd_speed_(min_cmd_speed) {}

  // Empieza un intento nuevo en el instante t [s] (reloj del nodo).
  void reset(double t)
  {
    start_time_ = t;
    reaction_time_.reset();
    path_length_ = 0.0;
    cmd_count_ = 0;
    last_xy_.reset();
    has_last_cmd_ = false;
    periods_.clear();
    lin_acc_.clear();
    ang_acc_.clear();
  }

  // Suma el tramo recorrido desde la última odometría.
  void add_odom(double x, double y)
  {
    if (last_xy_) {
      path_length_ += std::hypot(x - last_xy_->first, y - last_xy_->second);
    }
    last_xy_ = std::make_pair(x, y);
  }

  // Registra una orden de velocidad (v [m/s], w [rad/s]) en el instante t [s].
  void add_cmd(double t, double v, double w)
  {
    ++cmd_count_;
    if (!reaction_time_ && (std::abs(v) > min_cmd_speed_ || std::abs(w) > min_cmd_speed_)) {
      reaction_time_ = t - start_time_;
    }
    if (has_last_cmd_) {
      const double dt = t - last_t_;
      // Dos órdenes con la misma marca de tiempo no aportan aceleración.
      if (dt > 1e-6) {
        periods_.push_back(dt);
        lin_acc_.push_back(std::abs(v - last_v_) / dt);
        ang_acc_.push_back(std::abs(w - last_w_) / dt);
      }
    }
    has_last_cmd_ = true;
    last_t_ = t;
    last_v_ = v;
    last_w_ = w;
  }

  double start_time() const {return start_time_;}
  std::optional<double> reaction_time() const {return reaction_time_;}
  double path_length() const {return path_length_;}
  unsigned int cmd_count() const {return cmd_count_;}
  double mean_abs_linear_acc() const {return mean(lin_acc_);}
  double mean_abs_angular_acc() const {return mean(ang_acc_);}
  double cmd_period_mean() const {return mean(periods_);}
  double cmd_period_max() const
  {
    return periods_.empty() ? 0.0 : *std::max_element(periods_.begin(), periods_.end());
  }

private:
  static double mean(const std::vector<double> & v)
  {
    return v.empty() ? 0.0 : std::accumulate(v.begin(), v.end(),
        0.0) / static_cast<double>(v.size());
  }

  double min_cmd_speed_;
  double start_time_{0.0};
  std::optional<double> reaction_time_;
  double path_length_{0.0};
  unsigned int cmd_count_{0};
  std::optional<std::pair<double, double>> last_xy_;
  bool has_last_cmd_{false};
  double last_t_{0.0}, last_v_{0.0}, last_w_{0.0};
  std::vector<double> periods_, lin_acc_, ang_acc_;
};

}  // namespace m3_5_benchmark_cpp

#endif  // M3_5_BENCHMARK_CPP__METRICS_HPP_
