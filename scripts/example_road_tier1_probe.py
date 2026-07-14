from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from opendrive_mcp.tools.get_xyz import get_xyz
from opendrive_mcp.tools.list_lanes import list_lanes
from opendrive_mcp.tools.list_roads import list_roads
from opendrive_mcp.tools.summarize_map import summarize_map
from opendrive_mcp.tools.validate_basic import validate_basic


def discover_xodr_files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*.xodr") if path.is_file())


def probe_file(path: Path) -> dict[str, Any]:
    run_prefix = "example-road-" + "-".join(path.with_suffix("").parts[-3:])
    validation = validate_basic(str(path), run_id=f"{run_prefix}-validate")
    summary = summarize_map(str(path), run_id=f"{run_prefix}-summary")
    roads = list_roads(str(path), run_id=f"{run_prefix}-roads")

    first_road_id = roads.roads[0].road_id if roads.ok and roads.roads else None
    lanes = None
    xyz = None
    if first_road_id is not None:
        lanes = list_lanes(str(path), first_road_id, run_id=f"{run_prefix}-lanes")
        xyz = get_xyz(str(path), first_road_id, 1.0, 0.0, 0.0, run_id=f"{run_prefix}-xyz")

    return {
        "file_path": str(path),
        "validate_basic": validation.model_dump(mode="json"),
        "summarize_map": summary.model_dump(mode="json"),
        "list_roads": roads.model_dump(mode="json"),
        "first_road_probe": {
            "road_id": first_road_id,
            "list_lanes": lanes.model_dump(mode="json") if lanes is not None else None,
            "get_xyz": xyz.model_dump(mode="json") if xyz is not None else None,
        },
    }


def compact_result(result: dict[str, Any]) -> dict[str, Any]:
    lanes_payload = result["first_road_probe"]["list_lanes"]
    xyz_payload = result["first_road_probe"]["get_xyz"]
    return {
        "file_path": result["file_path"],
        "validate_ok": result["validate_basic"]["ok"],
        "valid": result["validate_basic"]["valid"],
        "backend": result["validate_basic"]["backend"]["name"],
        "road_count": result["summarize_map"]["road_count"],
        "junction_count": result["summarize_map"]["junction_count"],
        "total_length_m": result["summarize_map"]["total_length_m"],
        "road_ids": [road["road_id"] for road in result["list_roads"]["roads"]],
        "first_road_id": result["first_road_probe"]["road_id"],
        "first_road_lanes": [
            [lane["lane_id"], lane["type"], lane["side"]]
            for lane in (lanes_payload or {}).get("lanes", [])
        ],
        "first_road_xyz_ok": None if xyz_payload is None else xyz_payload["ok"],
        "first_road_xyz": None
        if xyz_payload is None
        else [xyz_payload["x"], xyz_payload["y"], xyz_payload["z"]],
    }


def _has_failed_tier1_probe(result: dict[str, Any]) -> bool:
    first_road_probe = result["first_road_probe"]
    lanes_payload = first_road_probe["list_lanes"]
    xyz_payload = first_road_probe["get_xyz"]
    return (
        result["validate_basic"]["ok"] is not True
        or result["validate_basic"]["valid"] is not True
        or result["summarize_map"]["ok"] is not True
        or result["list_roads"]["ok"] is not True
        or first_road_probe["road_id"] is None
        or lanes_payload is None
        or lanes_payload["ok"] is not True
        or xyz_payload is None
        or xyz_payload["ok"] is not True
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Probe example_road OpenDRIVE files with current Tier 1 tools."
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

    failed_files = [result["file_path"] for result in results if _has_failed_tier1_probe(result)]
    if failed_files:
        raise SystemExit("Tier 1 probe failed for: " + ", ".join(failed_files))


if __name__ == "__main__":
    main()
