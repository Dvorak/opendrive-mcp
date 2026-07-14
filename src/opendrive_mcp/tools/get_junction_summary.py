from __future__ import annotations

from pathlib import Path

from opendrive_mcp.backend import get_backend
from opendrive_mcp.backend.models import JunctionSummaryResponse, ToolError
from opendrive_mcp.trace import TraceLogger


def get_junction_summary(
    file_path: str,
    junction_id: str | None = None,
    run_id: str | None = None,
    runs_dir: str | Path = "runs",
) -> JunctionSummaryResponse:
    backend = get_backend()
    if not file_path:
        response = JunctionSummaryResponse(
            ok=False,
            file_path=file_path,
            junction_id=junction_id,
            junctions=[],
            warnings=[],
            error=ToolError(code="INVALID_FILE_PATH", message="file_path is required."),
            backend=backend.backend_info,
        )
    else:
        response = backend.get_junction_summary(file_path, junction_id)
    TraceLogger(run_id=run_id, runs_dir=runs_dir).write(
        tool_name="get_junction_summary",
        arguments={"file_path": file_path, "junction_id": junction_id},
        response=response,
    )
    return response
