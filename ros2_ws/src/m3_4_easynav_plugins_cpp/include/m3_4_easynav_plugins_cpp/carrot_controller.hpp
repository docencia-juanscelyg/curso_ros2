// Controlador «zanahoria» para EasyNav (módulo 3.4): plugin de controlador.
//
// Qué hace
// --------
// En cada ciclo de TIEMPO REAL lee del NavState la ruta ("path") y la pose del
// robot ("robot_pose"), busca en la ruta un punto a `lookahead_dist` metros por
// delante del punto más cercano (la «zanahoria») y calcula un mando proporcional:
//   - giro:    w = k_angular * error_de_rumbo        (limitado por robot_limits)
//   - avance:  v = min(max, k_linear * dist_meta) * cos(error)  (0 si |error| es grande)
// Escribe el mando en "cmd_vel" y, como ejemplo de clave propia, el error de
// rumbo en "carrot.heading_error" (visible con `ros2 easynav nav_state`).
// Al llegar a la posición, gira en el sitio hasta la orientación del objetivo.
//
// Conceptos que demuestra
// -----------------------
// - Un plugin de pluginlib que hereda de easynav::ControllerMethodBase.
// - on_initialize() (parámetros) y update_rt() (cálculo en el ciclo RT).
// - El NavState como única interfaz: el plugin no crea topics ni suscripciones.
//
// Uso: se selecciona por YAML en controller_node (ver config/carrot.params.yaml).
// Documentación: https://easynavigation.github.io/latest/developer_guide/design.html

#ifndef M3_4_EASYNAV_PLUGINS_CPP__CARROT_CONTROLLER_HPP_
#define M3_4_EASYNAV_PLUGINS_CPP__CARROT_CONTROLLER_HPP_

#include <cstddef>

#include "easynav_common/types/NavState.hpp"
#include "easynav_core/ControllerMethodBase.hpp"
#include "geometry_msgs/msg/pose.hpp"
#include "geometry_msgs/msg/quaternion.hpp"
#include "geometry_msgs/msg/twist_stamped.hpp"
#include "nav_msgs/msg/path.hpp"

namespace m3_4_easynav_plugins_cpp
{

// El plugin hereda de la clase base que EasyNav carga con pluginlib para el
// nodo controlador. pluginlib crea el objeto con el constructor por defecto: los
// parámetros NO se leen en el constructor, sino en on_initialize().
class CarrotController : public easynav::ControllerMethodBase
{
public:
  CarrotController() = default;
  ~CarrotController() override = default;

  // Se llama al configurar EasyNav (y en cada reconfiguración): declara y lee
  // los parámetros del plugin.
  void on_initialize() override;

  // Se llama en el ciclo de tiempo real, a la frecuencia `rt_freq` del plugin.
  void update_rt(easynav::NavState & nav_state) override;

  // Funciones puras (sin ROS): públicas y estáticas para poder probarlas con gtest.
  // Índice del punto de la ruta más cercano a `pose`.
  static std::size_t closest_index(
    const nav_msgs::msg::Path & path,
    const geometry_msgs::msg::Pose & pose);
  // Punto de la ruta a `lookahead` metros (por la ruta) desde el índice `from`.
  static geometry_msgs::msg::Pose carrot_pose(
    const nav_msgs::msg::Path & path,
    std::size_t from, double lookahead);
  // Ángulo normalizado a [-pi, pi].
  static double normalize(double angle);
  // Yaw de un cuaternio.
  static double yaw_of(const geometry_msgs::msg::Quaternion & q);

private:
  // Publica (en el NavState) un mando de velocidad cero.
  void set_stop(easynav::NavState & nav_state);

  // Parámetros (valores por defecto; se sobrescriben en on_initialize()).
  double lookahead_dist_ {0.5};        // [m] distancia de la zanahoria
  double k_angular_ {1.5};             // ganancia del giro
  double k_linear_ {0.8};              // ganancia del avance (frena al llegar)
  double rotate_in_place_angle_ {0.8};  // [rad] más error que esto: girar sin avanzar
  double goal_tolerance_ {0.1};        // [m] distancia a la meta: pasar a girar
  double yaw_tolerance_ {0.1};         // [rad] error de orientación final admitido
  // Límites del robot (controller_node.robot_limits.*), leídos con get_robot_limits().
  double max_linear_vel_ {0.4};
  double max_angular_vel_ {1.0};

  geometry_msgs::msg::TwistStamped cmd_;
};

}  // namespace m3_4_easynav_plugins_cpp

#endif  // M3_4_EASYNAV_PLUGINS_CPP__CARROT_CONTROLLER_HPP_
