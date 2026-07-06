#pragma once

#include <sstream>
#include <string>

inline std::string json_escape(const std::string& value) {
  std::ostringstream escaped;
  for (const char ch : value) {
    switch (ch) {
    case '"':
      escaped << "\\\"";
      break;
    case '\\':
      escaped << "\\\\";
      break;
    case '\b':
      escaped << "\\b";
      break;
    case '\f':
      escaped << "\\f";
      break;
    case '\n':
      escaped << "\\n";
      break;
    case '\r':
      escaped << "\\r";
      break;
    case '\t':
      escaped << "\\t";
      break;
    default:
      escaped << ch;
      break;
    }
  }
  return escaped.str();
}

inline std::string quoted(const std::string& value) {
  return "\"" + json_escape(value) + "\"";
}

inline std::string backend_json() {
  return "{\"name\":\"libOpenDRIVE\",\"mode\":\"cli\",\"source\":\"pageldev/libOpenDRIVE\","
         "\"commit\":\"unknown\"}";
}

inline std::string error_json(const std::string& code, const std::string& message) {
  return "{\"ok\":false,\"error\":{\"code\":" + quoted(code) + ",\"message\":" + quoted(message) +
         "},\"warnings\":[],\"backend\":" + backend_json() + "}";
}
