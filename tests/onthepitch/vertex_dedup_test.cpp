// Unit tests for the body mesh vertex deduplication (player/humanoid/vertexdedup.hpp).

#include <random>
#include <vector>

#include <gtest/gtest.h>

#include "onthepitch/player/humanoid/vertexdedup.hpp"

namespace {

// The rule the game used before: a vertex is a repeat when position and texcoord are equal.
std::vector<int> Quadratic(const std::vector<VertexDeduplicator::Key>& keys) {
  std::vector<VertexDeduplicator::Key> unique;
  std::vector<int> out;
  for (const auto& k : keys) {
    int index = -1;
    for (size_t i = 0; i < unique.size() && index < 0; i++) {
      bool same = true;
      for (int c = 0; c < 6; c++)
        same = same && unique[i][c] == k[c];
      if (same)
        index = static_cast<int>(i);
    }
    if (index < 0) {
      unique.push_back(k);
      index = static_cast<int>(unique.size()) - 1;
    }
    out.push_back(index);
  }
  return out;
}

}  // namespace

TEST(VertexDedup, SameAnswerAsTheOldSearch) {
  std::mt19937 rng(7);
  std::uniform_int_distribution<int> pick(0, 40);
  std::vector<VertexDeduplicator::Key> keys;
  for (int i = 0; i < 3000; i++) {  // few distinct values: many repeats
    const float a = pick(rng) * 0.25f, b = pick(rng) * 0.5f, u = (pick(rng) % 3) * 0.5f;
    keys.push_back({a, b, 1.0f, u, 0.5f, 0.0f});
  }
  VertexDeduplicator dedup;
  std::vector<int> fast;
  for (const auto& k : keys)
    fast.push_back(dedup.Insert(k));
  EXPECT_EQ(fast, Quadratic(keys));
}

TEST(VertexDedup, TexcoordSeamsKeepTheirOwnVertex) {
  VertexDeduplicator dedup;
  EXPECT_EQ(dedup.Insert({1, 2, 3, 0.0f, 0.5f, 0}), 0);
  EXPECT_EQ(dedup.Insert({1, 2, 3, 1.0f, 0.5f, 0}), 1);  // same place, other side of a seam
  EXPECT_EQ(dedup.Insert({1, 2, 3, 0.0f, 0.5f, 0}), 0);
  EXPECT_EQ(dedup.UniqueCount(), 2);
}

TEST(VertexDedup, NegativeZeroIsZero) {
  VertexDeduplicator dedup;
  EXPECT_EQ(dedup.Insert({0.0f, 1, 2, 0, 0, 0}), 0);
  EXPECT_EQ(dedup.Insert({-0.0f, 1, 2, 0, -0.0f, 0}), 0);
}

TEST(VertexDedup, ScalesToDetailedBodies) {
  VertexDeduplicator dedup;
  for (int i = 0; i < 300000; i++)  // 100k triangles, every vertex used twice
    dedup.Insert({static_cast<float>(i % 150000), 0.5f, 1, 0, 0, 0});
  EXPECT_EQ(dedup.UniqueCount(), 150000);
}
