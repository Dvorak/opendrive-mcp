from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from opendrive_mcp.backend.models import BackendInfo


class TraceGitInfo(BaseModel):
    commit: str = "unknown"


class TraceOutput(BaseModel):
    ok: bool


class TraceRecord(BaseModel):
    timestamp: datetime
    run_id: str
    tool_name: str
    arguments: dict[str, Any]
    input_file_hash: str | None = None
    output: TraceOutput
    artifacts: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[dict[str, str]] = Field(default_factory=list)
    backend: BackendInfo
    git: TraceGitInfo = Field(default_factory=TraceGitInfo)
