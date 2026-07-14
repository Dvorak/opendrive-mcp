from __future__ import annotations

from pathlib import Path

from opendrive_mcp.backend.models import (
    BackendInfo,
    DrivingLaneRecord,
    FindDrivingLanesResponse,
    JunctionSummaryResponse,
    LaneConnectivityEdge,
    LaneConnectivityEndpoint,
    LaneConnectivityResponse,
    LaneInfo,
    LaneSectionSummary,
    LaneSummary,
    LaneSummaryResponse,
    GetXyzResponse,
    ListLanesResponse,
    ListRoadsResponse,
    MapSummary,
    RoadGeometrySegment,
    RoadGeometrySummary,
    RoadGeometrySummaryResponse,
    RoadInfo,
    RoadLaneSummary,
    RoadLinksResponse,
    RoadLinksSummary,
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
        if road_id not in {None, "1"}:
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

    def get_road_links(self, file_path: str, road_id: str | None = None) -> RoadLinksResponse:
        missing = self._missing_file_response(file_path)
        if missing is not None:
            return RoadLinksResponse(file_path=file_path, road_id=road_id, roads=[], **missing)
        if road_id not in {None, "1"}:
            return RoadLinksResponse(
                ok=False,
                file_path=file_path,
                road_id=road_id,
                roads=[],
                warnings=[],
                error=ToolError(code="ROAD_NOT_FOUND", message=f"Road id {road_id} was not found."),
                backend=self.backend_info,
            )
        return RoadLinksResponse(
            ok=True,
            file_path=file_path,
            road_id=road_id,
            roads=[RoadLinksSummary(road_id="1")],
            warnings=[],
            backend=self.backend_info,
        )

    def get_junction_summary(
        self, file_path: str, junction_id: str | None = None
    ) -> JunctionSummaryResponse:
        missing = self._missing_file_response(file_path)
        if missing is not None:
            return JunctionSummaryResponse(
                file_path=file_path, junction_id=junction_id, junctions=[], **missing
            )
        if junction_id is not None:
            return JunctionSummaryResponse(
                ok=False,
                file_path=file_path,
                junction_id=junction_id,
                junctions=[],
                warnings=[],
                error=ToolError(
                    code="JUNCTION_NOT_FOUND",
                    message=f"Junction id {junction_id} was not found.",
                ),
                backend=self.backend_info,
            )
        return JunctionSummaryResponse(
            ok=True,
            file_path=file_path,
            junction_id=junction_id,
            junctions=[],
            warnings=[],
            backend=self.backend_info,
        )

    def get_lane_summary(self, file_path: str, road_id: str | None = None) -> LaneSummaryResponse:
        missing = self._missing_file_response(file_path)
        if missing is not None:
            return LaneSummaryResponse(file_path=file_path, road_id=road_id, roads=[], **missing)
        if road_id not in {None, "1"}:
            return LaneSummaryResponse(
                ok=False,
                file_path=file_path,
                road_id=road_id,
                roads=[],
                warnings=[],
                error=ToolError(code="ROAD_NOT_FOUND", message=f"Road id {road_id} was not found."),
                backend=self.backend_info,
            )
        return LaneSummaryResponse(
            ok=True,
            file_path=file_path,
            road_id=road_id,
            roads=[
                RoadLaneSummary(
                    road_id="1",
                    name="",
                    length_m=100.0,
                    lane_section_count=1,
                    lane_sections=[
                        LaneSectionSummary(
                            s0=0.0,
                            s_end=100.0,
                            length_m=100.0,
                            lane_count=3,
                            driving_lane_count=2,
                            lanes=[
                                LaneSummary(lane_id=-1, type="driving", side="right"),
                                LaneSummary(lane_id=0, type="none", side="center"),
                                LaneSummary(lane_id=1, type="driving", side="left"),
                            ],
                        )
                    ],
                )
            ],
            warnings=[],
            backend=self.backend_info,
        )

    def get_lane_connectivity(
        self, file_path: str, road_id: str | None = None
    ) -> LaneConnectivityResponse:
        missing = self._missing_file_response(file_path)
        if missing is not None:
            return LaneConnectivityResponse(
                file_path=file_path, road_id=road_id, edges=[], **missing
            )
        if road_id not in {None, "1", "2"}:
            return LaneConnectivityResponse(
                ok=False,
                file_path=file_path,
                road_id=road_id,
                edges=[],
                warnings=[],
                error=ToolError(code="ROAD_NOT_FOUND", message=f"Road id {road_id} was not found."),
                backend=self.backend_info,
            )
        edges = [
            LaneConnectivityEdge(
                from_lane=LaneConnectivityEndpoint(
                    road_id="1", lane_section_s0=50.0, lane_id=-1, lane_type="driving"
                ),
                to_lane=LaneConnectivityEndpoint(
                    road_id="2", lane_section_s0=0.0, lane_id=-1, lane_type="driving"
                ),
                connection_type="road_link",
            ),
            LaneConnectivityEdge(
                from_lane=LaneConnectivityEndpoint(
                    road_id="1", lane_section_s0=50.0, lane_id=-2, lane_type="sidewalk"
                ),
                to_lane=LaneConnectivityEndpoint(
                    road_id="2", lane_section_s0=0.0, lane_id=-2, lane_type="sidewalk"
                ),
                connection_type="road_link",
            ),
        ]
        return LaneConnectivityResponse(
            ok=True,
            file_path=file_path,
            road_id=road_id,
            edge_count=len(edges),
            edges=edges,
            warnings=[],
            backend=self.backend_info,
        )

    def find_driving_lanes(
        self, file_path: str, road_id: str | None = None
    ) -> FindDrivingLanesResponse:
        missing = self._missing_file_response(file_path)
        if missing is not None:
            return FindDrivingLanesResponse(
                file_path=file_path, road_id=road_id, lanes=[], **missing
            )
        if road_id not in {None, "1", "2"}:
            return FindDrivingLanesResponse(
                ok=False,
                file_path=file_path,
                road_id=road_id,
                lanes=[],
                warnings=[],
                error=ToolError(code="ROAD_NOT_FOUND", message=f"Road id {road_id} was not found."),
                backend=self.backend_info,
            )
        lanes = [
            DrivingLaneRecord(
                road_id="1",
                lane_section_s0=0.0,
                lane_section_s_end=50.0,
                lane_id=-1,
                side="right",
                length_m=50.0,
            ),
            DrivingLaneRecord(
                road_id="1",
                lane_section_s0=0.0,
                lane_section_s_end=50.0,
                lane_id=1,
                side="left",
                length_m=50.0,
            ),
            DrivingLaneRecord(
                road_id="1",
                lane_section_s0=50.0,
                lane_section_s_end=100.0,
                lane_id=-1,
                side="right",
                length_m=50.0,
            ),
            DrivingLaneRecord(
                road_id="1",
                lane_section_s0=50.0,
                lane_section_s_end=100.0,
                lane_id=1,
                side="left",
                length_m=50.0,
            ),
        ]
        if road_id == "2":
            lanes = []
        return FindDrivingLanesResponse(
            ok=True,
            file_path=file_path,
            road_id=road_id,
            lane_count=len(lanes),
            lanes=lanes,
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
