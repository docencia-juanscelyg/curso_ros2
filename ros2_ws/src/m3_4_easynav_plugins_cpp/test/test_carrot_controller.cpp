// Tests del CarrotController (módulo 3.4).
//
// 1. Funciones puras (sin ROS): punto más cercano, zanahoria y normalización.
// 2. El plugin cargado con pluginlib, como lo carga EasyNav, y alimentado con un
//    NavState preparado a mano: comprobamos el mando que escribe en "cmd_vel".
//    Así se prueba un plugin sin simulador ni EasyNav completo.
//
// Ejecutar: colcon test --packages-select m3_4_easynav_plugins_cpp

#include <gtest/gtest.h>

#include <cmath>
#include <memory>

#include "easynav_common/types/NavState.hpp"
#include "easynav_core/ControllerMethodBase.hpp"
#include "geometry_msgs/msg/twist_stamped.hpp"
#include "m3_4_easynav_plugins_cpp/carrot_controller.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "nav_msgs/msg/path.hpp"
#include "pluginlib/class_loader.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_lifecycle/lifecycle_node.hpp"

using m3_4_easynav_plugins_cpp::CarrotController;

// Ruta recta por el eje X, de 0 a 3 m, con un punto cada 0.1 m.
static nav_msgs::msg::Path straight_path()
{
  nav_msgs::msg::Path path;
  path.header.frame_id = "map";
  for (int i = 0; i <= 30; ++i) {
    geometry_msgs::msg::PoseStamped p;
    p.header.frame_id = "map";
    p.pose.position.x = 0.1 * i;
    p.pose.orientation.w = 1.0;
    path.poses.push_back(p);
  }
  return path;
}

static nav_msgs::msg::Odometry pose_at(double x, double y, double yaw)
{
  nav_msgs::msg::Odometry odom;
  odom.header.frame_id = "map";
  odom.pose.pose.position.x = x;
  odom.pose.pose.position.y = y;
  odom.pose.pose.orientation.z = std::sin(yaw / 2.0);
  odom.pose.pose.orientation.w = std::cos(yaw / 2.0);
  return odom;
}

TEST(CarrotPure, ClosestAndCarrot)
{
  const auto path = straight_path();
  const auto pose = pose_at(1.02, 0.3, 0.0).pose.pose;
  const auto i = CarrotController::closest_index(path, pose);
  EXPECT_EQ(i, 10u);  // x = 1.0
  const auto carrot = CarrotController::carrot_pose(path, i, 0.5);
  EXPECT_NEAR(carrot.position.x, 1.5, 1e-6);
  // Si la ruta restante es más corta que el lookahead, la zanahoria es la meta.
  EXPECT_NEAR(CarrotController::carrot_pose(path, 28, 0.5).position.x, 3.0, 1e-6);
  EXPECT_NEAR(CarrotController::normalize(3.0 * M_PI), M_PI, 1e-9);
}

class CarrotPluginTest : public ::testing::Test
{
protected:
  void SetUp() override
  {
    // pluginlib busca los plugins de la clase base easynav::ControllerMethodBase
    // en los XML registrados para el paquete easynav_core.
    loader_ = std::make_unique<pluginlib::ClassLoader<easynav::ControllerMethodBase>>(
      "easynav_core", "easynav::ControllerMethodBase");
    controller_ = loader_->createSharedInstance("m3_4_easynav_plugins_cpp/CarrotController");
    node_ = std::make_shared<rclcpp_lifecycle::LifecycleNode>("test_carrot_node");
    controller_->initialize(node_, "carrot");
  }

  // Ejecuta un ciclo del controlador y devuelve el mando escrito en el NavState.
  geometry_msgs::msg::TwistStamped run(const nav_msgs::msg::Odometry & odom)
  {
    easynav::NavState nav_state;
    nav_state.set("path", straight_path());
    nav_state.set("robot_pose", odom);
    controller_->internal_update_rt(nav_state, true);  // true: ejecutar ya
    return nav_state.get<geometry_msgs::msg::TwistStamped>("cmd_vel");
  }

  // El loader debe vivir más que las instancias que crea: se declara antes.
  std::unique_ptr<pluginlib::ClassLoader<easynav::ControllerMethodBase>> loader_;
  std::shared_ptr<easynav::ControllerMethodBase> controller_;
  rclcpp_lifecycle::LifecycleNode::SharedPtr node_;
};

TEST_F(CarrotPluginTest, AlignedGoesStraight)
{
  const auto cmd = run(pose_at(0.0, 0.0, 0.0));
  EXPECT_GT(cmd.twist.linear.x, 0.1);
  EXPECT_NEAR(cmd.twist.angular.z, 0.0, 1e-6);
}

TEST_F(CarrotPluginTest, LeftOfPathTurnsRight)
{
  // Robot 0.3 m a la izquierda de la ruta, mirando hacia +X: debe girar a la
  // derecha (w < 0) para volver a ella.
  const auto cmd = run(pose_at(1.0, 0.3, 0.0));
  EXPECT_LT(cmd.twist.angular.z, 0.0);
  EXPECT_GT(cmd.twist.linear.x, 0.0);
}

TEST_F(CarrotPluginTest, BackwardsRotatesInPlace)
{
  // Mirando al revés (yaw = pi): error grande -> gira sin avanzar.
  const auto cmd = run(pose_at(0.0, 0.0, M_PI));
  EXPECT_DOUBLE_EQ(cmd.twist.linear.x, 0.0);
  EXPECT_NE(cmd.twist.angular.z, 0.0);
}

TEST_F(CarrotPluginTest, AtGoalAlignedStops)
{
  // En la meta (x = 3) y con la orientación de la ruta (yaw 0): parado.
  const auto cmd = run(pose_at(2.95, 0.0, 0.0));
  EXPECT_DOUBLE_EQ(cmd.twist.linear.x, 0.0);
  EXPECT_DOUBLE_EQ(cmd.twist.angular.z, 0.0);
}

TEST_F(CarrotPluginTest, AtGoalMisalignedRotates)
{
  // En la meta pero girado 1 rad: gira en el sitio hacia yaw 0 (w < 0).
  const auto cmd = run(pose_at(2.95, 0.0, 1.0));
  EXPECT_DOUBLE_EQ(cmd.twist.linear.x, 0.0);
  EXPECT_LT(cmd.twist.angular.z, 0.0);
}

int main(int argc, char ** argv)
{
  ::testing::InitGoogleTest(&argc, argv);
  rclcpp::init(argc, argv);
  const int result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
