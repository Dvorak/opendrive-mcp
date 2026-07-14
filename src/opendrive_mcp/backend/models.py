from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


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


class LaneInfo(BaseModel):
    lane_id: int
    type: str
    side: str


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
