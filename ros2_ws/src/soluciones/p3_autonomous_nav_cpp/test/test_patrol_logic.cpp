// Tests unitarios de la lógica de patrulla (mismos casos que la versión Python).

#include <gtest/gtest.h>

#include <stdexcept>

#include "p3_autonomous_nav_cpp/patrol_logic.hpp"

using p3_autonomous_nav_cpp::PatrolPlan;
using p3_autonomous_nav_cpp::Waypoint;
using FA = PatrolPlan::FailureAction;

static const Waypoint A{"a", 0.0, 0.0, 0.0};
static const Waypoint B{"b", 1.0, 0.0, 0.0};

TEST(PatrolPlan, EmptyPlanIsRejected)
{
  EXPECT_THROW(PatrolPlan({}), std::invalid_argument);
}

TEST(PatrolPlan, LapsAndFinish)
{
  PatrolPlan plan({A, B}, 2);
  for (const char * expected : {"a", "b", "a"}) {
    EXPECT_EQ(plan.current().name, expected);
    plan.on_success();
    EXPECT_FALSE(plan.finished());
  }
  plan.on_success();
  EXPECT_TRUE(plan.finished());
  EXPECT_EQ(plan.laps_completed(), 2);
}

TEST(PatrolPlan, EndlessPatrol)
{
  PatrolPlan plan({A}, 0);
  for (int i = 0; i < 10; ++i) {
    plan.on_success();
  }
  EXPECT_FALSE(plan.finished());
  EXPECT_EQ(plan.laps_completed(), 10);
}

TEST(PatrolPlan, RetryThenSkip)
{
  PatrolPlan plan({A, B}, 0, 1);
  EXPECT_EQ(plan.on_failure(), FA::Retry);
  EXPECT_EQ(plan.current().name, "a");
  EXPECT_EQ(plan.on_failure(), FA::Skip);
  EXPECT_EQ(plan.current().name, "b");
  EXPECT_EQ(plan.skipped(), 1);
  EXPECT_EQ(plan.on_failure(), FA::Retry);
}
