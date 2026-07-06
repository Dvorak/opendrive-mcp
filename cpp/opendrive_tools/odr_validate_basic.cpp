#include "file_utils.hpp"
#include "json_utils.hpp"

#include "OpenDriveMap.h"

#include <exception>
#include <iostream>
#include <string>
#include <vector>

struct CheckResult {
  std::string name;
  bool passed;
  std::string message;
};

void print_checks(const std::vector<CheckResult>& checks) {
  std::cout << "[";
  for (std::size_t index = 0; index < checks.size(); ++index) {
    const CheckResult& check = checks[index];
    if (index > 0) {
      std::cout << ",";
    }
    std::cout << "{\"name\":" << quoted(check.name)
              << ",\"passed\":" << (check.passed ? "true" : "false");
    if (!check.message.empty()) {
      std::cout << ",\"message\":" << quoted(check.message);
    }
    std::cout << "}";
  }
  std::cout << "]";
}

int main(int argc, char** argv) {
  if (argc != 2) {
    std::cout << error_json("INVALID_FILE_PATH", "Usage: odr-validate-basic <file_path>") << std::endl;
    return 2;
  }

  const std::string file_path = argv[1];
  if (!file_exists(file_path)) {
    std::cout << "{\"ok\":false,\"valid\":false,\"checks\":[],\"error\":{\"code\":\"FILE_NOT_FOUND\",\"message\":"
              << quoted("File not found: " + file_path)
              << "},\"warnings\":[],\"backend\":" << backend_json() << "}" << std::endl;
    return 1;
  }

  std::vector<CheckResult> checks;
  try {
    const odr::OpenDriveMap map(file_path);
    checks.push_back({"libopendrive_parse_opened", true, ""});

    const std::vector<odr::Road> roads = map.get_roads();
    checks.push_back({"roads_present", !roads.empty(), roads.empty() ? "No roads found." : ""});

    bool road_lengths_non_negative = true;
    bool lane_sections_readable = true;
    for (const odr::Road& road : roads) {
      if (road.length < 0.0) {
        road_lengths_non_negative = false;
      }
      if (road.get_lanesections().empty()) {
        lane_sections_readable = false;
      }
    }
    checks.push_back({"road_lengths_non_negative", road_lengths_non_negative, road_lengths_non_negative ? "" : "A road has negative length."});
    checks.push_back({"lane_sections_readable", lane_sections_readable, lane_sections_readable ? "" : "At least one road has no lane sections."});

    bool valid = true;
    for (const CheckResult& check : checks) {
      valid = valid && check.passed;
    }

    std::cout << "{\"ok\":" << (valid ? "true" : "false")
              << ",\"valid\":" << (valid ? "true" : "false")
              << ",\"checks\":";
    print_checks(checks);
    if (!valid) {
      std::cout << ",\"error\":{\"code\":\"PARSE_FAILED\",\"message\":\"Basic OpenDRIVE validation failed.\"}";
    }
    std::cout << ",\"warnings\":[],\"backend\":" << backend_json() << "}" << std::endl;
    return valid ? 0 : 1;
  } catch (const std::exception& exc) {
    checks.push_back({"libopendrive_parse_opened", false, exc.what()});
    std::cout << "{\"ok\":false,\"valid\":false,\"checks\":";
    print_checks(checks);
    std::cout << ",\"error\":{\"code\":\"PARSE_FAILED\",\"message\":" << quoted(exc.what())
              << "},\"warnings\":[],\"backend\":" << backend_json() << "}" << std::endl;
    return 1;
  }
}
