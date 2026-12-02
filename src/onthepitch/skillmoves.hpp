// Skill moves on the ball. No SDL / OpenGL dependency; unit tested headless.
//
// Chapéu / lençol (flick over the opponent): the dribbler lifts the ball over
// the defender in front and runs round him to collect it. The ball has to
// peak above head height and come down a few metres ahead, at a distance the
// dribbler can reach before the defender turns.

#ifndef _HPP_FOOTBALL_ONTHEPITCH_SKILLMOVES
#define _HPP_FOOTBALL_ONTHEPITCH_SKILLMOVES

#include <algorithm>
#include <cmath>

namespace SkillMoves {

struct FlickPlan {
  float distance = 0.0f;  // metres from the touch to where the ball first lands
  float apex = 0.0f;      // highest point of the ball, metres
  float angle = 0.0f;     // radians off the intended direction (+ = left)
};

inline constexpr float kFlickDistance = 4.6f;  // over a defender 1-2 m away
inline constexpr float kFlickApex = 2.5f;      // clears a 1.85 m player 1.5 m away

// How well a player executes the chapéu (0..1): touch and ball control.
inline float FlickSkill(float dribble, float ballControl, float agility) {
  return std::clamp(dribble * 0.45f + ballControl * 0.4f + agility * 0.15f, 0.0f, 1.0f);
}

// The flick a player of this skill actually produces. The rolls are uniform
// random numbers in [0, 1); a skilled player lands the ball close to the
// ideal spot, a clumsy one over- or under-hits it and pulls it off line.
inline FlickPlan PlanFlick(float skill, float rollDistance, float rollApex, float rollAngle) {
  const float error = 1.0f - std::clamp(skill, 0.0f, 1.0f);
  FlickPlan plan;
  plan.distance = kFlickDistance + (rollDistance - 0.5f) * 3.2f * error;
  plan.apex = kFlickApex + (rollApex - 0.5f) * 1.0f * error;
  plan.angle = (rollAngle - 0.5f) * 0.5f * error;  // up to about +-7 degrees
  plan.distance = std::clamp(plan.distance, 2.5f, 7.0f);
  plan.apex = std::clamp(plan.apex, 1.8f, 3.2f);
  return plan;
}

// First guess for the launch (horizontal and vertical speed, m/s) from a
// drag-free ballistic arc starting and ending at ball height.
inline void BallisticLaunch(float distance, float apex, float ballRadius, float gravity,
                            float& horizontal, float& vertical) {
  const float g = std::fabs(gravity);
  const float rise = std::max(0.1f, apex - ballRadius);
  vertical = std::sqrt(2.0f * g * rise);
  const float flight = 2.0f * vertical / g;
  horizontal = distance / flight;
}

// Corrects a launch against real physics. measure(h, v, apexOut, distanceOut)
// must report the apex and first landing distance the ball would have if
// struck with those speeds (the game asks its ball prediction, the tests a
// physics simulation). A few multiplicative corrections absorb drag and
// spin; the result is within a few centimetres after three rounds.
template <typename Measure>
void SolveLaunch(float distance, float apex, Measure measure, float& horizontal, float& vertical,
                 int rounds = 6) {
  for (int i = 0; i < rounds; i++) {
    float gotApex = 0.0f;
    float gotDistance = 0.0f;
    measure(horizontal, vertical, gotApex, gotDistance);
    if (gotApex > 0.05f)
      vertical *= std::sqrt(std::clamp(apex / gotApex, 0.5f, 2.0f));
    if (gotDistance > 0.05f)
      horizontal *= std::clamp(distance / gotDistance, 0.5f, 2.0f);
  }
}

// Apex and first landing distance of a ball trajectory, from a function
// predict(t_ms) returning the position (coords[3]) t_ms after the touch.
template <typename Predict>
void MeasureArc(Predict predict, float ballRadius, int maxTime_ms, float& apex, float& distance) {
  const auto start = predict(0);
  apex = start.coords[2];
  distance = 0.0f;
  bool falling = false;
  float previousZ = start.coords[2];
  for (int t = 10; t <= maxTime_ms; t += 10) {
    const auto p = predict(t);
    apex = std::max(apex, static_cast<float>(p.coords[2]));
    if (p.coords[2] < previousZ)
      falling = true;
    if (falling && p.coords[2] <= ballRadius + 0.02f) {
      const float dx = p.coords[0] - start.coords[0];
      const float dy = p.coords[1] - start.coords[1];
      distance = std::sqrt(dx * dx + dy * dy);
      return;
    }
    previousZ = p.coords[2];
  }
}

}  // namespace SkillMoves

#endif
