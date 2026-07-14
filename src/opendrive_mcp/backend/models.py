from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ToolError(BaseModel):
    code: str
    message: str


class BackendInfo(BaseModel):
    name: str
    mode: str = "mock"
    source: str
    commit: str = "unknown"


class ToolResponseBase(BaseModel):
    ok: bool
    warnings: list[str] = Field(default_factory=list)
    error: ToolError | None = None
    backend: BackendInfo


class RoadInfo(BaseModel):
    road_id: str
    name: str = ""
    length_m: float
    junction_id: str = "-1"


class RoadGeometrySegment(BaseModel):
    type: str
    s0: float
    length_m: float
    x0: float
    y0: float
    hdg_rad: float
    curvature: float | None = None
    curv_start: float | None = None
    curv_end: float | None = None


class RoadGeometrySummary(BaseModel):
    road_id: str
    name: str = ""
    length_m: float
    junction_id: str = "-1"
    geometry_count: int = 0
    geometries: list[RoadGeometrySegment] = Field(default_factory=list)


class RoadLinkTarget(BaseModel):
    element_type: Literal["road", "junction"]
    element_id: str
    contact_point: Literal["start", "end"] | None = None


class RoadNeighborInfo(BaseModel):
    road_id: str
    side: str
    direction: str


class RoadLinksSummary(BaseModel):
    road_id: str
    predecessor: RoadLinkTarget | None = None
    successor: RoadLinkTarget | None = None
    neighbors: list[RoadNeighborInfo] = Field(default_factory=list)


class JunctionLaneLinkSummary(BaseModel):
    from_lane_id: int
    to_lane_id: int


class JunctionConnectionSummary(BaseModel):
    connection_id: str
    incoming_road_id: str
    connecting_road_id: str
    contact_point: Literal["start", "end"] | None = None
    lane_links: list[JunctionLaneLinkSummary] = Field(default_factory=list)


class JunctionPrioritySummary(BaseModel):
    high_road_id: str
    low_road_id: str


class JunctionControllerSummary(BaseModel):
    controller_id: str
    type: str
    sequence: int


class JunctionSummary(BaseModel):
    junction_id: str
    name: str = ""
    connection_count: int = 0
    connections: list[JunctionConnectionSummary] = Field(default_factory=list)
    priorities: list[JunctionPrioritySummary] = Field(default_factory=list)
    controllers: list[JunctionControllerSummary] = Field(default_factory=list)


class LaneSummary(BaseModel):
    lane_id: int
    type: str
    side: Literal["left", "center", "right"]
    level: bool = False
    predecessor_lane_id: int | None = None
    successor_lane_id: int | None = None


class LaneSectionSummary(BaseModel):
    s0: float
    s_end: float
    length_m: float
    lane_count: int = 0
    driving_lane_count: int = 0
    lanes: list[LaneSummary] = Field(default_factory=list)


class RoadLaneSummary(BaseModel):
    road_id: str
    name: str = ""
    length_m: float
    lane_section_count: int = 0
    lane_sections: list[LaneSectionSummary] = Field(default_factory=list)


class LaneInfo(BaseModel):
    lane_id: int
    type: str
    side: str


class LaneConnectivityEndpoint(BaseModel):
    model_config = ConfigDict(strict=True)

    road_id: str
    lane_section_s0: float
    lane_id: int
    lane_type: str


class LaneConnectivityEdge(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_lane: LaneConnectivityEndpoint = Field(alias="from")
    to_lane: LaneConnectivityEndpoint = Field(alias="to")
    connection_type: Literal["same_road", "road_link", "junction"]


class DrivingLaneRecord(BaseModel):
    model_config = ConfigDict(strict=True)

    road_id: str
    road_name: str = ""
    junction_id: str | None = None
    lane_section_s0: float
    lane_section_s_end: float
    lane_id: int
    lane_type: Literal["driving"] = "driving"
    side: Literal["left", "right"]
    length_m: float


class MapSummary(ToolResponseBase):
    file_path: str | None = None
    file_hash: str | None = None
    road_count: int = 0
    junction_count: int = 0
    total_length_m: float = 0.0


class ListRoadsResponse(ToolResponseBase):
    roads: list[RoadInfo] = Field(default_factory=list)


class RoadGeometrySummaryResponse(ToolResponseBase):
    file_path: str | None = None
    road_id: str | None = None
    roads: list[RoadGeometrySummary] = Field(default_factory=list)


class RoadLinksResponse(ToolResponseBase):
    file_path: str | None = None
    road_id: str | None = None
    roads: list[RoadLinksSummary] = Field(default_factory=list)


class JunctionSummaryResponse(ToolResponseBase):
    file_path: str | None = None
    junction_id: str | None = None
    junctions: list[JunctionSummary] = Field(default_factory=list)


class LaneSummaryResponse(ToolResponseBase):
    file_path: str | None = None
    road_id: str | None = None
    roads: list[RoadLaneSummary] = Field(default_factory=list)


class LaneConnectivityResponse(ToolResponseBase):
    ok: bool = Field(strict=True)
    file_path: str | None = None
    road_id: str | None = None
    edge_count: int = Field(default=0, ge=0, strict=True)
    edges: list[LaneConnectivityEdge] = Field(default_factory=list, strict=True)

    @model_validator(mode="before")
    @classmethod
    def require_explicit_success_fields(cls, data: Any) -> Any:
        if isinstance(data, dict) and data.get("ok") is True:
            missing = [field for field in ("edge_count", "edges") if field not in data]
            if missing:
                raise ValueError(
                    "successful lane connectivity response is missing: " + ", ".join(missing)
                )
        return data

    @model_validator(mode="after")
    def require_matching_edge_count(self) -> LaneConnectivityResponse:
        if self.ok and self.edge_count != len(self.edges):
            raise ValueError("edge_count must equal the number of edges")
        return self


class FindDrivingLanesResponse(ToolResponseBase):
    ok: bool = Field(strict=True)
    file_path: str | None = None
    road_id: str | None = None
    lane_count: int = Field(default=0, ge=0, strict=True)
    lanes: list[DrivingLaneRecord] = Field(default_factory=list, strict=True)

    @model_validator(mode="before")
    @classmethod
    def require_explicit_success_fields(cls, data: Any) -> Any:
        if isinstance(data, dict) and data.get("ok") is True:
            missing = [field for field in ("lane_count", "lanes") if field not in data]
            if missing:
                raise ValueError(
                    "successful driving-lane response is missing: " + ", ".join(missing)
                )
        return data

    @model_validator(mode="after")
    def require_matching_lane_count(self) -> FindDrivingLanesResponse:
        if self.ok and self.lane_count != len(self.lanes):
            raise ValueError("lane_count must equal the number of lanes")
        return self


class ListLanesResponse(ToolResponseBase):
    road_id: str
    lanes: list[LaneInfo] = Field(default_factory=list)


class GetXyzResponse(ToolResponseBase):
    road_id: str
    s: float
    t: float
    h: float
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0


class ValidationCheck(BaseModel):
    name: str
    passed: bool
    message: str | None = None


class ValidateBasicResponse(ToolResponseBase):
    valid: bool = False
    checks: list[ValidationCheck] = Field(default_factory=list)


JsonObject = dict[str, Any]
