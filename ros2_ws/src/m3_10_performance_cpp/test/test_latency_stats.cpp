// test_latency_stats.cpp — Pruebas unitarias de latency_stats.hpp (sin ROS en
// marcha). Mismos casos que test/test_latency_stats.py de la versión Python.

#include <gtest/gtest.h>

#include <cmath>
#include <vector>

#include "latency_stats.hpp"

using m3_10_performance_cpp::format_summary;
using m3_10_performance_cpp::percentile;
using m3_10_performance_cpp::summarize;

TEST(LatencyStats, PercentileNearestRank)
{
  // Con 1..100, el p99 por rango más cercano es 99 y no el máximo (100).
  std::vector<double> values;
  for (int v = 1; v <= 100; ++v) {
    values.push_back(v);
  }
  EXPECT_DOUBLE_EQ(percentile(values, 50), 50.0);
  EXPECT_DOUBLE_EQ(percentile(values, 95), 95.0);
  EXPECT_DOUBLE_EQ(percentile(values, 99), 99.0);
  EXPECT_DOUBLE_EQ(percentile(values, 100), 100.0);
}

TEST(LatencyStats, SummarizeUnsortedInput)
{
  const auto s = summarize({3.0, 1.0, 2.0, 10.0});
  EXPECT_EQ(s.n, 4u);
  EXPECT_DOUBLE_EQ(s.mean, 4.0);
  EXPECT_DOUBLE_EQ(s.p50, 2.0);
  EXPECT_DOUBLE_EQ(s.maximum, 10.0);
}

TEST(LatencyStats, SummarizeEmpty)
{
  const auto s = summarize({});
  EXPECT_EQ(s.n, 0u);
  EXPECT_TRUE(std::isnan(s.mean));
}

TEST(LatencyStats, FormatMatchesPython)
{
  EXPECT_EQ(
    format_summary(summarize({1.0, 2.0, 3.0, 4.0})),
    "n=4 media=2.500 p50=2.000 p95=4.000 p99=4.000 max=4.000 ms");
}
