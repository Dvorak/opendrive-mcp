from __future__ import annotations

from pathlib import Path

from opendrive_mcp.backend.models import (
    BackendInfo,
    LaneInfo,
    GetXyzResponse,
    ListLanesResponse,
    ListRoadsResponse,
    MapSummary,
    RoadGeometrySegment,
    RoadGeometrySummary,
    RoadGeometrySummaryResponse,
    RoadInfo,
    ToolError,
    ValidateBasicResponse,
    ValidationCheck,
)
from opendrive_mcp.trace.logger import file_sha256


class MockBackend:
    """Temporary deterministic backend used before pageldev/libOpenDRIVE is connected."""

    backend_info = BackendInfo(
        name="mock",
        mode="mock",
        source="temporary placeholder before pageldev/libOpenDRIVE integration",
        commit="unknown",
    )

    def summarize_map(self, file_path: str) -> MapSummary:
        missing = self._missing_file_response(file_path)
        if missing is not None:
            return MapSummary(**missing)
        return MapSummary(
            ok=True,
            file_path=file_path,
            file_hash=file_sha256(file_path),
            road_count=1,
            junction_count=0,
            total_length_m=100.0,
            warnings=[],
            backend=self.backend_info,
        )

    def list_roads(self, file_path: str) -> ListRoadsResponse:
        missing = self._missing_file_response(file_path)
        if missing is not None:
            return ListRoadsResponse(roads=[], **missing)
        return ListRoadsResponse(
            ok=True,
            roads=[RoadInfo(road_id="1", name="", length_m=100.0, junction_id="-1")],
            warnings=[],
            backend=self.backend_info,
        )

    def get_road_geometry_summary(self, file_path: str, road_id: str | None = None) -> RoadGeometrySummaryResponse:
        missing = self._missing_file_response(file_path)
        if missing is not None:
            return RoadGeometrySummaryResponse(file_path=file_path, road_id=road_id, roads=[], **missing)
        if road_id not in {None, "", "1"}:
            return RoadGeometrySummaryResponse(
                ok=False,
                file_path=file_path,
                road_id=road_id,
                roads=[],
                warnings=[],
                error=ToolError(code="ROAD_NOT_FOUND", message=f"Road id {road_id} was not found."),
                backend=self.backend_info,
            )
        return RoadGeometrySummaryResponse(
            ok=True,
            file_path=file_path,
            road_id=road_id,
            roads=[
                RoadGeometrySummary(
                    road_id="1",
                    name="",
                    length_m=100.0,
                    junction_id="-1",
                    geometry_count=1,
                    geometries=[
                        RoadGeometrySegment(
                            type="line",
                            s0=0.0,
                            length_m=100.0,
                            x0=0.0,
                            y0=0.0,
                            hdg_rad=0.0,
                        )
                    ],
                )
            ],
            warnings=[],
            backend=self.backend_info,
        )

    def list_lanes(self, file_path: str, road_id: str) -> ListLanesResponse:
        missing = self._missing_file_response(file_path)
        if missing is not None:
            return ListLanesResponse(road_id=road_id, lanes=[], **missing)
        if road_id != "1":
            return ListLanesResponse(
                ok=False,
                road_id=road_id,
                lanes=[],
                warnings=[],
                error=ToolError(code="ROAD_NOT_FOUND", message=f"Road id {road_id} was not found."),
                backend=self.backend_info,
            )
        return ListLanesResponse(
            ok=True,
            road_id=road_id,
            lanes=[
                LaneInfo(lane_id=-1, type="driving", side="right"),
                LaneInfo(lane_id=1, type="driving", side="left"),
            ],
            warnings=[],
            backend=self.backend_info,
        )

    def get_xyz(self, file_path: str, road_id: str, s: float, t: float, h: float) -> GetXyzResponse:
        missing = self._missing_file_response(file_path)
        if missing is not None:
            return GetXyzResponse(road_id=road_id, s=s, t=t, h=h, **missing)
        if road_id != "1":
            return GetXyzResponse(
                ok=False,
                road_id=road_id,
                s=s,
                t=t,
                h=h,
                warnings=[],
                error=ToolError(code="ROAD_NOT_FOUND", message=f"Road id {road_id} was not found."),
                backend=self.backend_info,
            )
        return GetXyzResponse(
            ok=True,
            road_id=road_id,
            s=s,
            t=t,
            h=h,
            x=s,
            y=t,
            z=h,
            warnings=[],
            backend=self.backend_info,
        )

    def validate_basic(self, file_path: str) -> ValidateBasicResponse:
        missing = self._missing_file_response(file_path)
        if missing is not None:
            return ValidateBasicResponse(valid=False, checks=[], **missing)
        return ValidateBasicResponse(
            ok=True,
            valid=True,
            checks=[
                ValidationCheck(name="mock_file_exists", passed=True),
                ValidationCheck(name="roads_present", passed=True),
            ],
            warnings=[],
            backend=self.backend_info,
        )

    def _missing_file_response(self, file_path: str) -> dict | None:
        if Path(file_path).is_file():
            return None
        return {
            "ok": False,
            "warnings": [],
            "error": ToolError(code="FILE_NOT_FOUND", message=f"File not found: {file_path}"),
            "backend": self.backend_info,
        }
