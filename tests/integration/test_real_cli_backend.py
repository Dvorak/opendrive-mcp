from __future__ import annotations

from pathlib import Path

import pytest

from opendrive_mcp.tools.get_junction_summary import get_junction_summary
from opendrive_mcp.tools.get_lane_summary import get_lane_summary
from opendrive_mcp.tools.get_road_links import get_road_links
from opendrive_mcp.tools.list_lanes import list_lanes
from opendrive_mcp.tools.list_roads import list_roads
from opendrive_mcp.tools.get_road_geometry_summary import get_road_geometry_summary
from opendrive_mcp.tools.summarize_map import summarize_map
from opendrive_mcp.tools.get_xyz import get_xyz
from opendrive_mcp.tools.validate_basic import validate_basic


REAL_FIXTURE = Path("third_party/libOpenDRIVE/tests/test.xodr")
TOPOLOGY_FIXTURE = Path("tests/fixtures/topology.xodr")
NO_JUNCTION_FIXTURE = Path("tests/fixtures/no_junction.xodr")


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
        "odr-road-links",
        "odr-junction-summary",
        "odr-lane-summary",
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


def test_default_backend_gets_real_road_links(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)

    response = get_road_links(
        str(REAL_FIXTURE), road_id="17", run_id="real-road-links", runs_dir=tmp_path
    )

    assert response.ok is True, response.error
    assert response.backend.name == "libOpenDRIVE"
    assert len(response.roads) == 1
    road = response.roads[0]
    assert road.road_id == "17"
    assert road.predecessor is not None
    assert road.predecessor.element_type == "road"
    assert road.predecessor.element_id == "16"
    assert road.predecessor.contact_point == "end"
    assert road.successor is not None
    assert road.successor.element_id == "18"
    assert road.successor.contact_point == "start"


def test_default_backend_gets_real_road_neighbor(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)

    response = get_road_links(
        str(TOPOLOGY_FIXTURE), road_id="0", run_id="real-road-neighbor", runs_dir=tmp_path
    )

    assert response.ok is True, response.error
    assert len(response.roads[0].neighbors) == 1
    neighbor = response.roads[0].neighbors[0]
    assert neighbor.road_id == "1"
    assert neighbor.side == "left"
    assert neighbor.direction == "same"


def test_default_backend_get_road_links_unknown_road(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)

    response = get_road_links(
        str(REAL_FIXTURE),
        road_id="missing-road",
        run_id="real-road-links-missing",
        runs_dir=tmp_path,
    )

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"


def test_default_backend_gets_real_junction_summary(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)

    response = get_junction_summary(
        str(REAL_FIXTURE),
        junction_id="389",
        run_id="real-junction-summary",
        runs_dir=tmp_path,
    )

    assert response.ok is True, response.error
    assert response.backend.name == "libOpenDRIVE"
    assert len(response.junctions) == 1
    junction = response.junctions[0]
    assert junction.junction_id == "389"
    assert junction.connection_count == 6
    first = junction.connections[0]
    assert first.connection_id == "0"
    assert first.incoming_road_id == "14"
    assert first.connecting_road_id == "397"
    assert first.contact_point == "end"
    assert first.lane_links[0].from_lane_id == 1
    assert first.lane_links[0].to_lane_id == 1


def test_default_backend_gets_junction_priority_and_controller(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)

    response = get_junction_summary(
        str(TOPOLOGY_FIXTURE),
        junction_id="10",
        run_id="real-junction-metadata",
        runs_dir=tmp_path,
    )

    assert response.ok is True, response.error
    junction = response.junctions[0]
    assert [(item.high_road_id, item.low_road_id) for item in junction.priorities] == [
        ("0", "1")
    ]
    assert [
        (item.controller_id, item.type, item.sequence) for item in junction.controllers
    ] == [("signal-controller", "traffic-light", 2)]


def test_default_backend_accepts_real_map_without_junctions(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)

    response = get_junction_summary(
        str(NO_JUNCTION_FIXTURE), run_id="real-no-junction", runs_dir=tmp_path
    )

    assert response.ok is True, response.error
    assert response.junctions == []


def test_default_backend_get_junction_summary_unknown_junction(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)

    response = get_junction_summary(
        str(REAL_FIXTURE),
        junction_id="missing-junction",
        run_id="real-junction-summary-missing",
        runs_dir=tmp_path,
    )

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "JUNCTION_NOT_FOUND"


def test_default_backend_gets_lane_section_aware_summary(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)

    response = get_lane_summary(
        str(REAL_FIXTURE), road_id="69", run_id="real-lane-summary", runs_dir=tmp_path
    )

    assert response.ok is True, response.error
    assert response.backend.name == "libOpenDRIVE"
    assert len(response.roads) == 1
    road = response.roads[0]
    assert road.road_id == "69"
    assert road.lane_section_count == 2
    assert [section.s0 for section in road.lane_sections] == sorted(
        section.s0 for section in road.lane_sections
    )
    assert [lane.lane_id for lane in road.lane_sections[0].lanes] == [-1, 0]
    assert [lane.lane_id for lane in road.lane_sections[1].lanes] == [-1, 0]
    assert road.lane_sections[-1].s_end == pytest.approx(road.length_m)


def test_default_backend_get_lane_summary_unknown_road(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)

    response = get_lane_summary(
        str(REAL_FIXTURE),
        road_id="missing-road",
        run_id="real-lane-summary-missing",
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
