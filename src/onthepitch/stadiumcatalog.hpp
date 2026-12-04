// Stadium catalogue: every folder under media/objects/stadiums/ that holds a
// stadium.object is a stadium. There is no fixed list and no limit: adding a
// folder (by hand, from Blender, or with tools/stadiumgen) adds a stadium.
// No SDL / OpenGL dependency; unit tested headless.

#ifndef _HPP_FOOTBALL_ONTHEPITCH_STADIUMCATALOG
#define _HPP_FOOTBALL_ONTHEPITCH_STADIUMCATALOG

#include <algorithm>
#include <cstddef>
#include <filesystem>
#include <fstream>
#include <random>
#include <string>
#include <system_error>
#include <vector>

namespace StadiumCatalog {

inline constexpr const char* kObjectFile = "stadium.object";
inline constexpr const char* kNameFile = "name.txt";
inline constexpr const char* kDefaultStadium = "test";  // the original stadium
inline constexpr const char* kRandom = "random";
inline constexpr std::size_t kMaxNameLength = 48;

struct Stadium {
  std::string id;    // folder name, e.g. "arena_azul"
  std::string name;  // shown in menus (name.txt, else the id)
  std::string
      objectPath;  // relative to the data root, e.g. media/objects/stadiums/x/stadium.object
};

// Folder names are restricted so a stadium id is always a safe path part.
inline bool IsValidId(const std::string& id) {
  if (id.empty() || id.size() > 64 || id[0] == '.')
    return false;
  return std::all_of(id.begin(), id.end(), [](char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' ||
           c == '-';
  });
}

// First line of name.txt, trimmed, without control characters, at most
// kMaxNameLength bytes (cut on a UTF-8 character boundary).
inline std::string ReadName(const std::filesystem::path& file, const std::string& fallback) {
  std::ifstream in(file, std::ios::binary);
  std::string line;
  if (!in || !std::getline(in, line))
    return fallback;
  std::string clean;
  for (char c : line) {
    if (static_cast<unsigned char>(c) >= 0x20 && c != 0x7f)
      clean += c;
  }
  const auto first = clean.find_first_not_of(' ');
  if (first == std::string::npos)
    return fallback;
  clean = clean.substr(first, clean.find_last_not_of(' ') - first + 1);
  if (clean.size() > kMaxNameLength) {
    std::size_t cut = kMaxNameLength;
    while (cut > 0 && (static_cast<unsigned char>(clean[cut]) & 0xC0) == 0x80)
      cut--;  // do not split a multi-byte character
    clean = clean.substr(0, cut);
  }
  return clean;
}

// All stadiums under dataRoot/stadiumsDir, sorted by name (the default
// stadium first). Folders without a stadium.object, or with an unsafe name,
// are ignored. Errors reading the folder give an empty list.
inline std::vector<Stadium> List(const std::string& dataRoot,
                                 const std::string& stadiumsDir = "media/objects/stadiums") {
  std::vector<Stadium> result;
  std::error_code ec;
  const std::filesystem::path base = std::filesystem::path(dataRoot) / stadiumsDir;
  for (std::filesystem::directory_iterator it(base, ec), end; !ec && it != end; it.increment(ec)) {
    if (!it->is_directory(ec))
      continue;
    const std::string id = it->path().filename().string();
    if (!IsValidId(id) || !std::filesystem::is_regular_file(it->path() / kObjectFile, ec))
      continue;
    Stadium stadium;
    stadium.id = id;
    stadium.name = ReadName(it->path() / kNameFile, id);
    stadium.objectPath = stadiumsDir + "/" + id + "/" + kObjectFile;
    result.push_back(stadium);
  }
  std::sort(result.begin(), result.end(), [](const Stadium& a, const Stadium& b) {
    const bool aDefault = a.id == kDefaultStadium;
    const bool bDefault = b.id == kDefaultStadium;
    if (aDefault != bDefault)
      return aDefault;
    return a.name != b.name ? a.name < b.name : a.id < b.id;
  });
  return result;
}

// The stadium for a match: the requested id if it exists; "random" picks one
// (roll in [0, 1)); anything else, or a missing stadium, falls back to the
// default stadium, then to the first one found. nullptr if there are none.
inline const Stadium* Choose(const std::vector<Stadium>& stadiums, const std::string& requested,
                             double roll) {
  if (stadiums.empty())
    return nullptr;
  if (requested == kRandom) {
    const std::size_t index = std::min(
        stadiums.size() - 1, static_cast<std::size_t>(std::max(0.0, roll) * stadiums.size()));
    return &stadiums[index];
  }
  for (const auto& candidates : {requested, std::string(kDefaultStadium)}) {
    for (const auto& stadium : stadiums) {
      if (stadium.id == candidates)
        return &stadium;
    }
  }
  return &stadiums.front();
}

}  // namespace StadiumCatalog

#endif
