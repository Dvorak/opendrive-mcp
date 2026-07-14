from __future__ import annotations

import copy
import json
import os
from pathlib import Path

import pytest

from opendrive_mcp import server
from opendrive_mcp.backend.cli_backend import CliBackend


def _write_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | 0o111)


def test_cli_backend_reports_missing_executable(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_CLI_DIR", str(tmp_path))

    response = CliBackend().summarize_map("tests/fixtures/minimal.xodr")

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "BACKEND_EXECUTION_FAILED"
    assert response.backend.name == "libOpenDRIVE"


def test_cli_backend_reports_invalid_json(monkeypatch, tmp_path):
    executable = tmp_path / "odr-summary"
    _write_executable(executable, "#!/bin/sh\nprintf 'not-json'\n")
    monkeypatch.setenv("OPENDRIVE_MCP_CLI_DIR", str(tmp_path))

    response = CliBackend().summarize_map("tests/fixtures/minimal.xodr")

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "BACKEND_OUTPUT_INVALID"


def test_cli_backend_parses_summary_json(monkeypatch, tmp_path):
    executable = tmp_path / "odr-summary"
    _write_executable(
        executable,
        "#!/bin/sh\n"
        "printf '%s\\n' '{\"ok\":true,\"file_path\":\"tests/fixtures/minimal.xodr\","
        "\"road_count\":2,\"junction_count\":1,\"total_length_m\":12.5,\"warnings\":[],"
        "\"backend\":{\"name\":\"libOpenDRIVE\",\"mode\":\"cli\","
        "\"source\":\"pageldev/libOpenDRIVE\",\"commit\":\"unknown\"}}'\n",
    )
    monkeypatch.setenv("OPENDRIVE_MCP_CLI_DIR", str(tmp_path))

    response = CliBackend().summarize_map("tests/fixtures/minimal.xodr")

    assert response.ok is True
    assert response.road_count == 2
    assert response.file_hash is not None
    assert response.backend.name == "libOpenDRIVE"


def test_cli_backend_ignores_path_when_explicit_cli_dir_is_empty(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_CLI_DIR", str(tmp_path))
    monkeypatch.setenv("PATH", os.defpath)

    response = CliBackend().list_roads("tests/fixtures/minimal.xodr")

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "BACKEND_EXECUTION_FAILED"


def test_phase_b_backend_methods_pass_only_present_filters(monkeypatch):
    backend = CliBackend()
    calls = []

    def fake_run_json(executable_name, args):
        calls.append((executable_name, args))
        payload = {
            "ok": True,
            "warnings": [],
            "backend": backend.backend_info.model_dump(mode="json"),
        }
        if executable_name == "odr-junction-summary":
            payload["junctions"] = []
        else:
            payload["roads"] = []
        return payload

    monkeypatch.setattr(backend, "_run_json", fake_run_json)

    backend.get_road_links("map.xodr")
    backend.get_junction_summary("map.xodr", "68")
    backend.get_lane_summary("map.xodr", "17")

    assert calls == [
        ("odr-road-links", ["map.xodr"]),
        ("odr-junction-summary", ["map.xodr", "68"]),
        ("odr-lane-summary", ["map.xodr", "17"]),
    ]


def test_lane_query_backend_methods_use_exact_commands_and_optional_filters(monkeypatch):
    backend = CliBackend()
    calls = []

    def fake_run_json(executable_name, args):
        calls.append((executable_name, args))
        payload = {
            "ok": True,
            "warnings": [],
            "backend": backend.backend_info.model_dump(mode="json"),
        }
        if executable_name == "odr-lane-connectivity":
            payload.update(edge_count=0, edges=[])
        else:
            payload.update(lane_count=0, lanes=[])
        return payload

    monkeypatch.setattr(backend, "_run_json", fake_run_json)

    connectivity = backend.get_lane_connectivity("map.xodr", "17")
    driving_lanes = backend.find_driving_lanes("map.xodr")

    assert calls == [
        ("odr-lane-connectivity", ["map.xodr", "17"]),
        ("odr-find-driving-lanes", ["map.xodr"]),
    ]
    assert connectivity.file_path == "map.xodr"
    assert connectivity.road_id == "17"
    assert connectivity.ok is True
    assert driving_lanes.file_path == "map.xodr"
    assert driving_lanes.road_id is None
    assert driving_lanes.ok is True


def _connectivity_edge():
    return {
        "from": {
            "road_id": "1",
            "lane_section_s0": 0.0,
            "lane_id": -1,
            "lane_type": "driving",
        },
        "to": {
            "road_id": "1",
            "lane_section_s0": 10.0,
            "lane_id": -1,
            "lane_type": "driving",
        },
        "connection_type": "same_road",
    }


def _driving_lane():
    return {
        "road_id": "1",
        "road_name": "Road 1",
        "junction_id": None,
        "lane_section_s0": 0.0,
        "lane_section_s_end": 10.0,
        "lane_id": -1,
        "lane_type": "driving",
        "side": "right",
        "length_m": 10.0,
    }


@pytest.mark.parametrize(
    ("method_name", "executable_name", "count_field", "items_field", "item"),
    [
        (
            "get_lane_connectivity",
            "odr-lane-connectivity",
            "edge_count",
            "edges",
            _connectivity_edge(),
        ),
        (
            "find_driving_lanes",
            "odr-find-driving-lanes",
            "lane_count",
            "lanes",
            _driving_lane(),
        ),
    ],
)
@pytest.mark.parametrize(
    "malformation",
    [
        "missing-count",
        "missing-list",
        "wrong-count-type",
        "wrong-list-type",
        "coercible-nested-scalar",
        "count-mismatch",
    ],
)
def test_lane_query_backend_normalizes_malformed_success_payloads(
    monkeypatch,
    method_name,
    executable_name,
    count_field,
    items_field,
    item,
    malformation,
):
    backend = CliBackend()
    item = copy.deepcopy(item)
    payload = {
        "ok": True,
        count_field: 0,
        items_field: [],
        "warnings": [],
        "backend": backend.backend_info.model_dump(mode="json"),
    }
    if malformation == "missing-count":
        payload.pop(count_field)
    elif malformation == "missing-list":
        payload.pop(items_field)
    elif malformation == "wrong-count-type":
        payload[count_field] = "0"
    elif malformation == "wrong-list-type":
        payload[items_field] = ()
    elif malformation == "coercible-nested-scalar":
        payload[count_field] = 1
        payload[items_field] = [item]
        if method_name == "get_lane_connectivity":
            item["from"]["lane_id"] = "-1"
        else:
            item["lane_id"] = "-1"
    else:
        payload[items_field] = [item]

    def fake_run_json(actual_executable_name, args):
        assert actual_executable_name == executable_name
        assert args == ["map.xodr", "17"]
        return payload

    monkeypatch.setattr(backend, "_run_json", fake_run_json)

    response = getattr(backend, method_name)("map.xodr", "17")

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "BACKEND_OUTPUT_INVALID"
    assert response.file_path == "map.xodr"
    assert response.road_id == "17"
    assert getattr(response, count_field) == 0
    assert getattr(response, items_field) == []


@pytest.mark.parametrize(
    ("method_name", "count_field", "items_field"),
    [
        ("get_lane_connectivity", "edge_count", "edges"),
        ("find_driving_lanes", "lane_count", "lanes"),
    ],
)
def test_lane_query_backend_preserves_error_payload_defaults(
    monkeypatch, method_name, count_field, items_field
):
    backend = CliBackend()
    monkeypatch.setattr(
        backend,
        "_run_json",
        lambda executable_name, args: {
            "ok": False,
            "warnings": [],
            "error": {"code": "ROAD_NOT_FOUND", "message": "missing road"},
            "backend": backend.backend_info.model_dump(mode="json"),
        },
    )

    response = getattr(backend, method_name)("map.xodr", "missing")

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"
    assert getattr(response, count_field) == 0
    assert getattr(response, items_field) == []


@pytest.mark.parametrize(
    ("tool_name", "method_name", "count_field", "items_field"),
    [
        ("get_lane_connectivity", "get_lane_connectivity", "edge_count", "edges"),
        ("find_driving_lanes", "find_driving_lanes", "lane_count", "lanes"),
    ],
)
def test_malformed_lane_backend_output_is_a_tool_error_not_mcp_invalid_params(
    monkeypatch, tool_name, method_name, count_field, items_field
):
    backend = CliBackend()
    monkeypatch.setattr(
        backend,
        "_run_json",
        lambda executable_name, args: {
            "ok": True,
            count_field: 0,
            items_field: {},
            "warnings": [],
            "backend": backend.backend_info.model_dump(mode="json"),
        },
    )

    def call_tool(file_path, road_id=None):
        return getattr(backend, method_name)(file_path, road_id)

    monkeypatch.setattr(server, tool_name, call_tool)

    response = server.handle_mcp_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": {"file_path": "map.xodr"}},
        }
    )

    assert response is not None
    assert "error" not in response
    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload["ok"] is False
    assert payload["error"]["code"] == "BACKEND_OUTPUT_INVALID"
    assert payload[count_field] == 0
    assert payload[items_field] == []


def test_phase_b_backend_does_not_treat_empty_filter_as_omitted(monkeypatch):
    backend = CliBackend()
    calls = []

    def fake_run_json(executable_name, args):
        calls.append((executable_name, args))
        return {
            "ok": False,
            "warnings": [],
            "error": {"code": "ROAD_NOT_FOUND", "message": "empty id"},
            "backend": backend.backend_info.model_dump(mode="json"),
        }

    monkeypatch.setattr(backend, "_run_json", fake_run_json)

    response = backend.get_lane_summary("map.xodr", "")

    assert calls == [("odr-lane-summary", ["map.xodr", ""])]
    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"
