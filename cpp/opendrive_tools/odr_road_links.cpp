#include "file_utils.hpp"
#include "json_utils.hpp"

#include "OpenDriveMap.h"

#include <exception>
#include <iostream>
#include <string>

namespace {

const char* road_link_type(const odr::RoadLink::Type type) {
  switch (type) {
  case odr::RoadLink::Type::Road:
    return "road";
  case odr::RoadLink::Type::Junction:
    return "junction";
  case odr::RoadLink::Type::None:
    return nullptr;
  }
  return nullptr;
}

const char* contact_point(const odr::RoadLink::ContactPoint point) {
  switch (point) {
  case odr::RoadLink::ContactPoint::Start:
    return "start";
  case odr::RoadLink::ContactPoint::End:
    return "end";
  case odr::RoadLink::ContactPoint::None:
    return nullptr;
  }
  return nullptr;
}

void write_contact_point(const odr::RoadLink::ContactPoint point) {
  const char* value = contact_point(point);
  if (value == nullptr) {
    std::cout << "null";
  } else {
    std::cout << quoted(value);
  }
}

void write_road_link(const odr::RoadLink& link) {
  const char* type = road_link_type(link.type);
  if (type == nullptr) {
    std::cout << "null";
    return;
  }

  std::cout << "{\"element_type\":" << quoted(type)
            << ",\"element_id\":" << quoted(link.id)
            << ",\"contact_point\":";
  write_contact_point(link.contact_point);
  std::cout << "}";
}

void write_road_links(const odr::Road& road) {
  std::cout << "{\"road_id\":" << quoted(road.id) << ",\"predecessor\":";
  write_road_link(road.predecessor);
  std::cout << ",\"successor\":";
  write_road_link(road.successor);
  std::cout << ",\"neighbors\":[";

  for (std::size_t index = 0; index < road.neighbors.size(); ++index) {
    if (index > 0) {
      std::cout << ",";
    }
    const odr::RoadNeighbor& neighbor = road.neighbors[index];
    std::cout << "{\"road_id\":" << quoted(neighbor.id)
              << ",\"side\":" << quoted(neighbor.side)
              << ",\"direction\":" << quoted(neighbor.direction) << "}";
  }
  std::cout << "]}";
}

} // namespace

int main(int argc, char** argv) {
  if (argc != 2 && argc != 3) {
    std::cout << error_json("INVALID_FILE_PATH", "Usage: odr-road-links <file_path> [road_id]")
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
      write_road_links(road);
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
