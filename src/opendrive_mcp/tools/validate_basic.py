from __future__ import annotations

from pathlib import Path

from opendrive_mcp.backend import get_backend
from opendrive_mcp.backend.models import ToolError, ValidateBasicResponse
from opendrive_mcp.trace import TraceLogger


def validate_basic(
    file_path: str,
    run_id: str | None = None,
    runs_dir: str | Path = "runs",
) -> ValidateBasicResponse:
    backend = get_backend()
    if not file_path:
        response = ValidateBasicResponse(
            ok=False,
            valid=False,
            warnings=[],
            error=ToolError(code="INVALID_FILE_PATH", message="file_path is required."),
            backend=backend.backend_info,
        )
    else:
        response = backend.validate_basic(file_path)
    TraceLogger(run_id=run_id, runs_dir=runs_dir).write(
        tool_name="validate_basic",
        arguments={"file_path": file_path},
        response=response,
    )
    return response
