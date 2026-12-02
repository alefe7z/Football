// Finds repeated vertices of the player body mesh in linear time.
//
// HumanoidBase::PrepareFullbodyModel shares vertices that have the same
// position and texture coordinate. It used to compare every vertex with every
// vertex kept so far (quadratic: fine for the 747-triangle body, minutes for a
// detailed one, for each of the 25 people on the pitch). This keeps the same
// rule (exact float equality, so -0.0 equals 0.0) with a hash table.
// No engine dependency; unit tested headless.

#ifndef _HPP_FOOTBALL_HUMANOID_VERTEXDEDUP
#define _HPP_FOOTBALL_HUMANOID_VERTEXDEDUP

#include <array>
#include <cstdint>
#include <cstring>
#include <unordered_map>

class VertexDeduplicator {
public:
  using Key = std::array<float, 6>;  // position x, y, z and texture coordinate u, v, w

  // Index of this vertex among the unique ones: an earlier one if it is a
  // repeat, else the next free index.
  int Insert(const Key& key) {
    Bits bits;
    for (int i = 0; i < 6; i++) {
      const float f = key[i] + 0.0f;  // -0.0 becomes +0.0, like operator== sees them
      std::memcpy(&bits[i], &f, sizeof(float));
    }
    const auto found = indices.find(bits);
    if (found != indices.end())
      return found->second;
    const int index = static_cast<int>(indices.size());
    indices.emplace(bits, index);
    return index;
  }

  int UniqueCount() const { return static_cast<int>(indices.size()); }

private:
  using Bits = std::array<std::uint32_t, 6>;
  struct Hash {
    std::size_t operator()(const Bits& b) const {
      std::uint64_t h = 1469598103934665603ull;  // FNV-1a
      for (std::uint32_t v : b) {
        h ^= v;
        h *= 1099511628211ull;
      }
      return static_cast<std::size_t>(h);
    }
  };
  std::unordered_map<Bits, int, Hash> indices;
};

#endif
