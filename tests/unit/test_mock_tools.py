from pathlib import Path

from opendrive_mcp.backend import get_backend
from opendrive_mcp.tools.get_junction_summary import get_junction_summary
from opendrive_mcp.tools.get_lane_connectivity import get_lane_connectivity
from opendrive_mcp.tools.get_lane_summary import get_lane_summary
from opendrive_mcp.tools.get_road_geometry_summary import get_road_geometry_summary
from opendrive_mcp.tools.get_road_links import get_road_links
from opendrive_mcp.tools.find_driving_lanes import find_driving_lanes
from opendrive_mcp.tools.list_lanes import list_lanes
from opendrive_mcp.tools.list_roads import list_roads
from opendrive_mcp.tools.summarize_map import summarize_map


FIXTURE = Path("tests/fixtures/minimal.xodr")


def test_backend_selection_default_is_cli(monkeypatch):
    monkeypatch.delenv("OPENDRIVE_MCP_BACKEND", raising=False)

    backend = get_backend()

    assert backend.backend_info.name == "libOpenDRIVE"


def test_mock_backend_requires_explicit_selection(monkeypatch):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")

    backend = get_backend()

    assert backend.backend_info.name == "mock"


def test_summarize_map_with_existing_fixture_file(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")
    response = summarize_map(file_path=str(FIXTURE), run_id="test-summary", runs_dir=tmp_path)

    assert response.ok is True
    assert response.road_count == 1
    assert response.junction_count == 0
    assert response.total_length_m == 100.0
    assert response.backend.name == "mock"
    assert response.error is None


def test_summarize_map_with_missing_file(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")
    response = summarize_map(file_path="tests/fixtures/missing.xodr", run_id="test-missing", runs_dir=tmp_path)

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "FILE_NOT_FOUND"
    assert response.backend.name == "mock"


def test_list_roads_with_existing_fixture_file(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")
    response = list_roads(file_path=str(FIXTURE), run_id="test-roads", runs_dir=tmp_path)

    assert response.ok is True
    assert len(response.roads) == 1
    assert response.roads[0].road_id == "1"
    assert response.roads[0].length_m == 100.0


def test_list_lanes_with_valid_road_id(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")
    response = list_lanes(file_path=str(FIXTURE), road_id="1", run_id="test-lanes", runs_dir=tmp_path)

    assert response.ok is True
    assert response.road_id == "1"
    assert [lane.lane_id for lane in response.lanes] == [-1, 1]
    assert all(lane.type == "driving" for lane in response.lanes)


def test_list_lanes_with_invalid_road_id(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")
    response = list_lanes(file_path=str(FIXTURE), road_id="17", run_id="test-bad-road", runs_dir=tmp_path)

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"


def test_get_road_geometry_summary_with_valid_road_id(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")
    response = get_road_geometry_summary(file_path=str(FIXTURE), road_id="1", run_id="test-geometry", runs_dir=tmp_path)

    assert response.ok is True
    assert response.roads[0].road_id == "1"
    assert response.roads[0].geometry_count == 1
    assert response.roads[0].geometries[0].type == "line"


def test_get_road_geometry_summary_with_invalid_road_id(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")
    response = get_road_geometry_summary(file_path=str(FIXTURE), road_id="17", run_id="test-bad-geometry", runs_dir=tmp_path)

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"


def test_get_road_links_returns_whole_file_summary(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")

    response = get_road_links(
        file_path=str(FIXTURE), run_id="test-road-links", runs_dir=tmp_path
    )

    assert response.ok is True
    assert response.road_id is None
    assert [road.road_id for road in response.roads] == ["1"]
    assert response.roads[0].predecessor is None
    assert response.roads[0].successor is None
    assert response.roads[0].neighbors == []


def test_get_road_links_reports_unknown_road(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")

    response = get_road_links(
        file_path=str(FIXTURE),
        road_id="17",
        run_id="test-road-links-missing",
        runs_dir=tmp_path,
    )

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"


def test_get_junction_summary_accepts_map_without_junctions(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")

    response = get_junction_summary(
        file_path=str(FIXTURE), run_id="test-junctions", runs_dir=tmp_path
    )

    assert response.ok is True
    assert response.junction_id is None
    assert response.junctions == []


def test_get_junction_summary_reports_unknown_junction(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")

    response = get_junction_summary(
        file_path=str(FIXTURE),
        junction_id="68",
        run_id="test-junction-missing",
        runs_dir=tmp_path,
    )

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "JUNCTION_NOT_FOUND"


def test_get_lane_summary_preserves_lane_section_structure(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")

    response = get_lane_summary(
        file_path=str(FIXTURE), road_id="1", run_id="test-lane-summary", runs_dir=tmp_path
    )

    assert response.ok is True
    assert len(response.roads) == 1
    road = response.roads[0]
    assert road.road_id == "1"
    assert road.lane_section_count == 1
    assert road.lane_sections[0].s0 == 0.0
    assert road.lane_sections[0].s_end == 100.0
    assert road.lane_sections[0].driving_lane_count == 2
    assert [lane.lane_id for lane in road.lane_sections[0].lanes] == [-1, 0, 1]


def test_get_lane_summary_reports_unknown_road(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")

    response = get_lane_summary(
        file_path=str(FIXTURE),
        road_id="17",
        run_id="test-lane-summary-missing",
        runs_dir=tmp_path,
    )

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"


def test_get_lane_connectivity_returns_directed_edges(monkeypatch, tmp_path):
    file_path = tmp_path / "map.xodr"
    file_path.write_text("<OpenDRIVE />", encoding="utf-8")
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")

    response = get_lane_connectivity(
        str(file_path), run_id="lane-connectivity", runs_dir=tmp_path
    )

    assert response.ok is True
    assert response.edge_count == len(response.edges)
    assert response.edges[0].from_lane.road_id == "1"
    assert response.edges[0].to_lane.road_id == "2"
    assert response.edges[0].connection_type == "road_link"
    assert any(edge.to_lane.lane_type == "sidewalk" for edge in response.edges)


def test_get_lane_connectivity_reports_unknown_road(monkeypatch, tmp_path):
    file_path = tmp_path / "map.xodr"
    file_path.write_text("<OpenDRIVE />", encoding="utf-8")
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")

    response = get_lane_connectivity(
        str(file_path), road_id="17", run_id="lane-connectivity-missing", runs_dir=tmp_path
    )

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"


def test_find_driving_lanes_preserves_lane_sections(monkeypatch, tmp_path):
    file_path = tmp_path / "map.xodr"
    file_path.write_text("<OpenDRIVE />", encoding="utf-8")
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")

    response = find_driving_lanes(
        str(file_path), road_id="1", run_id="driving-lanes", runs_dir=tmp_path
    )

    assert [(lane.lane_section_s0, lane.lane_id) for lane in response.lanes] == [
        (0.0, -1),
        (0.0, 1),
        (50.0, -1),
        (50.0, 1),
    ]
    assert {lane.lane_type for lane in response.lanes} == {"driving"}
    assert {lane.junction_id for lane in response.lanes} == {None}


def test_find_driving_lanes_reports_unknown_road(monkeypatch, tmp_path):
    file_path = tmp_path / "map.xodr"
    file_path.write_text("<OpenDRIVE />", encoding="utf-8")
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")

    response = find_driving_lanes(
        str(file_path), road_id="17", run_id="driving-lanes-missing", runs_dir=tmp_path
    )

    assert response.ok is False
    assert response.error is not None
    assert response.error.code == "ROAD_NOT_FOUND"


def test_trace_file_creation(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")
    response = summarize_map(file_path=str(FIXTURE), run_id="trace-run", runs_dir=tmp_path)

    trace_file = tmp_path / "trace-run" / "trace.jsonl"
    assert response.ok is True
    assert trace_file.exists()
    contents = trace_file.read_text(encoding="utf-8")
    assert '"tool_name":"summarize_map"' in contents
    assert '"run_id":"trace-run"' in contents
