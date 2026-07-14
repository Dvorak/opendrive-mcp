from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from typing import Any

from opendrive_mcp.tools import (
    find_driving_lanes,
    get_junction_summary,
    get_lane_connectivity,
    get_lane_summary,
    get_road_geometry_summary,
    get_road_links,
    get_xyz,
    list_lanes,
    list_roads,
    summarize_map,
    validate_basic,
)


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "summarize_map",
        "description": "Summarize an OpenDRIVE file through the selected backend.",
        "inputSchema": {
            "type": "object",
            "properties": {"file_path": {"type": "string", "minLength": 1}},
            "required": ["file_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_roads",
        "description": "List roads in an OpenDRIVE file through the selected backend.",
        "inputSchema": {
            "type": "object",
            "properties": {"file_path": {"type": "string", "minLength": 1}},
            "required": ["file_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_road_geometry_summary",
        "description": "Summarize reference-line geometry segments for one road or all roads in an OpenDRIVE file.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "minLength": 1},
                "road_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Optional road filter. Omit for all roads; never pass an empty string.",
                },
            },
            "required": ["file_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_lanes",
        "description": "List lanes for a selected road in an OpenDRIVE file.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "minLength": 1},
                "road_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Required road identifier; never pass an empty string.",
                },
            },
            "required": ["file_path", "road_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_road_links",
        "description": "Report predecessor, successor, and neighbor links for one road or all roads.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "minLength": 1},
                "road_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Optional road filter. Omit for all roads; never pass an empty string.",
                },
            },
            "required": ["file_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_junction_summary",
        "description": "Report connections, lane links, priorities, and controllers for OpenDRIVE junctions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "minLength": 1},
                "junction_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Optional junction filter. Omit for all junctions; never pass an empty string.",
                },
            },
            "required": ["file_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_lane_summary",
        "description": "Report lane-section-aware lane facts for one road or all roads.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "minLength": 1},
                "road_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Optional road filter. Omit for all roads; never pass an empty string.",
                },
            },
            "required": ["file_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_lane_connectivity",
        "description": (
            "Report directed connectivity for all linked lane types on one road or all roads. "
            "Omit an unused road ID instead of passing an empty string."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "minLength": 1},
                "road_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Optional road filter. Omit for all roads; never pass an empty string.",
                },
            },
            "required": ["file_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "find_driving_lanes",
        "description": "Find driving lanes without merging lane sections. Omit an unused road ID instead of passing an empty string.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "minLength": 1},
                "road_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Optional road filter. Omit for all roads; never pass an empty string.",
                },
            },
            "required": ["file_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_xyz",
        "description": "Convert OpenDRIVE road coordinates to world coordinates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "minLength": 1},
                "road_id": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Required road identifier; never pass an empty string.",
                },
                "s": {"type": "number"},
                "t": {"type": "number"},
                "h": {"type": "number"},
            },
            "required": ["file_path", "road_id", "s", "t", "h"],
            "additionalProperties": False,
        },
    },
    {
        "name": "validate_basic",
        "description": "Run basic libOpenDRIVE sanity checks on an OpenDRIVE file.",
        "inputSchema": {
            "type": "object",
            "properties": {"file_path": {"type": "string", "minLength": 1}},
            "required": ["file_path"],
            "additionalProperties": False,
        },
    },
]


def _success(message_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": message_id, "result": result}


def _error(message_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": message_id, "error": {"code": code, "message": message}}


def _tool_result(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, separators=(",", ":")),
            }
        ],
        "isError": not payload.get("ok", False),
    }


def _validate_tool_arguments(name: str, arguments: Any) -> dict[str, Any]:
    schema_entry = next((item for item in TOOL_SCHEMAS if item["name"] == name), None)
    if schema_entry is None:
        raise ValueError(f"Unknown tool: {name}")
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object.")

    schema = schema_entry["inputSchema"]
    properties = schema["properties"]
    unexpected = sorted(set(arguments) - set(properties))
    if unexpected:
        raise ValueError("Unexpected tool arguments: " + ", ".join(unexpected))

    missing = [key for key in schema.get("required", []) if key not in arguments]
    if missing:
        raise ValueError("Missing required tool arguments: " + ", ".join(missing))

    for key, value in arguments.items():
        property_schema = properties[key]
        expected_type = property_schema.get("type")
        if expected_type == "string" and not isinstance(value, str):
            raise ValueError(f"{key} must be a string.")
        if expected_type == "number" and (
            not isinstance(value, (int, float)) or isinstance(value, bool)
        ):
            raise ValueError(f"{key} must be a number.")
        if isinstance(value, str) and len(value) < property_schema.get("minLength", 0):
            raise ValueError(f"{key} must not be empty.")
    return arguments


def _call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    dispatch: dict[str, Callable[..., Any]] = {
        "summarize_map": summarize_map,
        "list_roads": list_roads,
        "get_road_geometry_summary": get_road_geometry_summary,
        "get_road_links": get_road_links,
        "get_junction_summary": get_junction_summary,
        "get_lane_summary": get_lane_summary,
        "get_lane_connectivity": get_lane_connectivity,
        "find_driving_lanes": find_driving_lanes,
        "list_lanes": list_lanes,
        "get_xyz": get_xyz,
        "validate_basic": validate_basic,
    }
    validated_arguments = _validate_tool_arguments(name, arguments)
    response = dispatch[name](**validated_arguments)
    return response.model_dump(mode="json", by_alias=True)


def handle_mcp_message(message: dict[str, Any]) -> dict[str, Any] | None:
    method = message.get("method")
    message_id = message.get("id")

    if message_id is None:
        return None
    if method == "initialize":
        return _success(
            message_id,
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "opendrive-mcp-server", "version": "0.1.0"},
            },
        )
    if method == "tools/list":
        return _success(message_id, {"tools": TOOL_SCHEMAS})
    if method == "tools/call":
        params = message.get("params", {})
        try:
            payload = _call_tool(params.get("name", ""), params.get("arguments", {}))
        except TypeError as exc:
            return _error(message_id, -32602, f"Invalid tool arguments: {exc}")
        except ValueError as exc:
            return _error(message_id, -32602, str(exc))
        return _success(message_id, _tool_result(payload))
    return _error(message_id, -32601, f"Method not found: {method}")


def run_mcp_stdio() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            response = _error(None, -32700, f"Parse error: {exc}")
        else:
            response = handle_mcp_message(message)
        if response is not None:
            print(json.dumps(response, separators=(",", ":")), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Minimal OpenDRIVE MCP tool runner.")
    parser.add_argument("--mcp", action="store_true", help="Run the stdio MCP JSON-RPC server.")
    subparsers = parser.add_subparsers(dest="tool")

    summary = subparsers.add_parser("summarize_map")
    summary.add_argument("file_path")

    roads = subparsers.add_parser("list_roads")
    roads.add_argument("file_path")

    lanes = subparsers.add_parser("list_lanes")
    lanes.add_argument("file_path")
    lanes.add_argument("road_id")

    xyz = subparsers.add_parser("get_xyz")
    xyz.add_argument("file_path")
    xyz.add_argument("road_id")
    xyz.add_argument("s", type=float)
    xyz.add_argument("t", type=float)
    xyz.add_argument("h", type=float)

    validate = subparsers.add_parser("validate_basic")
    validate.add_argument("file_path")

    args = parser.parse_args()
    if args.mcp:
        run_mcp_stdio()
        return
    if args.tool is None:
        parser.error("a tool command is required unless --mcp is used")
    if args.tool == "summarize_map":
        response = summarize_map(args.file_path)
    elif args.tool == "list_roads":
        response = list_roads(args.file_path)
    elif args.tool == "list_lanes":
        response = list_lanes(args.file_path, args.road_id)
    elif args.tool == "get_xyz":
        response = get_xyz(args.file_path, args.road_id, args.s, args.t, args.h)
    else:
        response = validate_basic(args.file_path)
    print(json.dumps(response.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()
