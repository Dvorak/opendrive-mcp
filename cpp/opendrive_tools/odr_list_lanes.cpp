#include "json_utils.hpp"
#include "file_utils.hpp"

#include "OpenDriveMap.h"

#include <exception>
#include <iostream>
#include <map>
#include <string>

std::string lane_side(const int lane_id) {
  if (lane_id < 0) {
    return "right";
  }
  if (lane_id > 0) {
    return "left";
  }
  return "center";
}

int main(int argc, char** argv) {
  if (argc != 3) {
    std::cout << error_json("INVALID_FILE_PATH", "Usage: odr-list-lanes <file_path> <road_id>") << std::endl;
    return 2;
  }

  const std::string file_path = argv[1];
  const std::string road_id = argv[2];
  if (!file_exists(file_path)) {
    std::cout << error_json("FILE_NOT_FOUND", "File not found: " + file_path) << std::endl;
    return 1;
  }

  try {
    const odr::OpenDriveMap map(file_path);
    if (map.id_to_road.find(road_id) == map.id_to_road.end()) {
      std::cout << error_json("ROAD_NOT_FOUND", "Road id " + road_id + " was not found.") << std::endl;
      return 1;
    }

    const odr::Road road = map.get_road(road_id);
    std::map<int, odr::Lane> lanes_by_id;
    for (const odr::LaneSection& lane_section : road.get_lanesections()) {
      for (const odr::Lane& lane : lane_section.get_lanes()) {
        if (lane.id != 0 && lanes_by_id.find(lane.id) == lanes_by_id.end()) {
          lanes_by_id.emplace(lane.id, lane);
        }
      }
    }

    std::cout << "{\"ok\":true,\"road_id\":" << quoted(road_id) << ",\"lanes\":[";
    std::size_t index = 0;
    for (const auto& item : lanes_by_id) {
      const odr::Lane& lane = item.second;
      if (index > 0) {
        std::cout << ",";
      }
      std::cout << "{\"lane_id\":" << lane.id
                << ",\"type\":" << quoted(lane.type)
                << ",\"side\":" << quoted(lane_side(lane.id))
                << "}";
      ++index;
    }
    std::cout << "],\"warnings\":[],\"backend\":" << backend_json() << "}" << std::endl;
    return 0;
  } catch (const std::exception& exc) {
    std::cerr << exc.what() << std::endl;
    std::cout << error_json("PARSE_FAILED", exc.what()) << std::endl;
    return 1;
  }
}
