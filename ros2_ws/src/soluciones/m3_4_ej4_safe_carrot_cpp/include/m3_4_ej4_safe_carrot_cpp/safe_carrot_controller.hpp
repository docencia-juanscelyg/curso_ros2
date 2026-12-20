// Controlador «zanahoria prudente» para EasyNav (módulo 3.4, reto 4).
//
// Qué hace: reutiliza el CarrotController del módulo 3.4 (hereda de él) y, tras
// calcular su mando, reduce la velocidad lineal según la distancia al obstáculo
// más cercano DELANTE del robot, medida con las percepciones de puntos del
// NavState (el láser). Entre slow_dist y stop_dist la velocidad baja de forma
// lineal; por debajo de stop_dist el robot no avanza (sí puede girar).
//
// Conceptos de ROS 2 / EasyNav que demuestra:
//   - Reutilizar un plugin desde otro paquete: se enlaza con su biblioteca
//     exportada (m3_4_easynav_plugins_cpp::carrot_controller) y se hereda.
//   - Leer percepciones del NavState: get_by_type<PointPerception>() y la vista
//     PointPerceptionsOpsView, que fusiona los sensores en el frame del robot y
//     filtra una caja delante de él sin copiar la nube.
//   - Dejar datos de depuración en el NavState ("safe_carrot.obstacle_dist"),
//     visibles con «ros2 easynav nav_state».
//
// Compilar:   colcon build --symlink-install --packages-select m3_4_ej4_safe_carrot_cpp
// Ejecutar:   ros2 launch m3_4_ej4_safe_carrot_cpp safe_carrot.launch.py
// Documentación: https://easynavigation.github.io/latest/developer_guide/design.html

#ifndef M3_4_EJ4_SAFE_CARROT_CPP__SAFE_CARROT_CONTROLLER_HPP_
#define M3_4_EJ4_SAFE_CARROT_CPP__SAFE_CARROT_CONTROLLER_HPP_

#include "easynav_common/types/NavState.hpp"
#include "m3_4_easynav_plugins_cpp/carrot_controller.hpp"
#include "rclcpp/rclcpp.hpp"

namespace m3_4_ej4_safe_carrot_cpp
{

class SafeCarrotController : public m3_4_easynav_plugins_cpp::CarrotController
{
public:
  SafeCarrotController() = default;
  ~SafeCarrotController() override = default;

  // Lee los parámetros propios y deja que la clase base lea los suyos.
  void on_initialize() override;

  // Mando de la zanahoria, después limitado por la distancia al obstáculo.
  void update_rt(easynav::NavState & nav_state) override;

  // Factor de escala [0, 1] de la velocidad lineal para un obstáculo a `dist`
  // metros: 0 si dist <= stop_dist, 1 si dist >= slow_dist, lineal entre medias.
  // Función pura: se prueba sin ROS.
  static double speed_factor(double dist, double stop_dist, double slow_dist);

private:
  // Distancia [m] desde el borde del robot al punto más cercano dentro de la
  // caja de vigilancia (delante del robot). Infinito si no hay ninguno.
  double min_obstacle_distance(easynav::NavState & nav_state) const;

  double stop_dist_ {0.15};      // [m] más cerca que esto: no avanzar
  double slow_dist_ {0.6};       // [m] a partir de aquí se empieza a frenar
  double lookahead_box_ {1.0};   // [m] largo de la caja de vigilancia
  double robot_radius_ {0.25};   // [m] de system_node.robot_geometry
  bool was_slowing_ {false};
};

}  // namespace m3_4_ej4_safe_carrot_cpp

#endif  // M3_4_EJ4_SAFE_CARROT_CPP__SAFE_CARROT_CONTROLLER_HPP_
