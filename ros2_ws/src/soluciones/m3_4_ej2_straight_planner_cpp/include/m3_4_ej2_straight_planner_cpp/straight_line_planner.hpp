// Planificador «en línea recta» para EasyNav (módulo 3.4, ejercicio 2).
//
// Qué hace: une la pose del robot con el primer objetivo mediante un segmento
// recto, muestreado a la resolución del costmap, y lo escribe como "path" en el
// NavState. Si algún punto del segmento cae en una celda letal o inscrita, no
// hay ruta: deja "path" vacío y escribe en "straight_line.blocked_at" dónde se
// cortó la línea.
//
// Conceptos de ROS 2 / EasyNav que demuestra:
//   - Un plugin de PLANIFICADOR: hereda de easynav::PlannerMethodBase e
//     implementa update(NavState &), que EasyNav llama en el ciclo de no tiempo
//     real a la frecuencia «freq» del plugin.
//   - El contrato con el resto de módulos es solo el NavState: lee "goals",
//     "robot_pose" y "map" (Costmap2D del CostmapMapsManager) y escribe "path".
//     El controlador no sabe qué planificador generó la ruta.
//   - pluginlib: el XML se asocia a easynav_core (paquete de la clase base).
//
// Es un planificador didáctico: solo sirve si el objetivo se ve en línea recta.
// Con una pared en medio, falla. Justo eso es lo que hay que observar.
//
// Compilar:   colcon build --symlink-install --packages-select m3_4_ej2_straight_planner_cpp
// Ejecutar:   ros2 launch m3_4_ej2_straight_planner_cpp straight.launch.py
// Documentación: https://easynavigation.github.io/latest/developer_guide/design.html

#ifndef M3_4_EJ2_STRAIGHT_PLANNER_CPP__STRAIGHT_LINE_PLANNER_HPP_
#define M3_4_EJ2_STRAIGHT_PLANNER_CPP__STRAIGHT_LINE_PLANNER_HPP_

#include <optional>
#include <utility>

#include "easynav_common/types/NavState.hpp"
#include "easynav_core/PlannerMethodBase.hpp"
#include "easynav_costmap_common/costmap_2d.hpp"
#include "geometry_msgs/msg/pose.hpp"
#include "nav_msgs/msg/path.hpp"
#include "rclcpp/rclcpp.hpp"

namespace m3_4_ej2_straight_planner_cpp
{

class StraightLinePlanner : public easynav::PlannerMethodBase
{
public:
  StraightLinePlanner() = default;
  ~StraightLinePlanner() override = default;

  // Se llama al cargar el plugin y en cada reconfiguración: lee los parámetros
  // y crea el publicador de la ruta (para verla en RViz).
  void on_initialize() override;

  // Muestrea el segmento start → goal cada «step» metros (incluye los dos
  // extremos). Cada pose mira en la dirección del segmento; la última tiene la
  // orientación del objetivo. Es una función pura: se prueba sin ROS.
  static nav_msgs::msg::Path straight_path(
    const geometry_msgs::msg::Pose & start, const geometry_msgs::msg::Pose & goal,
    double step);

  // Primer punto de la ruta que cae en una celda con coste >= max_cost (o fuera
  // del mapa). nullopt si toda la ruta es transitable.
  static std::optional<std::pair<double, double>> first_blocked(
    const nav_msgs::msg::Path & path, const easynav::Costmap2D & map, unsigned char max_cost);

protected:
  void update(easynav::NavState & nav_state) override;

private:
  // Publica (si alguien escucha) y escribe la ruta en el NavState.
  void set_path(easynav::NavState & nav_state, const nav_msgs::msg::Path & path);

  // Celdas con coste >= blocking_cost se consideran ocupadas. Por defecto,
  // INSCRIBED_INFLATED_OBSTACLE (253): el centro del robot ahí ya choca.
  int blocking_cost_ {253};
  rclcpp::Publisher<nav_msgs::msg::Path>::SharedPtr path_pub_;
  bool was_blocked_ {false};
};

}  // namespace m3_4_ej2_straight_planner_cpp

#endif  // M3_4_EJ2_STRAIGHT_PLANNER_CPP__STRAIGHT_LINE_PLANNER_HPP_
