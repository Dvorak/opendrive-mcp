#include "json_utils.hpp"
#include "file_utils.hpp"

#include "OpenDriveMap.h"

#include <exception>
#include <iomanip>
#include <iostream>
#include <string>

int main(int argc, char** argv) {
  if (argc != 2) {
    std::cout << error_json("INVALID_FILE_PATH", "Usage: odr-list-roads <file_path>") << std::endl;
    return 2;
  }

  const std::string file_path = argv[1];
  if (!file_exists(file_path)) {
    std::cout << error_json("FILE_NOT_FOUND", "File not found: " + file_path) << std::endl;
    return 1;
  }

  try {
    const odr::OpenDriveMap map(file_path);
    const std::vector<odr::Road> roads = map.get_roads();

    std::cout << std::setprecision(17);
    std::cout << "{\"ok\":true,\"roads\":[";
    for (std::size_t index = 0; index < roads.size(); ++index) {
      const odr::Road& road = roads[index];
      if (index > 0) {
        std::cout << ",";
      }
      std::cout << "{\"road_id\":" << quoted(road.id)
                << ",\"name\":" << quoted(road.name)
                << ",\"length_m\":" << road.length
                << ",\"junction_id\":" << quoted(road.junction)
                << "}";
    }
    std::cout << "],\"warnings\":[],\"backend\":" << backend_json() << "}" << std::endl;
    return 0;
  } catch (const std::exception& exc) {
    std::cerr << exc.what() << std::endl;
    std::cout << error_json("PARSE_FAILED", exc.what()) << std::endl;
    return 1;
  }
}
