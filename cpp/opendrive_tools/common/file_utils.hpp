#pragma once

#include <filesystem>
#include <string>

inline bool file_exists(const std::string& file_path) {
  return std::filesystem::is_regular_file(std::filesystem::path(file_path));
}
