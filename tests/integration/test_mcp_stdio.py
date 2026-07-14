from __future__ import annotations

import json
import subprocess
import sys


def _request(process: subprocess.Popen, payload: dict) -> dict:
    assert process.stdin is not None
    assert process.stdout is not None
    process.stdin.write(json.dumps(payload) + "\n")
    process.stdin.flush()
    line = process.stdout.readline()
    assert line
    return json.loads(line)


def test_mcp_stdio_lists_and_calls_tools(tmp_path):
    process = subprocess.Popen(
        [sys.executable, "-m", "opendrive_mcp.server", "--mcp"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        initialize = _request(
            process,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "clientInfo": {"name": "pytest", "version": "0"},
                },
            },
        )
        assert initialize["result"]["serverInfo"]["name"] == "opendrive-mcp-server"

        tools = _request(process, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {tool["name"] for tool in tools["result"]["tools"]}
        assert {
            "summarize_map",
            "list_roads",
            "list_lanes",
            "get_xyz",
            "validate_basic",
            "get_road_geometry_summary",
            "get_road_links",
            "get_junction_summary",
            "get_lane_summary",
        } <= names

        called = _request(
            process,
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "summarize_map",
                    "arguments": {"file_path": "third_party/libOpenDRIVE/tests/test.xodr"},
                },
            },
        )
        text = called["result"]["content"][0]["text"]
        result = json.loads(text)
        assert result["ok"] is True
        assert result["backend"]["name"] == "libOpenDRIVE"
        assert result["road_count"] > 0

        xyz_called = _request(
            process,
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "get_xyz",
                    "arguments": {
                        "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
                        "road_id": "17",
                        "s": 2.1,
                        "t": 1.0,
                        "h": 0.0,
                    },
                },
            },
        )
        xyz_result = json.loads(xyz_called["result"]["content"][0]["text"])
        assert xyz_result["ok"] is True
        assert xyz_result["backend"]["name"] == "libOpenDRIVE"
        assert isinstance(xyz_result["x"], float)

        geometry_called = _request(
            process,
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "get_road_geometry_summary",
                    "arguments": {
                        "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
                        "road_id": "17",
                    },
                },
            },
        )
        geometry_result = json.loads(geometry_called["result"]["content"][0]["text"])
        assert geometry_result["ok"] is True
        assert geometry_result["roads"][0]["road_id"] == "17"
        assert geometry_result["roads"][0]["geometry_count"] > 0

        links_called = _request(
            process,
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "get_road_links",
                    "arguments": {
                        "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
                        "road_id": "17",
                    },
                },
            },
        )
        links_result = json.loads(links_called["result"]["content"][0]["text"])
        assert links_result["ok"] is True
        assert links_result["roads"][0]["predecessor"]["element_id"] == "16"

        junction_called = _request(
            process,
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {
                    "name": "get_junction_summary",
                    "arguments": {
                        "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
                        "junction_id": "389",
                    },
                },
            },
        )
        junction_result = json.loads(junction_called["result"]["content"][0]["text"])
        assert junction_result["ok"] is True
        assert junction_result["junctions"][0]["connection_count"] == 6

        lanes_called = _request(
            process,
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/call",
                "params": {
                    "name": "get_lane_summary",
                    "arguments": {
                        "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
                        "road_id": "69",
                    },
                },
            },
        )
        lanes_result = json.loads(lanes_called["result"]["content"][0]["text"])
        assert lanes_result["ok"] is True
        assert lanes_result["roads"][0]["lane_section_count"] == 2

        outside_runs = tmp_path / "outside-runs"
        extra_argument = _request(
            process,
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "tools/call",
                "params": {
                    "name": "get_road_links",
                    "arguments": {
                        "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
                        "runs_dir": str(outside_runs),
                        "run_id": "untrusted",
                    },
                },
            },
        )
        assert extra_argument["error"]["code"] == -32602
        assert "Unexpected tool arguments" in extra_argument["error"]["message"]
        assert not outside_runs.exists()

        empty_filter = _request(
            process,
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {
                    "name": "get_lane_summary",
                    "arguments": {
                        "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
                        "road_id": "",
                    },
                },
            },
        )
        assert empty_filter["error"]["code"] == -32602
        assert "road_id must not be empty" in empty_filter["error"]["message"]
    finally:
        process.terminate()
        process.wait(timeout=5)
