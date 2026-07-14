from __future__ import annotations

from pathlib import Path

from opendrive_mcp.backend import get_backend
from opendrive_mcp.backend.models import LaneSummaryResponse, ToolError
from opendrive_mcp.trace import TraceLogger


def get_lane_summary(
    file_path: str,
    road_id: str | None = None,
    run_id: str | None = None,
    runs_dir: str | Path = "runs",
) -> LaneSummaryResponse:
    backend = get_backend()
    if not file_path:
        response = LaneSummaryResponse(
            ok=False,
            file_path=file_path,
            road_id=road_id,
            roads=[],
            warnings=[],
            error=ToolError(code="INVALID_FILE_PATH", message="file_path is required."),
            backend=backend.backend_info,
        )
    else:
        response = backend.get_lane_summary(file_path, road_id)
    TraceLogger(run_id=run_id, runs_dir=runs_dir).write(
        tool_name="get_lane_summary",
        arguments={"file_path": file_path, "road_id": road_id},
        response=response,
    )
    return response
