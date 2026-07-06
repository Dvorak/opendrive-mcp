from __future__ import annotations

from pathlib import Path

from opendrive_mcp.backend import get_backend
from opendrive_mcp.backend.models import ListLanesResponse, ToolError
from opendrive_mcp.trace import TraceLogger


def list_lanes(
    file_path: str,
    road_id: str,
    run_id: str | None = None,
    runs_dir: str | Path = "runs",
) -> ListLanesResponse:
    backend = get_backend()
    if not file_path:
        response = ListLanesResponse(
            ok=False,
            road_id=road_id,
            warnings=[],
            error=ToolError(code="INVALID_FILE_PATH", message="file_path is required."),
            backend=backend.backend_info,
        )
    elif not road_id:
        response = ListLanesResponse(
            ok=False,
            road_id=road_id,
            warnings=[],
            error=ToolError(code="ROAD_NOT_FOUND", message="road_id is required."),
            backend=backend.backend_info,
        )
    else:
        response = backend.list_lanes(file_path, road_id)
    TraceLogger(run_id=run_id, runs_dir=runs_dir).write(
        tool_name="list_lanes",
        arguments={"file_path": file_path, "road_id": road_id},
        response=response,
    )
    return response
