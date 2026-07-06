from __future__ import annotations

import hashlib
import json
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from opendrive_mcp.backend.models import ToolResponseBase
from opendrive_mcp.trace.schema import TraceGitInfo, TraceOutput, TraceRecord


def new_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"{stamp}-{uuid.uuid4().hex[:6]}"


def file_sha256(file_path: str) -> str | None:
    path = Path(file_path)
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def git_commit() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            timeout=2,
        )
    except Exception:
        return "unknown"
    return result.stdout.strip() or "unknown"


class TraceLogger:
    def __init__(self, run_id: str | None = None, runs_dir: str | Path = "runs") -> None:
        self.run_id = run_id or new_run_id()
        self.runs_dir = Path(runs_dir)
        self.run_dir = self.runs_dir / self.run_id
        self.trace_file = self.run_dir / "trace.jsonl"

    def write(
        self,
        *,
        tool_name: str,
        arguments: dict[str, Any],
        response: ToolResponseBase,
        artifacts: list[str] | None = None,
    ) -> None:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        error_items = []
        if response.error is not None:
            error_items.append(response.error.model_dump())
        record = TraceRecord(
            timestamp=datetime.now(timezone.utc),
            run_id=self.run_id,
            tool_name=tool_name,
            arguments=arguments,
            input_file_hash=file_sha256(str(arguments.get("file_path", ""))),
            output=TraceOutput(ok=response.ok),
            artifacts=artifacts or [],
            warnings=response.warnings,
            errors=error_items,
            backend=response.backend,
            git=TraceGitInfo(commit=git_commit()),
        )
        line = json.dumps(record.model_dump(mode="json"), separators=(",", ":"))
        with self.trace_file.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
