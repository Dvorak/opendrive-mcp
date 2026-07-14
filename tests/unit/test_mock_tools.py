from pathlib import Path

from opendrive_mcp.backend import get_backend
from opendrive_mcp.tools.get_road_geometry_summary import get_road_geometry_summary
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


def test_trace_file_creation(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDRIVE_MCP_BACKEND", "mock")
    response = summarize_map(file_path=str(FIXTURE), run_id="trace-run", runs_dir=tmp_path)

    trace_file = tmp_path / "trace-run" / "trace.jsonl"
    assert response.ok is True
    assert trace_file.exists()
    contents = trace_file.read_text(encoding="utf-8")
    assert '"tool_name":"summarize_map"' in contents
    assert '"run_id":"trace-run"' in contents
