from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any, TypeVar

from pydantic import ValidationError

from opendrive_mcp.backend.models import (
    BackendInfo,
    FindDrivingLanesResponse,
    JunctionSummaryResponse,
    LaneConnectivityResponse,
    LaneSummaryResponse,
    ListLanesResponse,
    ListRoadsResponse,
    GetXyzResponse,
    MapSummary,
    RoadGeometrySummaryResponse,
    RoadLinksResponse,
    ToolError,
    ToolResponseBase,
    ValidateBasicResponse,
)
from opendrive_mcp.trace.logger import file_sha256


_ResponseT = TypeVar("_ResponseT", bound=ToolResponseBase)


class CliBackend:
    """Adapter for pageldev/libOpenDRIVE-backed C++ CLI tools."""

    backend_info = BackendInfo(
        name="libOpenDRIVE",
        mode="cli",
        source="pageldev/libOpenDRIVE",
        commit="unknown",
    )

    def summarize_map(self, file_path: str) -> MapSummary:
        payload = self._run_json("odr-summary", [file_path])
        if payload.get("ok") is True and payload.get("file_hash") is None:
            payload["file_hash"] = file_sha256(file_path)
        return MapSummary.model_validate(payload)

    def list_roads(self, file_path: str) -> ListRoadsResponse:
        return ListRoadsResponse.model_validate(self._run_json("odr-list-roads", [file_path]))

    def get_road_geometry_summary(self, file_path: str, road_id: str | None = None) -> RoadGeometrySummaryResponse:
        args = [file_path]
        if road_id is not None:
            args.append(road_id)
        payload = self._run_json("odr-road-geometry-summary", args)
        payload.setdefault("file_path", file_path)
        payload.setdefault("road_id", road_id)
        return RoadGeometrySummaryResponse.model_validate(payload)

    def get_road_links(self, file_path: str, road_id: str | None = None) -> RoadLinksResponse:
        args = [file_path]
        if road_id is not None:
            args.append(road_id)
        payload = self._run_json("odr-road-links", args)
        payload.setdefault("file_path", file_path)
        payload.setdefault("road_id", road_id)
        return RoadLinksResponse.model_validate(payload)

    def get_junction_summary(
        self, file_path: str, junction_id: str | None = None
    ) -> JunctionSummaryResponse:
        args = [file_path]
        if junction_id is not None:
            args.append(junction_id)
        payload = self._run_json("odr-junction-summary", args)
        payload.setdefault("file_path", file_path)
        payload.setdefault("junction_id", junction_id)
        return JunctionSummaryResponse.model_validate(payload)

    def get_lane_summary(self, file_path: str, road_id: str | None = None) -> LaneSummaryResponse:
        args = [file_path]
        if road_id is not None:
            args.append(road_id)
        payload = self._run_json("odr-lane-summary", args)
        payload.setdefault("file_path", file_path)
        payload.setdefault("road_id", road_id)
        return LaneSummaryResponse.model_validate(payload)

    def get_lane_connectivity(
        self, file_path: str, road_id: str | None = None
    ) -> LaneConnectivityResponse:
        args = [file_path]
        if road_id is not None:
            args.append(road_id)
        payload = self._run_json("odr-lane-connectivity", args)
        payload.setdefault("file_path", file_path)
        payload.setdefault("road_id", road_id)
        return self._validate_response(
            LaneConnectivityResponse,
            payload,
            "odr-lane-connectivity",
            file_path=file_path,
            road_id=road_id,
        )

    def find_driving_lanes(
        self, file_path: str, road_id: str | None = None
    ) -> FindDrivingLanesResponse:
        args = [file_path]
        if road_id is not None:
            args.append(road_id)
        payload = self._run_json("odr-find-driving-lanes", args)
        payload.setdefault("file_path", file_path)
        payload.setdefault("road_id", road_id)
        return self._validate_response(
            FindDrivingLanesResponse,
            payload,
            "odr-find-driving-lanes",
            file_path=file_path,
            road_id=road_id,
        )

    def list_lanes(self, file_path: str, road_id: str) -> ListLanesResponse:
        payload = self._run_json("odr-list-lanes", [file_path, road_id])
        if "road_id" not in payload:
            payload["road_id"] = road_id
        return ListLanesResponse.model_validate(payload)

    def get_xyz(self, file_path: str, road_id: str, s: float, t: float, h: float) -> GetXyzResponse:
        payload = self._run_json("odr-get-xyz", [file_path, road_id, str(s), str(t), str(h)])
        payload.setdefault("road_id", road_id)
        payload.setdefault("s", s)
        payload.setdefault("t", t)
        payload.setdefault("h", h)
        return GetXyzResponse.model_validate(payload)

    def validate_basic(self, file_path: str) -> ValidateBasicResponse:
        return ValidateBasicResponse.model_validate(self._run_json("odr-validate-basic", [file_path]))

    def _validate_response(
        self,
        response_type: type[_ResponseT],
        payload: dict[str, Any],
        executable_name: str,
        *,
        file_path: str,
        road_id: str | None,
    ) -> _ResponseT:
        try:
            return response_type.model_validate(payload)
        except ValidationError as exc:
            error_payload = self._error_payload(
                "BACKEND_OUTPUT_INVALID",
                f"Invalid output from {executable_name}: {exc}",
            )
            error_payload["file_path"] = file_path
            error_payload["road_id"] = road_id
            return response_type.model_validate(error_payload)

    def _run_json(self, executable_name: str, args: list[str]) -> dict[str, Any]:
        executable = self._find_executable(executable_name)
        if executable is None:
            return self._error_payload(
                "BACKEND_EXECUTION_FAILED",
                f"{executable_name} executable not found. Build the C++ backend tools first.",
            )

        try:
            completed = subprocess.run(
                [str(executable), *args],
                check=False,
                capture_output=True,
                text=True,
                timeout=30,
            )
        except OSError as exc:
            return self._error_payload("BACKEND_EXECUTION_FAILED", str(exc))
        except subprocess.TimeoutExpired:
            return self._error_payload("BACKEND_EXECUTION_FAILED", f"{executable_name} timed out.")

        stdout = completed.stdout.strip()
        if not stdout:
            message = completed.stderr.strip() or f"{executable_name} produced no JSON output."
            return self._error_payload("BACKEND_OUTPUT_INVALID", message)

        try:
            payload = json.loads(stdout)
        except json.JSONDecodeError as exc:
            return self._error_payload("BACKEND_OUTPUT_INVALID", f"Invalid JSON from {executable_name}: {exc}")

        if not isinstance(payload, dict):
            return self._error_payload("BACKEND_OUTPUT_INVALID", f"{executable_name} returned non-object JSON.")

        payload.setdefault("warnings", [])
        payload.setdefault("backend", self.backend_info.model_dump(mode="json"))
        if payload.get("ok") is False and payload.get("error") is None:
            payload["error"] = ToolError(
                code="BACKEND_EXECUTION_FAILED",
                message=completed.stderr.strip() or f"{executable_name} failed.",
            ).model_dump(mode="json")
        return payload

    def _find_executable(self, executable_name: str) -> Path | None:
        executable_file = executable_name + (".exe" if os.name == "nt" else "")
        if os.environ.get("OPENDRIVE_MCP_CLI_DIR"):
            search_dirs = [Path(os.environ["OPENDRIVE_MCP_CLI_DIR"])]
        else:
            cwd = Path.cwd()
            search_dirs = [
                cwd / "build" / "cpp" / "opendrive_tools",
                cwd / "build",
                cwd / "cmake-build-debug" / "cpp" / "opendrive_tools",
            ]

        for directory in search_dirs:
            candidate = directory / executable_file
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return candidate
        return None

    def _error_payload(self, code: str, message: str) -> dict[str, Any]:
        return {
            "ok": False,
            "warnings": [],
            "error": ToolError(code=code, message=message).model_dump(mode="json"),
            "backend": self.backend_info.model_dump(mode="json"),
        }
