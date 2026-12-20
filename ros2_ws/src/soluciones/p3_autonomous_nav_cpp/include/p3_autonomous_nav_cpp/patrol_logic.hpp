// Lógica de la patrulla del proyecto final, sin ROS (P3, C++).
//
// Qué hace
//   PatrolPlan lleva la cuenta de por dónde va la patrulla: objetivo actual,
//   vueltas completadas, reintentos de un objetivo fallido y si ha terminado.
//   El nodo patrol_manager solo le avisa de lo que ocurre y le pregunta a dónde ir.
//   Idéntica a p3_autonomous_nav_py/patrol_logic.py.
//
// Por qué está separada del nodo
//   Se prueba con gtest sin ROS ni simulador (test/test_patrol_logic.cpp).
//
// Documentación oficial:
//   Tests con gtest: https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Cpp.html

#ifndef P3_AUTONOMOUS_NAV_CPP__PATROL_LOGIC_HPP_
#define P3_AUTONOMOUS_NAV_CPP__PATROL_LOGIC_HPP_

#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace p3_autonomous_nav_cpp
{

// Un punto de patrulla con nombre, en el frame map.
struct Waypoint
{
  std::string name;
  double x;
  double y;
  double yaw;
};

class PatrolPlan
{
public:
  enum class FailureAction {Retry, Skip};

  PatrolPlan(std::vector<Waypoint> waypoints, int laps = 0, int max_retries = 1)
  : waypoints_(std::move(waypoints)), laps_(laps), max_retries_(max_retries)
  {
    if (waypoints_.empty()) {
      throw std::invalid_argument("la patrulla necesita al menos un waypoint");
    }
  }

  const Waypoint & current() const {return waypoints_[index_];}
  const std::vector<Waypoint> & waypoints() const {return waypoints_;}
  std::size_t index() const {return index_;}
  int laps_completed() const {return laps_completed_;}
  int skipped() const {return skipped_;}
  bool finished() const {return finished_;}

  // El objetivo actual se ha alcanzado: pasa al siguiente.
  void on_success() {advance();}

  // El objetivo actual ha fallado: reintentar o abandonarlo (un robot que
  // patrulla no debe quedarse atascado en un punto inalcanzable).
  FailureAction on_failure()
  {
    if (retries_ < max_retries_) {
      ++retries_;
      return FailureAction::Retry;
    }
    ++skipped_;
    advance();
    return FailureAction::Skip;
  }

private:
  void advance()
  {
    retries_ = 0;
    if (++index_ >= waypoints_.size()) {
      index_ = 0;
      ++laps_completed_;
      if (laps_ > 0 && laps_completed_ >= laps_) {
        finished_ = true;
      }
    }
  }

  std::vector<Waypoint> waypoints_;
  int laps_;            // 0 = patrullar sin fin
  int max_retries_;
  std::size_t index_{0};
  int laps_completed_{0};
  int retries_{0};
  int skipped_{0};
  bool finished_{false};
};

}  // namespace p3_autonomous_nav_cpp

#endif  // P3_AUTONOMOUS_NAV_CPP__PATROL_LOGIC_HPP_
