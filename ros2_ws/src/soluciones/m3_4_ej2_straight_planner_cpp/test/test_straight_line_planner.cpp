// Tests del StraightLinePlanner (módulo 3.4, ejercicio 2).
//
// 1. Funciones puras: muestreo del segmento y detección de celdas bloqueadas.
// 2. El plugin cargado con pluginlib y alimentado con un NavState preparado a
//    mano (mapa, pose y objetivo): comprobamos el "path" que escribe.
//
// Ejecutar: colcon test --packages-select m3_4_ej2_straight_planner_cpp

#include <gtest/gtest.h>

#include <cmath>
#include <memory>

#include "easynav_common/types/NavState.hpp"
#include "easynav_core/PlannerMethodBase.hpp"
#include "easynav_costmap_common/cost_values.hpp"
#include "easynav_costmap_common/costmap_2d.hpp"
#include "m3_4_ej2_straight_planner_cpp/straight_line_planner.hpp"
#include "nav_msgs/msg/goals.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "nav_msgs/msg/path.hpp"
#include "pluginlib/class_loader.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_lifecycle/lifecycle_node.hpp"

using m3_4_ej2_straight_planner_cpp::StraightLinePlanner;

static geometry_msgs::msg::Pose pose(double x, double y)
{
  geometry_msgs::msg::Pose p;
  p.position.x = x;
  p.position.y = y;
  p.orientation.w = 1.0;
  return p;
}

// Mapa de 4 x 4 m (80 x 80 celdas de 5 cm) con origen en (0, 0), libre, con una
// pared vertical en x = 2 m si «wall» es true.
static easynav::Costmap2D test_map(bool wall)
{
  easynav::Costmap2D map(80, 80, 0.05, 0.0, 0.0, easynav::FREE_SPACE);
  if (wall) {
    for (unsigned int my = 0; my < 80; ++my) {
      map.setCost(40, my, easynav::LETHAL_OBSTACLE);
    }
  }
  return map;
}

TEST(StraightPure, SamplesIncludeEnds)
{
  const auto path = StraightLinePlanner::straight_path(pose(0.0, 0.0), pose(1.0, 0.0), 0.1);
  ASSERT_EQ(path.poses.size(), 11u);  // 0.0, 0.1, ..., 1.0
  EXPECT_NEAR(path.poses.back().pose.position.x, 1.0, 1e-9);
  EXPECT_NEAR(path.poses[5].pose.position.x, 0.5, 1e-9);
}

TEST(StraightPure, BlockedByWall)
{
  const auto path = StraightLinePlanner::straight_path(pose(0.5, 1.0), pose(3.5, 1.0), 0.05);
  EXPECT_FALSE(StraightLinePlanner::first_blocked(path, test_map(false), 253).has_value());
  const auto blocked = StraightLinePlanner::first_blocked(path, test_map(true), 253);
  ASSERT_TRUE(blocked.has_value());
  EXPECT_NEAR(blocked->first, 2.0, 0.05);
}

TEST(StraightPure, OutsideMapIsBlocked)
{
  const auto path = StraightLinePlanner::straight_path(pose(1.0, 1.0), pose(5.0, 1.0), 0.05);
  EXPECT_TRUE(StraightLinePlanner::first_blocked(path, test_map(false), 253).has_value());
}

class StraightPluginTest : public ::testing::Test
{
protected:
  void SetUp() override
  {
    loader_ = std::make_unique<pluginlib::ClassLoader<easynav::PlannerMethodBase>>(
      "easynav_core", "easynav::PlannerMethodBase");
    planner_ = loader_->createSharedInstance("m3_4_ej2_straight_planner_cpp/StraightLinePlanner");
    node_ = std::make_shared<rclcpp_lifecycle::LifecycleNode>("test_straight_node");
    planner_->initialize(node_, "straight");
  }

  nav_msgs::msg::Path plan(bool wall)
  {
    easynav::NavState nav_state;
    nav_msgs::msg::Goals goals;
    goals.header.frame_id = "map";
    geometry_msgs::msg::PoseStamped g;
    g.header.frame_id = "map";
    g.pose = pose(3.5, 1.0);
    goals.goals.push_back(g);
    nav_msgs::msg::Odometry odom;
    odom.header.frame_id = "map";
    odom.pose.pose = pose(0.5, 1.0);
    nav_state.set("goals", goals);
    nav_state.set("robot_pose", odom);
    nav_state.set("map", test_map(wall));
    planner_->force_update(nav_state);
    return nav_state.get<nav_msgs::msg::Path>("path");
  }

  std::unique_ptr<pluginlib::ClassLoader<easynav::PlannerMethodBase>> loader_;
  std::shared_ptr<easynav::PlannerMethodBase> planner_;
  rclcpp_lifecycle::LifecycleNode::SharedPtr node_;
};

TEST_F(StraightPluginTest, FreeLineGivesPath)
{
  const auto path = plan(false);
  ASSERT_FALSE(path.poses.empty());
  EXPECT_NEAR(path.poses.back().pose.position.x, 3.5, 1e-6);
  EXPECT_EQ(path.header.frame_id, "map");
}

TEST_F(StraightPluginTest, WallGivesEmptyPath)
{
  EXPECT_TRUE(plan(true).poses.empty());
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  ::testing::InitGoogleTest(&argc, argv);
  const int result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
