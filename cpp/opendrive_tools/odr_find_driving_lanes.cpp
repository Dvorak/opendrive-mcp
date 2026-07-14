#include "file_utils.hpp"
#include "json_utils.hpp"

#include "OpenDriveMap.h"

#include <exception>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <string>
#include <vector>

namespace {

struct DrivingLane {
  std::string road_id;
  std::string road_name;
  std::string junction_id;
  double lane_section_s0;
  double lane_section_s_end;
  int lane_id;
};

void write_junction_id(const std::string& junction_id) {
  if (junction_id.empty() || junction_id == "-1") {
    std::cout << "null";
  } else {
    std::cout << quoted(junction_id);
  }
}

} // namespace

int main(int argc, char** argv) {
  if (argc != 2 && argc != 3) {
    std::cout << error_json(
                     "INVALID_FILE_PATH",
                     "Usage: odr-find-driving-lanes <file_path> [road_id]")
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

    std::vector<DrivingLane> lanes;
    for (const auto& id_road : map.id_to_road) {
      const odr::Road& road = id_road.second;
      if (has_road_id && road.id != requested_road_id) {
        continue;
      }
      for (auto section_iter = road.s_to_lanesection.begin();
           section_iter != road.s_to_lanesection.end(); ++section_iter) {
        const auto next_section = std::next(section_iter);
        const double section_end =
            next_section == road.s_to_lanesection.end() ? road.length : next_section->first;
        for (const auto& id_lane : section_iter->second.id_to_lane) {
          const odr::Lane& lane = id_lane.second;
          if (lane.type == "driving") {
            lanes.push_back({road.id, road.name, road.junction, section_iter->first,
                             section_end, lane.id});
          }
        }
      }
    }

    std::cout << std::setprecision(17);
    std::cout << "{\"ok\":true,\"file_path\":" << quoted(file_path) << ",\"road_id\":";
    if (has_road_id) {
      std::cout << quoted(requested_road_id);
    } else {
      std::cout << "null";
    }
    std::cout << ",\"lane_count\":" << lanes.size() << ",\"lanes\":[";
    for (std::size_t index = 0; index < lanes.size(); ++index) {
      if (index > 0) {
        std::cout << ",";
      }
      const DrivingLane& lane = lanes[index];
      std::cout << "{\"road_id\":" << quoted(lane.road_id)
                << ",\"road_name\":" << quoted(lane.road_name)
                << ",\"junction_id\":";
      write_junction_id(lane.junction_id);
      std::cout << ",\"lane_section_s0\":" << lane.lane_section_s0
                << ",\"lane_section_s_end\":" << lane.lane_section_s_end
                << ",\"lane_id\":" << lane.lane_id
                << ",\"lane_type\":\"driving\""
                << ",\"side\":" << quoted(lane.lane_id > 0 ? "left" : "right")
                << ",\"length_m\":" << (lane.lane_section_s_end - lane.lane_section_s0)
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
