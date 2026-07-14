#include "file_utils.hpp"
#include "json_utils.hpp"

#include "Geometries/Arc.h"
#include "Geometries/Line.h"
#include "Geometries/ParamPoly3.h"
#include "Geometries/RoadGeometry.h"
#include "Geometries/Spiral.h"
#include "OpenDriveMap.h"

#include <exception>
#include <iostream>
#include <string>
#include <vector>

namespace {

void write_geometry(const odr::RoadGeometry& geometry) {
  std::cout << "{\"type\":";

  if (dynamic_cast<const odr::Line*>(&geometry) != nullptr) {
    std::cout << quoted("line");
  } else if (const auto* arc = dynamic_cast<const odr::Arc*>(&geometry)) {
    std::cout << quoted("arc");
    std::cout << ",\"curvature\":" << arc->curvature;
  } else if (const auto* spiral = dynamic_cast<const odr::Spiral*>(&geometry)) {
    std::cout << quoted("spiral");
    std::cout << ",\"curv_start\":" << spiral->curv_start
              << ",\"curv_end\":" << spiral->curv_end;
  } else if (dynamic_cast<const odr::ParamPoly3*>(&geometry) != nullptr) {
    std::cout << quoted("param_poly3");
  } else {
    std::cout << quoted("unknown");
  }

  std::cout << ",\"s0\":" << geometry.s0
            << ",\"length_m\":" << geometry.length
            << ",\"x0\":" << geometry.x0
            << ",\"y0\":" << geometry.y0
            << ",\"hdg_rad\":" << geometry.hdg0
            << "}";
}

void write_road_geometry_summary(const odr::Road& road) {
  std::cout << "{\"road_id\":" << quoted(road.id)
            << ",\"name\":" << quoted(road.name)
            << ",\"length_m\":" << road.length
            << ",\"junction_id\":" << quoted(road.junction)
            << ",\"geometry_count\":" << road.ref_line.s0_to_geometry.size()
            << ",\"geometries\":[";

  std::size_t index = 0;
  for (const auto& s0_geometry : road.ref_line.s0_to_geometry) {
    if (index > 0) {
      std::cout << ",";
    }
    write_geometry(*s0_geometry.second);
    ++index;
  }
  std::cout << "]}";
}

} // namespace

int main(int argc, char** argv) {
  if (argc != 2 && argc != 3) {
    std::cout << error_json(
                     "INVALID_FILE_PATH",
                     "Usage: odr-road-geometry-summary <file_path> [road_id]")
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
    const std::vector<odr::Road> roads = map.get_roads();

    if (has_road_id) {
      bool found = false;
      for (const odr::Road& road : roads) {
        if (road.id == requested_road_id) {
          found = true;
          break;
        }
      }
      if (!found) {
        std::cout << error_json("ROAD_NOT_FOUND", "Road id " + requested_road_id + " was not found.")
                  << std::endl;
        return 1;
      }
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
    for (const odr::Road& road : roads) {
      if (has_road_id && road.id != requested_road_id) {
        continue;
      }
      if (output_index > 0) {
        std::cout << ",";
      }
      write_road_geometry_summary(road);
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
