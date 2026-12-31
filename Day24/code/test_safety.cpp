#include <gtest/gtest.h>

#include "robot_utils/safety.hpp"

TEST(StopDistance, ZeroSpeed) {
    EXPECT_DOUBLE_EQ(computeStopDistance(0.0), 0.0);
}

TEST(StopDistance, IncreasesWithSpeed) {
    EXPECT_GT(computeStopDistance(2.0), computeStopDistance(1.0));
}

TEST(StopDistance, AtOneMeterPerSecond) {
    EXPECT_NEAR(computeStopDistance(1.0), 1.0 / 3.0, 1e-6);
}

TEST(StopDistance, AtTwoMetersPerSecond) {
    EXPECT_NEAR(computeStopDistance(2.0), 4.0 / 3.0, 1e-6);
}
