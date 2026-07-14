#include "file_utils.hpp"
#include "json_utils.hpp"

#include "OpenDriveMap.h"

#include <exception>
#include <iostream>
#include <string>

namespace {

const char* contact_point(const odr::JunctionConnection::ContactPoint point) {
  switch (point) {
  case odr::JunctionConnection::ContactPoint::Start:
    return "start";
  case odr::JunctionConnection::ContactPoint::End:
    return "end";
  case odr::JunctionConnection::ContactPoint::None:
    return nullptr;
  }
  return nullptr;
}

void write_contact_point(const odr::JunctionConnection::ContactPoint point) {
  const char* value = contact_point(point);
  if (value == nullptr) {
    std::cout << "null";
  } else {
    std::cout << quoted(value);
  }
}

void write_connection(const odr::JunctionConnection& connection) {
  std::cout << "{\"connection_id\":" << quoted(connection.id)
            << ",\"incoming_road_id\":" << quoted(connection.incoming_road)
            << ",\"connecting_road_id\":" << quoted(connection.connecting_road)
            << ",\"contact_point\":";
  write_contact_point(connection.contact_point);
  std::cout << ",\"lane_links\":[";

  std::size_t lane_link_index = 0;
  for (const odr::JunctionLaneLink& lane_link : connection.lane_links) {
    if (lane_link_index > 0) {
      std::cout << ",";
    }
    std::cout << "{\"from_lane_id\":" << lane_link.from
              << ",\"to_lane_id\":" << lane_link.to << "}";
    ++lane_link_index;
  }
  std::cout << "]}";
}

void write_junction(const odr::Junction& junction) {
  std::cout << "{\"junction_id\":" << quoted(junction.id)
            << ",\"name\":" << quoted(junction.name)
            << ",\"connection_count\":" << junction.id_to_connection.size()
            << ",\"connections\":[";

  std::size_t connection_index = 0;
  for (const auto& id_connection : junction.id_to_connection) {
    if (connection_index > 0) {
      std::cout << ",";
    }
    write_connection(id_connection.second);
    ++connection_index;
  }

  std::cout << "],\"priorities\":[";
  std::size_t priority_index = 0;
  for (const odr::JunctionPriority& priority : junction.priorities) {
    if (priority_index > 0) {
      std::cout << ",";
    }
    std::cout << "{\"high_road_id\":" << quoted(priority.high)
              << ",\"low_road_id\":" << quoted(priority.low) << "}";
    ++priority_index;
  }

  std::cout << "],\"controllers\":[";
  std::size_t controller_index = 0;
  for (const auto& id_controller : junction.id_to_controller) {
    if (controller_index > 0) {
      std::cout << ",";
    }
    const odr::JunctionController& controller = id_controller.second;
    std::cout << "{\"controller_id\":" << quoted(controller.id)
              << ",\"type\":" << quoted(controller.type)
              << ",\"sequence\":" << controller.sequence << "}";
    ++controller_index;
  }
  std::cout << "]}";
}

} // namespace

int main(int argc, char** argv) {
  if (argc != 2 && argc != 3) {
    std::cout << error_json(
                     "INVALID_FILE_PATH",
                     "Usage: odr-junction-summary <file_path> [junction_id]")
              << std::endl;
    return 2;
  }

  const std::string file_path = argv[1];
  const bool has_junction_id = argc == 3;
  const std::string requested_junction_id = has_junction_id ? argv[2] : "";
  if (!file_exists(file_path)) {
    std::cout << error_json("FILE_NOT_FOUND", "File not found: " + file_path) << std::endl;
    return 1;
  }

  try {
    const odr::OpenDriveMap map(file_path);
    if (has_junction_id &&
        map.id_to_junction.find(requested_junction_id) == map.id_to_junction.end()) {
      std::cout << error_json(
                       "JUNCTION_NOT_FOUND",
                       "Junction id " + requested_junction_id + " was not found.")
                << std::endl;
      return 1;
    }

    std::cout << "{\"ok\":true,\"file_path\":" << quoted(file_path)
              << ",\"junction_id\":";
    if (has_junction_id) {
      std::cout << quoted(requested_junction_id);
    } else {
      std::cout << "null";
    }
    std::cout << ",\"junctions\":[";

    std::size_t output_index = 0;
    for (const auto& id_junction : map.id_to_junction) {
      const odr::Junction& junction = id_junction.second;
      if (has_junction_id && junction.id != requested_junction_id) {
        continue;
      }
      if (output_index > 0) {
        std::cout << ",";
      }
      write_junction(junction);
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
