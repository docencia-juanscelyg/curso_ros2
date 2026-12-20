// Tests del SafeCarrotController (módulo 3.4, reto 4).
//
// 1. La función pura speed_factor().
// 2. El plugin se carga con pluginlib (como en EasyNav) y se inicializa.
//
// Ejecutar: colcon test --packages-select m3_4_ej4_safe_carrot_cpp

#include <gtest/gtest.h>

#include <memory>

#include "easynav_core/ControllerMethodBase.hpp"
#include "m3_4_ej4_safe_carrot_cpp/safe_carrot_controller.hpp"
#include "pluginlib/class_loader.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_lifecycle/lifecycle_node.hpp"

using m3_4_ej4_safe_carrot_cpp::SafeCarrotController;

TEST(SafeCarrotPure, SpeedFactor)
{
  EXPECT_DOUBLE_EQ(SafeCarrotController::speed_factor(0.10, 0.15, 0.6), 0.0);
  EXPECT_DOUBLE_EQ(SafeCarrotController::speed_factor(0.15, 0.15, 0.6), 0.0);
  EXPECT_NEAR(SafeCarrotController::speed_factor(0.375, 0.15, 0.6), 0.5, 1e-9);
  EXPECT_DOUBLE_EQ(SafeCarrotController::speed_factor(0.6, 0.15, 0.6), 1.0);
  EXPECT_DOUBLE_EQ(SafeCarrotController::speed_factor(5.0, 0.15, 0.6), 1.0);
}

TEST(SafeCarrotPlugin, LoadsWithPluginlib)
{
  pluginlib::ClassLoader<easynav::ControllerMethodBase> loader(
    "easynav_core", "easynav::ControllerMethodBase");
  auto controller = loader.createSharedInstance("m3_4_ej4_safe_carrot_cpp/SafeCarrotController");
  auto node = std::make_shared<rclcpp_lifecycle::LifecycleNode>("test_safe_carrot_node");
  controller->initialize(node, "safe_carrot");
  EXPECT_TRUE(node->has_parameter("safe_carrot.stop_dist"));
  // Los parámetros de la clase base también se declaran.
  EXPECT_TRUE(node->has_parameter("safe_carrot.lookahead_dist"));
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  ::testing::InitGoogleTest(&argc, argv);
  const int result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
