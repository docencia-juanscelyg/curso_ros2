// scene_builder.cpp — Añade obstáculos a la planning scene de move_group
// (solución del ejercicio 2 del módulo 3.8, C++).
//
// Qué hace (lo mismo que scene_builder.py de m3_8_ej2_scene_py):
//   Construye un PlanningScene «diferencial» con una mesa y una pared (y, con
//   block_goal:=true, un bloque justo en el objetivo cartesiano de la demo) y
//   lo envía al servicio /apply_planning_scene de move_group. Espera la
//   respuesta y termina.
//
// Conceptos de ROS 2 / MoveIt que demuestra:
//   - La planning scene es estado de move_group que se modifica con un
//     servicio normal de ROS 2 (PlanningSceneInterface hace esto por dentro).
//   - PlanningScene con is_diff = true: solo se envían los cambios.
//
// Cómo ejecutarlo (con move_group en marcha):
//   ros2 launch m3_8_moveit_cpp prbt_moveit.launch.py rviz:=true
//   ros2 run m3_8_ej2_scene_cpp scene_builder --ros-args -p block_goal:=true
//
// Documentación oficial:
//   https://moveit.picknik.ai/main/doc/examples/planning_scene_ros_api/planning_scene_ros_api_tutorial.html

#include <array>
#include <chrono>
#include <memory>
#include <string>
#include <vector>

#include "geometry_msgs/msg/pose.hpp"
#include "moveit_msgs/msg/collision_object.hpp"
#include "moveit_msgs/msg/planning_scene.hpp"
#include "moveit_msgs/srv/apply_planning_scene.hpp"
#include "rclcpp/rclcpp.hpp"
#include "shape_msgs/msg/solid_primitive.hpp"

using namespace std::chrono_literals;
using moveit_msgs::msg::CollisionObject;

namespace
{
// Crea una caja en el marco world con su tamaño y su centro (en metros).
CollisionObject make_box(
  const std::string & id, const std::array<double, 3> & size,
  const std::array<double, 3> & center)
{
  CollisionObject box;
  box.header.frame_id = "world";
  box.id = id;
  shape_msgs::msg::SolidPrimitive primitive;
  primitive.type = shape_msgs::msg::SolidPrimitive::BOX;
  primitive.dimensions = {size[0], size[1], size[2]};
  geometry_msgs::msg::Pose pose;
  pose.position.x = center[0];
  pose.position.y = center[1];
  pose.position.z = center[2];
  pose.orientation.w = 1.0;
  box.primitives.push_back(primitive);
  box.primitive_poses.push_back(pose);
  box.operation = CollisionObject::ADD;
  return box;
}
}  // namespace

class SceneBuilder : public rclcpp::Node
{
public:
  SceneBuilder()
  : Node("scene_builder")
  {
    block_goal_ = declare_parameter<bool>("block_goal", false);
    client_ = create_client<moveit_msgs::srv::ApplyPlanningScene>("/apply_planning_scene");
  }

  moveit_msgs::msg::PlanningScene build_scene() const
  {
    moveit_msgs::msg::PlanningScene scene;
    // is_diff = true: move_group AÑADE estos objetos a su escena.
    // ERROR TÍPICO: dejarlo en false. El mensaje sustituye la escena COMPLETA
    // (incluido el estado del robot) por la que enviamos, casi vacía.
    scene.is_diff = true;
    // Mesa: su cara superior queda 1 cm por debajo de la base del brazo.
    // ERROR TÍPICO: ponerla justo en z = 0. La base del robot la toca, el
    // estado inicial queda en colisión y TODOS los planes fallan.
    scene.world.collision_objects.push_back(make_box("mesa", {1.2, 1.2, 0.04}, {0.0, 0.0, -0.03}));
    // Pared detrás de la zona de trabajo.
    scene.world.collision_objects.push_back(make_box("pared", {1.2, 0.04, 1.0}, {0.0, -0.65, 0.5}));
    if (block_goal_) {
      // Bloque centrado en el objetivo cartesiano de la demo (prbt_tcp en
      // (-0.22, 0.34, 0.45)): ninguna solución de la IK estará libre.
      scene.world.collision_objects.push_back(
        make_box("bloqueo", {0.12, 0.12, 0.12}, {-0.22, 0.34, 0.45}));
    }
    return scene;
  }

  bool apply()
  {
    if (!client_->wait_for_service(10s)) {
      RCLCPP_ERROR(get_logger(), "No está /apply_planning_scene: ¿está move_group en marcha?");
      return false;
    }
    auto request = std::make_shared<moveit_msgs::srv::ApplyPlanningScene::Request>();
    request->scene = build_scene();
    auto future = client_->async_send_request(request);
    // spin_until_future_complete procesa la respuesta sin bloquear el nodo.
    // ERROR TÍPICO: llamar a future.get() sin hacer spin: nadie procesa la
    // respuesta y el programa se queda esperando para siempre.
    if (rclcpp::spin_until_future_complete(shared_from_this(), future, 5s) !=
      rclcpp::FutureReturnCode::SUCCESS || !future.get()->success)
    {
      RCLCPP_ERROR(get_logger(), "move_group no aplicó la escena");
      return false;
    }
    std::string names;
    for (const auto & object : request->scene.world.collision_objects) {
      names += (names.empty() ? "" : ", ") + object.id;
    }
    RCLCPP_INFO(get_logger(), "Escena aplicada: %s", names.c_str());
    return true;
  }

private:
  bool block_goal_ {false};
  rclcpp::Client<moveit_msgs::srv::ApplyPlanningScene>::SharedPtr client_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // shared_from_this() (dentro de apply) exige que el nodo viva en un
  // shared_ptr: por eso make_shared y no una variable local.
  auto node = std::make_shared<SceneBuilder>();
  const bool ok = node->apply();
  rclcpp::shutdown();
  return ok ? 0 : 1;
}
