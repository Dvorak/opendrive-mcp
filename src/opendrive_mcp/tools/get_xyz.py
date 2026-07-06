from __future__ import annotations

from pathlib import Path

from opendrive_mcp.backend import get_backend
from opendrive_mcp.backend.models import GetXyzResponse, ToolError
from opendrive_mcp.trace import TraceLogger


def get_xyz(
    file_path: str,
    road_id: str,
    s: float,
    t: float,
    h: float,
    run_id: str | None = None,
    runs_dir: str | Path = "runs",
) -> GetXyzResponse:
    backend = get_backend()
    if not file_path:
        response = GetXyzResponse(
            ok=False,
            road_id=road_id,
            s=s,
            t=t,
            h=h,
            warnings=[],
            error=ToolError(code="INVALID_FILE_PATH", message="file_path is required."),
            backend=backend.backend_info,
        )
    elif not road_id:
        response = GetXyzResponse(
            ok=False,
            road_id=road_id,
            s=s,
            t=t,
            h=h,
            warnings=[],
            error=ToolError(code="ROAD_NOT_FOUND", message="road_id is required."),
            backend=backend.backend_info,
        )
    else:
        response = backend.get_xyz(file_path, road_id, s, t, h)
    TraceLogger(run_id=run_id, runs_dir=runs_dir).write(
        tool_name="get_xyz",
        arguments={"file_path": file_path, "road_id": road_id, "s": s, "t": t, "h": h},
        response=response,
    )
    return response
