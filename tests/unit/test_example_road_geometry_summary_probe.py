from pathlib import Path

from opendrive_mcp.backend.models import BackendInfo, RoadGeometrySummaryResponse, ToolError
from scripts import example_road_geometry_summary_probe as probe


def test_compact_result_records_supported_file():
    result = {
        "file_path": "example_road/a.xodr",
        "tool": "get_road_geometry_summary",
        "status": "supported",
        "reason": None,
        "road_count": 1,
        "geometry_count": 2,
        "response": {
            "backend": {"name": "libOpenDRIVE"},
            "roads": [{"road_id": "1"}],
        },
    }

    compact = probe.compact_result(result)

    assert compact == {
        "file_path": "example_road/a.xodr",
        "tool": "get_road_geometry_summary",
        "status": "supported",
        "reason": None,
        "backend": "libOpenDRIVE",
        "road_count": 1,
        "geometry_count": 2,
        "road_ids": ["1"],
    }


def test_probe_file_records_failed_empty_geometry(monkeypatch, tmp_path):
    file_path = tmp_path / "empty.xodr"
    file_path.write_text("<OpenDRIVE />", encoding="utf-8")

    def fake_get_road_geometry_summary(path: str, run_id: str | None = None):
        return RoadGeometrySummaryResponse(
            ok=True,
            file_path=path,
            road_id=None,
            roads=[],
            warnings=[],
            backend=BackendInfo(name="libOpenDRIVE", mode="cli", source="test"),
        )

    monkeypatch.setattr(probe, "get_road_geometry_summary", fake_get_road_geometry_summary)

    result = probe.probe_file(Path(file_path))

    assert result["status"] == "failed"
    assert result["reason"] == "EMPTY_GEOMETRY_SUMMARY"


def test_probe_file_records_unsupported_error(monkeypatch, tmp_path):
    file_path = tmp_path / "unsupported.xodr"
    file_path.write_text("<OpenDRIVE />", encoding="utf-8")

    def fake_get_road_geometry_summary(path: str, run_id: str | None = None):
        return RoadGeometrySummaryResponse(
            ok=False,
            file_path=path,
            road_id=None,
            roads=[],
            warnings=[],
            error=ToolError(code="UNSUPPORTED_GEOMETRY", message="unsupported"),
            backend=BackendInfo(name="libOpenDRIVE", mode="cli", source="test"),
        )

    monkeypatch.setattr(probe, "get_road_geometry_summary", fake_get_road_geometry_summary)

    result = probe.probe_file(Path(file_path))

    assert result["status"] == "unsupported"
    assert result["reason"] == "UNSUPPORTED_GEOMETRY"
