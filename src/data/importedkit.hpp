#pragma once

#include <filesystem>
#include <fstream>
#include <string>

namespace importedkit {

inline std::filesystem::path Slot(int team, int number) {
  return std::filesystem::path("custom_kits") / std::to_string(team) / std::to_string(number);
}

inline std::string Find(int team, int number) {
  const auto slot = Slot(team, number);
  std::ifstream marker(slot / "current");
  std::string revision;
  if (!std::getline(marker, revision) || revision.empty() || revision.size() > 30 ||
      revision.find_first_not_of("0123456789") != std::string::npos)
    return {};
  const auto texture = slot / ("custom-" + std::to_string(team) + "-" + std::to_string(number) +
                               "-" + revision + ".png");
  std::error_code error;
  return std::filesystem::is_regular_file(texture, error) ? texture.generic_string() : "";
}

}  // namespace importedkit
