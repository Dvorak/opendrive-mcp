from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from opendrive_mcp.tools.get_road_geometry_summary import get_road_geometry_summary

try:
    from example_road_tier1_probe import discover_xodr_files
except ModuleNotFoundError:
    from scripts.example_road_tier1_probe import discover_xodr_files


UNSUPPORTED_ERROR_CODES = {
    "UNSUPPORTED_OPENDRIVE_FEATURE",
    "UNSUPPORTED_GEOMETRY",
    "UNSUPPORTED_SCHEMA",
}


def probe_file(path: Path) -> dict[str, Any]:
    run_prefix = "example-road-geometry-" + "-".join(path.with_suffix("").parts[-3:])
    response = get_road_geometry_summary(str(path), run_id=run_prefix)
    payload = response.model_dump(mode="json")
    error_code = (payload.get("error") or {}).get("code")
    road_count = len(payload.get("roads", []))
    geometry_count = sum(road.get("geometry_count", 0) for road in payload.get("roads", []))

    if payload.get("ok") is True and road_count > 0 and geometry_count > 0:
        status = "supported"
        reason = None
    elif error_code in UNSUPPORTED_ERROR_CODES:
        status = "unsupported"
        reason = error_code
    else:
        status = "failed"
        reason = error_code or "EMPTY_GEOMETRY_SUMMARY"

    return {
        "file_path": str(path),
        "tool": "get_road_geometry_summary",
        "status": status,
        "reason": reason,
        "road_count": road_count,
        "geometry_count": geometry_count,
        "response": payload,
    }


def compact_result(result: dict[str, Any]) -> dict[str, Any]:
    response = result["response"]
    return {
        "file_path": result["file_path"],
        "tool": result["tool"],
        "status": result["status"],
        "reason": result["reason"],
        "backend": response["backend"]["name"],
        "road_count": result["road_count"],
        "geometry_count": result["geometry_count"],
        "road_ids": [road["road_id"] for road in response.get("roads", [])],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Probe example_road OpenDRIVE files with get_road_geometry_summary."
    )
    parser.add_argument(
        "road_root",
        nargs="?",
        default="example_road",
        help="Root directory containing example .xodr files.",
    )
    parser.add_argument("--json", action="store_true", help="Emit full JSON results.")
    args = parser.parse_args()

    road_root = Path(args.road_root)
    files = discover_xodr_files(road_root)
    if not files:
        raise SystemExit(f"No .xodr files found under {road_root}")

    results = [probe_file(path) for path in files]
    payload = results if args.json else [compact_result(result) for result in results]
    print(json.dumps(payload, indent=2))

    unsupported = [result for result in results if result["status"] == "unsupported"]
    failed = [result for result in results if result["status"] == "failed"]
    if unsupported:
        unsupported_text = ", ".join(
            f"{result['file_path']} ({result['reason']})" for result in unsupported
        )
        raise SystemExit("Unsupported geometry summary files: " + unsupported_text)
    if failed:
        failed_text = ", ".join(f"{result['file_path']} ({result['reason']})" for result in failed)
        raise SystemExit("Geometry summary probe failed for: " + failed_text)


if __name__ == "__main__":
    main()
