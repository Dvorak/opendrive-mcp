#include "file_utils.hpp"
#include "json_utils.hpp"

#include "OpenDriveMap.h"

#include <exception>
#include <iostream>
#include <stdexcept>
#include <string>

double parse_double(const std::string& value, const std::string& name) {
  try {
    std::size_t consumed = 0;
    const double parsed = std::stod(value, &consumed);
    if (consumed != value.size()) {
      throw std::invalid_argument("trailing characters");
    }
    return parsed;
  } catch (const std::exception&) {
    throw std::invalid_argument("Invalid numeric value for " + name + ": " + value);
  }
}

int main(int argc, char** argv) {
  if (argc != 6) {
    std::cout << error_json("INVALID_FILE_PATH", "Usage: odr-get-xyz <file_path> <road_id> <s> <t> <h>") << std::endl;
    return 2;
  }

  const std::string file_path = argv[1];
  const std::string road_id = argv[2];
  if (!file_exists(file_path)) {
    std::cout << error_json("FILE_NOT_FOUND", "File not found: " + file_path) << std::endl;
    return 1;
  }

  try {
    const double s = parse_double(argv[3], "s");
    const double t = parse_double(argv[4], "t");
    const double h = parse_double(argv[5], "h");

    const odr::OpenDriveMap map(file_path);
    if (map.id_to_road.find(road_id) == map.id_to_road.end()) {
      std::cout << error_json("ROAD_NOT_FOUND", "Road id " + road_id + " was not found.") << std::endl;
      return 1;
    }

    const odr::Road road = map.get_road(road_id);
    if (s < 0.0 || s > road.length) {
      std::cout << error_json("INVALID_S_RANGE", "s is outside road length for road id " + road_id + ".") << std::endl;
      return 1;
    }

    const odr::Vec3D xyz = road.get_xyz(s, t, h);
    std::cout << "{\"ok\":true,"
              << "\"road_id\":" << quoted(road_id) << ","
              << "\"s\":" << s << ","
              << "\"t\":" << t << ","
              << "\"h\":" << h << ","
              << "\"x\":" << xyz[0] << ","
              << "\"y\":" << xyz[1] << ","
              << "\"z\":" << xyz[2] << ","
              << "\"warnings\":[],"
              << "\"backend\":" << backend_json()
              << "}" << std::endl;
    return 0;
  } catch (const std::invalid_argument& exc) {
    std::cerr << exc.what() << std::endl;
    std::cout << error_json("INVALID_FILE_PATH", exc.what()) << std::endl;
    return 2;
  } catch (const std::exception& exc) {
    std::cerr << exc.what() << std::endl;
    std::cout << error_json("PARSE_FAILED", exc.what()) << std::endl;
    return 1;
  }
}
