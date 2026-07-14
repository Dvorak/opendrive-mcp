from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

from opendrive_mcp.tools.get_junction_summary import get_junction_summary
from opendrive_mcp.tools.get_lane_summary import get_lane_summary
from opendrive_mcp.tools.get_road_links import get_road_links
from opendrive_mcp.tools.list_roads import list_roads
from opendrive_mcp.tools.summarize_map import summarize_map

try:
    from example_road_tier1_probe import discover_xodr_files
except ModuleNotFoundError:
    from scripts.example_road_tier1_probe import discover_xodr_files


PHASE_B_TOOLS = ("get_road_links", "get_junction_summary", "get_lane_summary")
UNSUPPORTED_ERROR_CODES: dict[str, set[str]] = {tool: set() for tool in PHASE_B_TOOLS}


def classify_result(
    tool: str,
    payload: dict[str, Any],
    *,
    expected_road_ids: list[str] | None,
    expected_road_lengths: dict[str, float] | None,
    expected_junction_count: int | None,
) -> dict[str, str | None]:
    if payload.get("ok") is not True:
        error = payload.get("error") or {}
        code = str(error.get("code") or "TOOL_FAILED")
        reason = str(error.get("message") or "").strip()
        if code in UNSUPPORTED_ERROR_CODES.get(tool, set()) and reason:
            return {"status": "unsupported", "reason": f"{code}: {reason}"}
        return {"status": "failed", "reason": code}

    if (payload.get("backend") or {}).get("name") != "libOpenDRIVE":
        return {"status": "failed", "reason": "NON_REAL_BACKEND"}
    if (
        expected_road_ids is None
        or expected_road_lengths is None
        or expected_junction_count is None
    ):
        return {"status": "failed", "reason": "BASELINE_FAILED"}

    if tool == "get_road_links":
        roads = payload.get("roads")
        if not isinstance(roads, list) or not roads:
            return {"status": "failed", "reason": "EMPTY_ROAD_LINKS"}
        if [road.get("road_id") for road in roads] != expected_road_ids:
            return {"status": "failed", "reason": "ROAD_ID_MISMATCH"}
        for road in roads:
            for key in ("predecessor", "successor"):
                target = road.get(key)
                if target is None:
                    continue
                if (
                    target.get("element_type") not in {"road", "junction"}
                    or not target.get("element_id")
                    or target.get("contact_point") not in {None, "start", "end"}
                ):
                    return {"status": "failed", "reason": "INVALID_ROAD_LINKS"}
            neighbors = road.get("neighbors")
            if not isinstance(neighbors, list) or any(
                not neighbor.get("road_id")
                or not neighbor.get("side")
                or not neighbor.get("direction")
                for neighbor in neighbors
            ):
                return {"status": "failed", "reason": "INVALID_ROAD_LINKS"}
    elif tool == "get_junction_summary":
        junctions = payload.get("junctions")
        if not isinstance(junctions, list):
            return {"status": "failed", "reason": "INVALID_JUNCTION_SUMMARY"}
        if len(junctions) != expected_junction_count:
            return {"status": "failed", "reason": "JUNCTION_COUNT_MISMATCH"}
        junction_ids = [junction.get("junction_id") for junction in junctions]
        if any(not junction_id for junction_id in junction_ids) or len(set(junction_ids)) != len(
            junction_ids
        ):
            return {"status": "failed", "reason": "INVALID_JUNCTION_SUMMARY"}
        if any(
            junction.get("connection_count") != len(junction.get("connections", []))
            for junction in junctions
        ):
            return {"status": "failed", "reason": "INVALID_CONNECTION_COUNT"}
    elif tool == "get_lane_summary":
        roads = payload.get("roads")
        if not isinstance(roads, list) or not roads:
            return {"status": "failed", "reason": "EMPTY_LANE_SUMMARY"}
        if [road.get("road_id") for road in roads] != expected_road_ids:
            return {"status": "failed", "reason": "ROAD_ID_MISMATCH"}
        for road in roads:
            sections = road.get("lane_sections")
            if not isinstance(sections, list) or not sections:
                return {"status": "failed", "reason": "EMPTY_LANE_SECTIONS"}
            if road.get("lane_section_count") != len(sections):
                return {"status": "failed", "reason": "INVALID_LANE_SECTION_COUNT"}
            road_length = expected_road_lengths[road["road_id"]]
            if not math.isclose(road.get("length_m", -1), road_length, abs_tol=1e-6):
                return {"status": "failed", "reason": "ROAD_LENGTH_MISMATCH"}
            starts = [section.get("s0") for section in sections]
            if starts != sorted(starts) or len(set(starts)) != len(starts):
                return {"status": "failed", "reason": "INVALID_LANE_SECTION_ORDER"}
            if not math.isclose(starts[0], 0.0, abs_tol=1e-6):
                return {"status": "failed", "reason": "INVALID_LANE_SECTION_RANGE"}
            for index, section in enumerate(sections):
                lanes = section.get("lanes")
                if not isinstance(lanes, list) or section.get("lane_count") != len(lanes):
                    return {"status": "failed", "reason": "INVALID_LANE_COUNT"}
                s0 = section.get("s0")
                s_end = section.get("s_end")
                if not isinstance(s0, (int, float)) or not isinstance(s_end, (int, float)):
                    return {"status": "failed", "reason": "INVALID_LANE_SECTION_RANGE"}
                expected_end = sections[index + 1]["s0"] if index + 1 < len(sections) else road_length
                if s_end < s0 or not math.isclose(s_end, expected_end, abs_tol=1e-6):
                    return {"status": "failed", "reason": "INVALID_LANE_SECTION_RANGE"}
                if not math.isclose(section.get("length_m", -1), s_end - s0, abs_tol=1e-6):
                    return {"status": "failed", "reason": "INVALID_LANE_SECTION_LENGTH"}
                lane_ids = [lane.get("lane_id") for lane in lanes]
                if lane_ids != sorted(lane_ids) or len(set(lane_ids)) != len(lane_ids):
                    return {"status": "failed", "reason": "INVALID_LANE_ORDER"}
                if 0 not in lane_ids:
                    return {"status": "failed", "reason": "MISSING_CENTER_LANE"}
                driving_count = sum(lane.get("type") == "driving" for lane in lanes)
                if section.get("driving_lane_count") != driving_count:
                    return {"status": "failed", "reason": "INVALID_DRIVING_LANE_COUNT"}
    else:
        return {"status": "failed", "reason": "UNKNOWN_TOOL"}

    return {"status": "supported", "reason": None}


def probe_file(path: Path) -> list[dict[str, Any]]:
    run_prefix = "example-road-phase-b-" + "-".join(path.with_suffix("").parts[-3:])
    roads_baseline = list_roads(str(path), run_id=f"{run_prefix}-baseline-roads")
    summary_baseline = summarize_map(str(path), run_id=f"{run_prefix}-baseline-summary")
    roads_baseline_payload = roads_baseline.model_dump(mode="json")
    summary_baseline_payload = summary_baseline.model_dump(mode="json")
    expected_road_ids = (
        [road["road_id"] for road in roads_baseline_payload["roads"]]
        if roads_baseline_payload["ok"]
        else None
    )
    expected_road_lengths = (
        {road["road_id"]: road["length_m"] for road in roads_baseline_payload["roads"]}
        if roads_baseline_payload["ok"]
        else None
    )
    expected_junction_count = (
        summary_baseline_payload["junction_count"] if summary_baseline_payload["ok"] else None
    )
    responses = {
        "get_road_links": get_road_links(str(path), run_id=f"{run_prefix}-road-links"),
        "get_junction_summary": get_junction_summary(
            str(path), run_id=f"{run_prefix}-junction-summary"
        ),
        "get_lane_summary": get_lane_summary(str(path), run_id=f"{run_prefix}-lane-summary"),
    }

    results = []
    for tool in PHASE_B_TOOLS:
        payload = responses[tool].model_dump(mode="json")
        classification = classify_result(
            tool,
            payload,
            expected_road_ids=expected_road_ids,
            expected_road_lengths=expected_road_lengths,
            expected_junction_count=expected_junction_count,
        )
        results.append(
            {
                "file_path": str(path),
                "tool": tool,
                **classification,
                "response": payload,
            }
        )
    return results


def compact_result(result: dict[str, Any]) -> dict[str, Any]:
    response = result["response"]
    roads = response.get("roads", [])
    junctions = response.get("junctions")
    sections = [section for road in roads for section in road.get("lane_sections", [])]
    return {
        "file_path": result["file_path"],
        "tool": result["tool"],
        "status": result["status"],
        "reason": result["reason"],
        "backend": (response.get("backend") or {}).get("name"),
        "road_count": len(roads),
        "junction_count": None if junctions is None else len(junctions),
        "lane_section_count": sum(road.get("lane_section_count", 0) for road in roads),
        "driving_lane_count": sum(section.get("driving_lane_count", 0) for section in sections),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Probe every example road with the Phase B road summary tools."
    )
    parser.add_argument(
        "road_root",
        nargs="?",
        default="example_road",
        help="Root directory containing example .xodr files.",
    )
    parser.add_argument("--json", action="store_true", help="Emit full JSON results.")
    args = parser.parse_args()

    files = discover_xodr_files(Path(args.road_root))
    if not files:
        raise SystemExit(f"No .xodr files found under {args.road_root}")

    results = [result for path in files for result in probe_file(path)]
    output = results if args.json else [compact_result(result) for result in results]
    print(json.dumps(output, indent=2))

    failed = [
        f"{result['file_path']}:{result['tool']} ({result['reason']})"
        for result in results
        if result["status"] == "failed"
    ]
    if failed:
        raise SystemExit("Phase B corpus probe failed for: " + ", ".join(failed))


if __name__ == "__main__":
    main()
