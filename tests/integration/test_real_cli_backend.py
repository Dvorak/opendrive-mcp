from __future__ import annotations

from pathlib import Path

import pytest

from opendrive_mcp.tools.list_lanes import list_lanes
from opendrive_mcp.tools.list_roads import list_roads
from opendrive_mcp.tools.get_road_geometry_summary import get_road_geometry_summary
from opendrive_mcp.tools.summarize_map import summarize_map
from opendrive_mcp.tools.get_xyz import get_xyz
from opendrive_mcp.tools.validate_basic import validate_basic


REAL_FIXTURE = Path("third_party/libOpenDRIVE/tests/test.xodr")


def test_default_backend_summarizes_real_libopendrive_fixture(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)
    response = summarize_map(str(REAL_FIXTURE), run_id="real-summary", runs_dir=tmp_path)

    assert response.ok is True, response.error
    assert response.backend.name == "libOpenDRIVE"
    assert response.road_count > 0
    assert response.total_length_m > 0


def test_default_backend_lists_real_roads(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)
    response = list_roads(str(REAL_FIXTURE), run_id="real-roads", runs_dir=tmp_path)

    assert response.ok is True, response.error
    assert response.backend.name == "libOpenDRIVE"
    assert any(road.road_id == "17" for road in response.roads)


def test_default_backend_lists_real_lanes(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)
    response = list_lanes(str(REAL_FIXTURE), "17", run_id="real-lanes", runs_dir=tmp_path)

    assert response.ok is True, response.error
    assert response.backend.name == "libOpenDRIVE"
    assert any(lane.lane_id == -1 for lane in response.lanes)


def test_default_backend_reports_unknown_real_road(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)
    response = list_lanes(str(REAL_FIXTURE), "missing-road", run_id="real-missing-road", runs_dir=tmp_path)

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"


@pytest.mark.parametrize(
    "tool_name",
    [
        "odr-summary",
        "odr-list-roads",
        "odr-list-lanes",
        "odr-get-xyz",
        "odr-validate-basic",
        "odr-road-geometry-summary",
    ],
)
def test_real_cli_executables_exist(tool_name):
    executable = Path("build/cpp/opendrive_tools") / tool_name

    assert executable.is_file(), f"{tool_name} is missing; build the C++ backend with CMake first."


def test_default_backend_gets_real_road_geometry_summary(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)
    response = get_road_geometry_summary(
        str(REAL_FIXTURE),
        road_id="17",
        run_id="real-road-geometry",
        runs_dir=tmp_path,
    )

    assert response.ok is True, response.error
    assert response.backend.name == "libOpenDRIVE"
    assert len(response.roads) == 1
    assert response.roads[0].road_id == "17"
    assert response.roads[0].geometry_count > 0
    assert response.roads[0].geometries[0].length_m > 0
    assert response.roads[0].geometries[0].type in {"line", "arc", "spiral", "param_poly3", "unknown"}


def test_default_backend_gets_all_real_road_geometry_summaries(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)
    response = get_road_geometry_summary(str(REAL_FIXTURE), run_id="real-road-geometries", runs_dir=tmp_path)

    assert response.ok is True, response.error
    assert any(road.road_id == "17" for road in response.roads)


def test_default_backend_get_road_geometry_summary_unknown_road(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)
    response = get_road_geometry_summary(
        str(REAL_FIXTURE),
        road_id="missing-road",
        run_id="real-road-geometry-missing",
        runs_dir=tmp_path,
    )

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"


def test_default_backend_get_xyz_real_road(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)
    response = get_xyz(
        str(REAL_FIXTURE),
        road_id="17",
        s=2.1,
        t=1.0,
        h=0.0,
        run_id="real-get-xyz",
        runs_dir=tmp_path,
    )

    assert response.ok is True, response.error
    assert response.backend.name == "libOpenDRIVE"
    assert response.road_id == "17"
    assert response.s == 2.1
    assert response.t == 1.0
    assert response.h == 0.0
    assert isinstance(response.x, float)
    assert isinstance(response.y, float)
    assert isinstance(response.z, float)


def test_default_backend_get_xyz_unknown_road(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)
    response = get_xyz(
        str(REAL_FIXTURE),
        road_id="missing-road",
        s=2.1,
        t=1.0,
        h=0.0,
        run_id="real-get-xyz-missing-road",
        runs_dir=tmp_path,
    )

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"


def test_default_backend_validate_basic_real_fixture(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)
    response = validate_basic(str(REAL_FIXTURE), run_id="real-validate", runs_dir=tmp_path)

    assert response.ok is True, response.error
    assert response.backend.name == "libOpenDRIVE"
    assert response.valid is True
    assert {check.name for check in response.checks} >= {"libopendrive_parse_opened", "roads_present"}


def test_default_backend_validate_basic_invalid_file(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)
    response = validate_basic("tests/fixtures/minimal.xodr", run_id="real-validate-invalid", runs_dir=tmp_path)

    assert response.ok is False
    assert response.valid is False
    assert response.error is not None
    assert response.error.code in {"PARSE_FAILED", "BACKEND_EXECUTION_FAILED"}
