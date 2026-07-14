from __future__ import annotations

import os
from pathlib import Path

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
        return {
            "ok": True,
            "warnings": [],
            "backend": backend.backend_info.model_dump(mode="json"),
        }

    monkeypatch.setattr(backend, "_run_json", fake_run_json)

    connectivity = backend.get_lane_connectivity("map.xodr", "17")
    driving_lanes = backend.find_driving_lanes("map.xodr")

    assert calls == [
        ("odr-lane-connectivity", ["map.xodr", "17"]),
        ("odr-find-driving-lanes", ["map.xodr"]),
    ]
    assert connectivity.file_path == "map.xodr"
    assert connectivity.road_id == "17"
    assert driving_lanes.file_path == "map.xodr"
    assert driving_lanes.road_id is None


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
