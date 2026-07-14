from __future__ import annotations

import os

from opendrive_mcp.backend.cli_backend import CliBackend
from opendrive_mcp.backend.mock_backend import MockBackend
from opendrive_mcp.backend.models import (
    BackendInfo,
    DrivingLaneRecord,
    FindDrivingLanesResponse,
    JunctionSummaryResponse,
    LaneConnectivityEdge,
    LaneConnectivityEndpoint,
    LaneConnectivityResponse,
    LaneInfo,
    LaneSummaryResponse,
    GetXyzResponse,
    ListLanesResponse,
    ListRoadsResponse,
    MapSummary,
    RoadInfo,
    RoadLinksResponse,
    ToolError,
    ToolResponseBase,
    ValidateBasicResponse,
    ValidationCheck,
)


def get_backend() -> MockBackend | CliBackend:
    selected = os.environ.get("OPENDRIVE_MCP_BACKEND", "cli").strip().lower()
    if selected == "mock":
        return MockBackend()
    return CliBackend()


__all__ = [
    "BackendInfo",
    "CliBackend",
    "DrivingLaneRecord",
    "FindDrivingLanesResponse",
    "JunctionSummaryResponse",
    "LaneConnectivityEdge",
    "LaneConnectivityEndpoint",
    "LaneConnectivityResponse",
    "LaneInfo",
    "LaneSummaryResponse",
    "GetXyzResponse",
    "ListLanesResponse",
    "ListRoadsResponse",
    "MapSummary",
    "MockBackend",
    "RoadInfo",
    "RoadLinksResponse",
    "ToolError",
    "ToolResponseBase",
    "ValidateBasicResponse",
    "ValidationCheck",
    "get_backend",
]
