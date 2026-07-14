#include "file_utils.hpp"
#include "json_utils.hpp"

#include "OpenDriveMap.h"

#include <algorithm>
#include <exception>
#include <iomanip>
#include <iostream>
#include <optional>
#include <set>
#include <string>
#include <tuple>
#include <vector>

namespace {

using EdgeKey = std::tuple<std::string, double, int, std::string, double, int>;

struct Endpoint {
  std::string road_id;
  double lanesection_s0;
  int lane_id;
  std::string lane_type;
};

struct ConnectivityEdge {
  Endpoint from;
  Endpoint to;
  std::string connection_type;
};

EdgeKey edge_key(const odr::LaneKey& from, const odr::LaneKey& to) {
  return {from.road_id, from.lanesection_s0, from.lane_id,
          to.road_id, to.lanesection_s0, to.lane_id};
}

std::set<EdgeKey> junction_edge_keys(const odr::OpenDriveMap& map) {
  std::set<EdgeKey> result;
  for (const auto& id_junction : map.id_to_junction) {
    const odr::Junction& junction = id_junction.second;
    for (const auto& id_connection : junction.id_to_connection) {
      const odr::JunctionConnection& connection = id_connection.second;
      const auto incoming_iter = map.id_to_road.find(connection.incoming_road);
      const auto connecting_iter = map.id_to_road.find(connection.connecting_road);
      if (incoming_iter == map.id_to_road.end() || connecting_iter == map.id_to_road.end()) {
        continue;
      }

      const odr::Road& incoming_road = incoming_iter->second;
      const odr::Road& connecting_road = connecting_iter->second;
      if (incoming_road.s_to_lanesection.empty() || connecting_road.s_to_lanesection.empty()) {
        continue;
      }

      const odr::LaneSection& incoming_section =
          incoming_road.successor.type == odr::RoadLink::Type::Junction &&
                  incoming_road.successor.id == junction.id
              ? incoming_road.s_to_lanesection.rbegin()->second
              : incoming_road.s_to_lanesection.begin()->second;
      const odr::LaneSection& connecting_section =
          connection.contact_point == odr::JunctionConnection::ContactPoint::Start
              ? connecting_road.s_to_lanesection.begin()->second
              : connecting_road.s_to_lanesection.rbegin()->second;

      for (const odr::JunctionLaneLink& lane_link : connection.lane_links) {
        if (lane_link.from == 0 || lane_link.to == 0) {
          continue;
        }
        result.emplace(incoming_road.id, incoming_section.s0, lane_link.from,
                       connecting_road.id, connecting_section.s0, lane_link.to);
      }
    }
  }
  return result;
}

std::optional<Endpoint> resolve_endpoint(const odr::OpenDriveMap& map,
                                         const odr::LaneKey& key) {
  const auto road_iter = map.id_to_road.find(key.road_id);
  if (road_iter == map.id_to_road.end()) {
    return std::nullopt;
  }
  const auto section_iter = road_iter->second.s_to_lanesection.find(key.lanesection_s0);
  if (section_iter == road_iter->second.s_to_lanesection.end()) {
    return std::nullopt;
  }
  const auto lane_iter = section_iter->second.id_to_lane.find(key.lane_id);
  if (lane_iter == section_iter->second.id_to_lane.end()) {
    return std::nullopt;
  }
  return Endpoint{key.road_id, key.lanesection_s0, key.lane_id, lane_iter->second.type};
}

void write_endpoint(const Endpoint& endpoint) {
  std::cout << "{\"road_id\":" << quoted(endpoint.road_id)
            << ",\"lane_section_s0\":" << endpoint.lanesection_s0
            << ",\"lane_id\":" << endpoint.lane_id
            << ",\"lane_type\":" << quoted(endpoint.lane_type) << "}";
}

} // namespace

int main(int argc, char** argv) {
  if (argc != 2 && argc != 3) {
    std::cout << error_json(
                     "INVALID_FILE_PATH",
                     "Usage: odr-lane-connectivity <file_path> [road_id]")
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

    const std::set<EdgeKey> junction_edges = junction_edge_keys(map);
    const odr::RoutingGraph routing_graph = map.get_routing_graph();
    std::vector<ConnectivityEdge> edges;
    edges.reserve(routing_graph.edges.size());
    for (const odr::RoutingGraphEdge& graph_edge : routing_graph.edges) {
      const std::optional<Endpoint> from = resolve_endpoint(map, graph_edge.from);
      const std::optional<Endpoint> to = resolve_endpoint(map, graph_edge.to);
      if (!from || !to) {
        const odr::LaneKey& unresolved = from ? graph_edge.to : graph_edge.from;
        std::cout << error_json(
                         "BACKEND_EXECUTION_FAILED",
                         "Could not resolve routing graph endpoint " + unresolved.to_string() + ".")
                  << std::endl;
        return 1;
      }
      if (has_road_id && graph_edge.from.road_id != requested_road_id &&
          graph_edge.to.road_id != requested_road_id) {
        continue;
      }

      std::string connection_type;
      if (junction_edges.count(edge_key(graph_edge.from, graph_edge.to)) != 0) {
        connection_type = "junction";
      } else if (graph_edge.from.road_id == graph_edge.to.road_id) {
        connection_type = "same_road";
      } else {
        connection_type = "road_link";
      }
      edges.push_back({*from, *to, connection_type});
    }

    std::sort(edges.begin(), edges.end(), [](const ConnectivityEdge& a, const ConnectivityEdge& b) {
      return std::tie(a.from.road_id, a.from.lanesection_s0, a.from.lane_id,
                      a.to.road_id, a.to.lanesection_s0, a.to.lane_id) <
             std::tie(b.from.road_id, b.from.lanesection_s0, b.from.lane_id,
                      b.to.road_id, b.to.lanesection_s0, b.to.lane_id);
    });

    std::cout << std::setprecision(17);
    std::cout << "{\"ok\":true,\"file_path\":" << quoted(file_path) << ",\"road_id\":";
    if (has_road_id) {
      std::cout << quoted(requested_road_id);
    } else {
      std::cout << "null";
    }
    std::cout << ",\"edge_count\":" << edges.size() << ",\"edges\":[";
    for (std::size_t index = 0; index < edges.size(); ++index) {
      if (index > 0) {
        std::cout << ",";
      }
      std::cout << "{\"from\":";
      write_endpoint(edges[index].from);
      std::cout << ",\"to\":";
      write_endpoint(edges[index].to);
      std::cout << ",\"connection_type\":" << quoted(edges[index].connection_type) << "}";
    }
    std::cout << "],\"warnings\":[],\"backend\":" << backend_json() << "}" << std::endl;
    return 0;
  } catch (const std::exception& exc) {
    std::cerr << exc.what() << std::endl;
    std::cout << error_json("PARSE_FAILED", exc.what()) << std::endl;
    return 1;
  }
}
