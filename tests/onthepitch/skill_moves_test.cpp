// Unit tests for skill moves (onthepitch/skillmoves.hpp): the chapéu's arc is
// solved against the game's own ball physics (ballphysics.cpp).

#include <vector>

#include <gtest/gtest.h>

#include "onthepitch/ballphysics.hpp"
#include "onthepitch/skillmoves.hpp"

using namespace SkillMoves;

namespace {

// The match ball's settings (ball.cpp) and its 10 ms prediction step.
BallPhysicsConfig MatchBall() {
  BallPhysicsConfig config;
  config.drag = 0.015f;
  return config;
}

std::vector<blunted::Vector3> Simulate(float horizontal, float vertical,
                                       const BallPhysicsConfig& config, int steps = 300) {
  BallPhysicsState state{blunted::Vector3(0, 0, config.ballRadius),
                         blunted::Vector3(horizontal, 0, vertical)};
  std::vector<blunted::Vector3> path{state.position};
  for (int i = 0; i < steps; i++) {
    ApplyBallMotionForces(state, config, 0.01f);
    state.position += state.momentum * 0.01f;
    path.push_back(state.position);
  }
  return path;
}

void Solve(float distance, float apex, const BallPhysicsConfig& config, float& h, float& v) {
  BallisticLaunch(distance, apex, config.ballRadius, config.gravity, h, v);
  auto measure = [&](float hh, float vv, float& gotApex, float& gotDistance) {
    const auto path = Simulate(hh, vv, config);
    MeasureArc([&](int t_ms) { return path[std::min<size_t>(t_ms / 10, path.size() - 1)]; },
               config.ballRadius, 2990, gotApex, gotDistance);
  };
  SolveLaunch(distance, apex, measure, h, v);
}

}  // namespace

TEST(Chapeu, LaunchClearsAHeadAndLandsOnTheSpot) {
  const BallPhysicsConfig config = MatchBall();
  float h = 0, v = 0;
  Solve(kFlickDistance, kFlickApex, config, h, v);
  const auto path = Simulate(h, v, config);
  float apex = 0, distance = 0;
  MeasureArc([&](int t) { return path[t / 10]; }, config.ballRadius, 2990, apex, distance);
  EXPECT_NEAR(apex, kFlickApex, 0.05f);
  EXPECT_NEAR(distance, kFlickDistance, 0.08f);
  // Over the head of a 1.85 m defender standing 1.5 m in front.
  for (const auto& p : path) {
    if (p.coords[0] > 1.3f && p.coords[0] < 1.7f) {
      EXPECT_GT(p.coords[2], 1.95f);
    }
  }
}

TEST(Chapeu, SolverAbsorbsWindAndAWetPitch) {
  BallPhysicsConfig config = MatchBall();
  config.wind = blunted::Vector3(-3.0f, 0, 0);  // headwind
  config.wetness = 1.0f;
  float h = 0, v = 0;
  Solve(5.0f, 2.4f, config, h, v);
  const auto path = Simulate(h, v, config);
  float apex = 0, distance = 0;
  MeasureArc([&](int t) { return path[t / 10]; }, config.ballRadius, 2990, apex, distance);
  EXPECT_NEAR(apex, 2.4f, 0.06f);
  EXPECT_NEAR(distance, 5.0f, 0.1f);
}

TEST(Chapeu, TheBallIsCatchableByARunningPlayer) {
  // A dribbler at ~5.5 m/s must get to the landing spot no later than the
  // ball: the flight takes long enough to run round the defender.
  const BallPhysicsConfig config = MatchBall();
  float h = 0, v = 0;
  Solve(kFlickDistance, kFlickApex, config, h, v);
  const auto path = Simulate(h, v, config);
  int landing_ms = 0;
  for (size_t i = 20; i < path.size(); i++) {
    if (path[i].coords[2] <= config.ballRadius + 0.02f) {
      landing_ms = static_cast<int>(i) * 10;
      break;
    }
  }
  EXPECT_GT(landing_ms, 1000);  // over a second in the air
  EXPECT_LT(kFlickDistance / 5.5f * 1000.0f, landing_ms + 200);
}

TEST(Chapeu, SkilledPlayersAreMoreAccurate) {
  // Worst rolls: a skilled player still lands near the ideal arc.
  const FlickPlan good = PlanFlick(0.9f, 1.0f, 0.0f, 1.0f);
  const FlickPlan poor = PlanFlick(0.3f, 1.0f, 0.0f, 1.0f);
  EXPECT_LT(std::fabs(good.distance - kFlickDistance), std::fabs(poor.distance - kFlickDistance));
  EXPECT_LT(std::fabs(good.apex - kFlickApex), std::fabs(poor.apex - kFlickApex));
  EXPECT_LT(std::fabs(good.angle), std::fabs(poor.angle));
  const FlickPlan perfect = PlanFlick(1.0f, 0.9f, 0.1f, 0.8f);
  EXPECT_FLOAT_EQ(perfect.distance, kFlickDistance);
  EXPECT_FLOAT_EQ(perfect.apex, kFlickApex);
  EXPECT_FLOAT_EQ(perfect.angle, 0.0f);
}

TEST(Chapeu, PlansStayWithinPlayableLimits) {
  for (float roll : {0.0f, 0.5f, 0.999f}) {
    const FlickPlan plan = PlanFlick(0.0f, roll, roll, roll);
    EXPECT_GE(plan.distance, 2.5f);
    EXPECT_LE(plan.distance, 7.0f);
    EXPECT_GE(plan.apex, 1.8f);
    EXPECT_LE(plan.apex, 3.2f);
  }
  EXPECT_GT(FlickSkill(0.9f, 0.9f, 0.9f), FlickSkill(0.4f, 0.4f, 0.4f));
}
