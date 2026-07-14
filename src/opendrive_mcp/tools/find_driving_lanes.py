from __future__ import annotations

from pathlib import Path

from opendrive_mcp.backend import get_backend
from opendrive_mcp.backend.models import FindDrivingLanesResponse, ToolError
from opendrive_mcp.trace import TraceLogger


def find_driving_lanes(
    file_path: str,
    road_id: str | None = None,
    *,
    run_id: str | None = None,
    runs_dir: str | Path = "runs",
) -> FindDrivingLanesResponse:
    backend = get_backend()
    if not file_path:
        response = FindDrivingLanesResponse(
            ok=False,
            file_path=file_path,
            road_id=road_id,
            lanes=[],
            warnings=[],
            error=ToolError(code="INVALID_FILE_PATH", message="file_path is required."),
            backend=backend.backend_info,
        )
    else:
        response = backend.find_driving_lanes(file_path, road_id)
    TraceLogger(run_id=run_id, runs_dir=runs_dir).write(
        tool_name="find_driving_lanes",
        arguments={"file_path": file_path, "road_id": road_id},
        response=response,
    )
    return response
