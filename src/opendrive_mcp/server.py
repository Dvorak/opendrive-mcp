from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from typing import Any

from opendrive_mcp.tools import (
    get_road_geometry_summary,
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
            "properties": {"file_path": {"type": "string"}},
            "required": ["file_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_roads",
        "description": "List roads in an OpenDRIVE file through the selected backend.",
        "inputSchema": {
            "type": "object",
            "properties": {"file_path": {"type": "string"}},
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
                "file_path": {"type": "string"},
                "road_id": {"type": "string"},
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
                "file_path": {"type": "string"},
                "road_id": {"type": "string"},
            },
            "required": ["file_path", "road_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_xyz",
        "description": "Convert OpenDRIVE road coordinates to world coordinates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string"},
                "road_id": {"type": "string"},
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
            "properties": {"file_path": {"type": "string"}},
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


def _call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    dispatch: dict[str, Callable[..., Any]] = {
        "summarize_map": summarize_map,
        "list_roads": list_roads,
        "get_road_geometry_summary": get_road_geometry_summary,
        "list_lanes": list_lanes,
        "get_xyz": get_xyz,
        "validate_basic": validate_basic,
    }
    if name not in dispatch:
        raise ValueError(f"Unknown tool: {name}")
    response = dispatch[name](**arguments)
    return response.model_dump(mode="json")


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
