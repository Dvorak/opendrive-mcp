#include "file_utils.hpp"
#include "json_utils.hpp"

#include "OpenDriveMap.h"

#include <exception>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <string>

namespace {

const char* lane_side(const int lane_id) {
  if (lane_id < 0) {
    return "right";
  }
  if (lane_id > 0) {
    return "left";
  }
  return "center";
}

void write_optional_lane_id(const std::optional<int>& lane_id) {
  if (lane_id.has_value()) {
    std::cout << *lane_id;
  } else {
    std::cout << "null";
  }
}

void write_lane(const odr::Lane& lane) {
  std::cout << "{\"lane_id\":" << lane.id
            << ",\"type\":" << quoted(lane.type)
            << ",\"side\":" << quoted(lane_side(lane.id))
            << ",\"level\":" << (lane.level ? "true" : "false")
            << ",\"predecessor_lane_id\":";
  write_optional_lane_id(lane.predecessor);
  std::cout << ",\"successor_lane_id\":";
  write_optional_lane_id(lane.successor);
  std::cout << "}";
}

void write_road_lane_summary(const odr::Road& road) {
  std::cout << "{\"road_id\":" << quoted(road.id)
            << ",\"name\":" << quoted(road.name)
            << ",\"length_m\":" << road.length
            << ",\"lane_section_count\":" << road.s_to_lanesection.size()
            << ",\"lane_sections\":[";

  std::size_t section_index = 0;
  for (auto section_iter = road.s_to_lanesection.begin();
       section_iter != road.s_to_lanesection.end(); ++section_iter) {
    if (section_index > 0) {
      std::cout << ",";
    }
    const odr::LaneSection& section = section_iter->second;
    const auto next_section = std::next(section_iter);
    const double s_end =
        next_section == road.s_to_lanesection.end() ? road.length : next_section->first;
    std::size_t driving_lane_count = 0;
    for (const auto& id_lane : section.id_to_lane) {
      if (id_lane.second.type == "driving") {
        ++driving_lane_count;
      }
    }

    std::cout << "{\"s0\":" << section.s0
              << ",\"s_end\":" << s_end
              << ",\"length_m\":" << (s_end - section.s0)
              << ",\"lane_count\":" << section.id_to_lane.size()
              << ",\"driving_lane_count\":" << driving_lane_count
              << ",\"lanes\":[";

    std::size_t lane_index = 0;
    for (const auto& id_lane : section.id_to_lane) {
      if (lane_index > 0) {
        std::cout << ",";
      }
      write_lane(id_lane.second);
      ++lane_index;
    }
    std::cout << "]}";
    ++section_index;
  }
  std::cout << "]}";
}

} // namespace

int main(int argc, char** argv) {
  if (argc != 2 && argc != 3) {
    std::cout << error_json("INVALID_FILE_PATH", "Usage: odr-lane-summary <file_path> [road_id]")
              << std::endl;
    return 2;
  }

  const std::string file_path = argv[1];
  const bool has_road_id = argc == 3;
  const std::string requested_road_id = has_road_id ? argv[2] : "";
  if (!file_exists(file_path)) {
    std::cout << error_json("FILE_NOT_FOUND", "File not found: " + file_path) << std::endl;
    return 1;
  }

  try {
    const odr::OpenDriveMap map(file_path);
    if (has_road_id && map.id_to_road.find(requested_road_id) == map.id_to_road.end()) {
      std::cout << error_json(
                       "ROAD_NOT_FOUND", "Road id " + requested_road_id + " was not found.")
                << std::endl;
      return 1;
    }

    std::cout << std::setprecision(17);
    std::cout << "{\"ok\":true,\"file_path\":" << quoted(file_path)
              << ",\"road_id\":";
    if (has_road_id) {
      std::cout << quoted(requested_road_id);
    } else {
      std::cout << "null";
    }
    std::cout << ",\"roads\":[";

    std::size_t output_index = 0;
    for (const auto& id_road : map.id_to_road) {
      const odr::Road& road = id_road.second;
      if (has_road_id && road.id != requested_road_id) {
        continue;
      }
      if (output_index > 0) {
        std::cout << ",";
      }
      write_road_lane_summary(road);
      ++output_index;
    }

    std::cout << "],\"warnings\":[],\"backend\":" << backend_json() << "}" << std::endl;
    return 0;
  } catch (const std::exception& exc) {
    std::cerr << exc.what() << std::endl;
    std::cout << error_json("PARSE_FAILED", exc.what()) << std::endl;
    return 1;
  }
}
