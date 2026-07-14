from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

from opendrive_mcp.tools.find_driving_lanes import find_driving_lanes
from opendrive_mcp.tools.get_junction_summary import get_junction_summary
from opendrive_mcp.tools.get_lane_connectivity import get_lane_connectivity
from opendrive_mcp.tools.get_lane_summary import get_lane_summary
from opendrive_mcp.tools.get_road_links import get_road_links
from opendrive_mcp.tools.list_roads import list_roads
from opendrive_mcp.tools.summarize_map import summarize_map

try:
    from example_road_tier1_probe import discover_xodr_files
except ModuleNotFoundError:
    from scripts.example_road_tier1_probe import discover_xodr_files


PHASE_B_TOOLS = (
    "get_road_links",
    "get_junction_summary",
    "get_lane_summary",
    "get_lane_connectivity",
    "find_driving_lanes",
)
UNSUPPORTED_ERROR_CODES: dict[str, set[str]] = {tool: set() for tool in PHASE_B_TOOLS}
LaneKey = tuple[str, float, int]
ConnectivityEdgeKey = tuple[str, float, int, str, str, float, int, str, str]


class ConnectivityBaselineError(ValueError):
    pass


def lane_key(record: dict[str, Any]) -> tuple[str, float, int] | None:
    road_id = record.get("road_id")
    lane_section_s0 = record.get("lane_section_s0")
    lane_id = record.get("lane_id")
    if not isinstance(road_id, str) or not isinstance(lane_section_s0, (int, float)):
        return None
    if not isinstance(lane_id, int):
        return None
    return (road_id, float(lane_section_s0), lane_id)


def build_lane_baselines(
    payload: dict[str, Any],
) -> tuple[dict[LaneKey, dict[str, Any]], set[LaneKey]]:
    lane_by_key: dict[LaneKey, dict[str, Any]] = {}
    driving_lane_keys: set[LaneKey] = set()
    for road in payload["roads"]:
        for section in road["lane_sections"]:
            for lane in section["lanes"]:
                key = (road["road_id"], float(section["s0"]), lane["lane_id"])
                lane_by_key[key] = {"type": lane["type"], "s_end": section["s_end"]}
                if lane["type"] == "driving":
                    driving_lane_keys.add(key)
    return lane_by_key, driving_lane_keys


def derive_expected_connectivity_edges(
    lane_summary: dict[str, Any],
    road_links: dict[str, Any],
    junction_summary: dict[str, Any],
) -> set[ConnectivityEdgeKey]:
    lane_roads = lane_summary.get("roads")
    link_roads = road_links.get("roads")
    junctions = junction_summary.get("junctions")
    if not isinstance(lane_roads, list):
        raise ConnectivityBaselineError("lane summary roads are unavailable")
    if not isinstance(link_roads, list):
        raise ConnectivityBaselineError("road-link roads are unavailable")
    if not isinstance(junctions, list):
        raise ConnectivityBaselineError("junction summaries are unavailable")

    road_sections: dict[str, list[float]] = {}
    lane_records: dict[LaneKey, dict[str, Any]] = {}
    lane_types: dict[LaneKey, str] = {}
    section_indices: dict[tuple[str, float], int] = {}
    for road in lane_roads:
        if not isinstance(road, dict) or not isinstance(road.get("road_id"), str):
            raise ConnectivityBaselineError("lane summary contains an invalid road")
        road_id = road["road_id"]
        sections = road.get("lane_sections")
        if road_id in road_sections or not isinstance(sections, list) or not sections:
            raise ConnectivityBaselineError(f"lane sections are invalid for road {road_id}")
        section_starts: list[float] = []
        for section_index, section in enumerate(sections):
            if not isinstance(section, dict) or not isinstance(section.get("s0"), (int, float)):
                raise ConnectivityBaselineError(f"lane section is invalid for road {road_id}")
            section_s0 = float(section["s0"])
            lanes = section.get("lanes")
            if section_s0 in section_starts or not isinstance(lanes, list):
                raise ConnectivityBaselineError(f"lane section is invalid for road {road_id}")
            section_starts.append(section_s0)
            section_indices[(road_id, section_s0)] = section_index
            for lane in lanes:
                if (
                    not isinstance(lane, dict)
                    or not isinstance(lane.get("lane_id"), int)
                    or not isinstance(lane.get("type"), str)
                ):
                    raise ConnectivityBaselineError(f"lane record is invalid for road {road_id}")
                for relation in ("predecessor_lane_id", "successor_lane_id"):
                    relation_id = lane.get(relation)
                    if relation_id is not None and not isinstance(relation_id, int):
                        raise ConnectivityBaselineError(
                            f"lane relation is invalid for road {road_id}"
                        )
                key = (road_id, section_s0, lane["lane_id"])
                if key in lane_records:
                    raise ConnectivityBaselineError(f"duplicate lane identity {key}")
                lane_records[key] = lane
                lane_types[key] = lane["type"]
        road_sections[road_id] = section_starts

    links_by_road: dict[str, dict[str, Any]] = {}
    for road in link_roads:
        if not isinstance(road, dict) or not isinstance(road.get("road_id"), str):
            raise ConnectivityBaselineError("road-link summary contains an invalid road")
        road_id = road["road_id"]
        if road_id in links_by_road:
            raise ConnectivityBaselineError(f"duplicate road-link summary for road {road_id}")
        for relation in ("predecessor", "successor"):
            target = road.get(relation)
            if target is None:
                continue
            if (
                not isinstance(target, dict)
                or target.get("element_type") not in {"road", "junction"}
                or not isinstance(target.get("element_id"), str)
                or target.get("contact_point") not in {None, "start", "end"}
            ):
                raise ConnectivityBaselineError(f"invalid {relation} target for road {road_id}")
        links_by_road[road_id] = road
    missing_links = set(road_sections) - set(links_by_road)
    if missing_links:
        raise ConnectivityBaselineError(
            "road-link summaries are missing roads: " + ", ".join(sorted(missing_links))
        )

    def adjacent_lane(key: LaneKey, predecessor: bool) -> LaneKey | None:
        road_id, section_s0, _ = key
        relation = "predecessor" if predecessor else "successor"
        relation_id = lane_records[key].get(f"{relation}_lane_id")
        if relation_id is None:
            return None

        sections = road_sections[road_id]
        adjacent_index = section_indices[(road_id, section_s0)] + (-1 if predecessor else 1)
        adjacent_road_id = road_id
        if 0 <= adjacent_index < len(sections):
            adjacent_s0 = sections[adjacent_index]
        else:
            target = links_by_road[road_id].get(relation)
            if (
                not isinstance(target, dict)
                or target.get("element_type") != "road"
                or target.get("contact_point") not in {"start", "end"}
            ):
                return None
            adjacent_road_id = target["element_id"]
            target_sections = road_sections.get(adjacent_road_id)
            if not target_sections:
                return None
            adjacent_s0 = (
                target_sections[0] if target["contact_point"] == "start" else target_sections[-1]
            )
        adjacent_key = (adjacent_road_id, adjacent_s0, relation_id)
        return adjacent_key if adjacent_key in lane_records else None

    edge_types: dict[tuple[LaneKey, LaneKey], str] = {}
    for key in lane_records:
        follows_road_direction = key[2] < 0
        predecessor_key = adjacent_lane(key, follows_road_direction)
        if predecessor_key is not None:
            edge_types[(predecessor_key, key)] = (
                "same_road" if predecessor_key[0] == key[0] else "road_link"
            )
        successor_key = adjacent_lane(key, not follows_road_direction)
        if successor_key is not None:
            edge_types[(key, successor_key)] = (
                "same_road" if key[0] == successor_key[0] else "road_link"
            )

    for junction in junctions:
        if not isinstance(junction, dict) or not isinstance(junction.get("junction_id"), str):
            raise ConnectivityBaselineError("junction summary contains an invalid junction")
        junction_id = junction["junction_id"]
        connections = junction.get("connections")
        if not isinstance(connections, list):
            raise ConnectivityBaselineError(f"connections are invalid for junction {junction_id}")
        for connection in connections:
            if not isinstance(connection, dict):
                raise ConnectivityBaselineError(f"connection is invalid for junction {junction_id}")
            incoming_road_id = connection.get("incoming_road_id")
            connecting_road_id = connection.get("connecting_road_id")
            contact_point = connection.get("contact_point")
            lane_links = connection.get("lane_links")
            if (
                not isinstance(incoming_road_id, str)
                or not isinstance(connecting_road_id, str)
                or contact_point not in {None, "start", "end"}
                or not isinstance(lane_links, list)
            ):
                raise ConnectivityBaselineError(
                    f"connection fields are invalid for junction {junction_id}"
                )
            incoming_sections = road_sections.get(incoming_road_id)
            connecting_sections = road_sections.get(connecting_road_id)
            if not incoming_sections or not connecting_sections:
                continue
            incoming_successor = links_by_road[incoming_road_id].get("successor")
            incoming_uses_last = (
                isinstance(incoming_successor, dict)
                and incoming_successor.get("element_type") == "junction"
                and incoming_successor.get("element_id") == junction_id
            )
            incoming_s0 = incoming_sections[-1] if incoming_uses_last else incoming_sections[0]
            connecting_s0 = (
                connecting_sections[0] if contact_point == "start" else connecting_sections[-1]
            )
            for lane_link in lane_links:
                if not isinstance(lane_link, dict):
                    raise ConnectivityBaselineError(
                        f"lane link is invalid for junction {junction_id}"
                    )
                from_lane_id = lane_link.get("from_lane_id")
                to_lane_id = lane_link.get("to_lane_id")
                if not isinstance(from_lane_id, int) or not isinstance(to_lane_id, int):
                    raise ConnectivityBaselineError(
                        f"lane link is invalid for junction {junction_id}"
                    )
                if from_lane_id == 0 or to_lane_id == 0:
                    continue
                from_key = (incoming_road_id, incoming_s0, from_lane_id)
                to_key = (connecting_road_id, connecting_s0, to_lane_id)
                if from_key in lane_records and to_key in lane_records:
                    edge_types[(from_key, to_key)] = "junction"

    return {
        (
            *from_key,
            lane_types[from_key],
            *to_key,
            lane_types[to_key],
            connection_type,
        )
        for (from_key, to_key), connection_type in edge_types.items()
    }


def connectivity_edge_key(
    edge: dict[str, Any],
) -> ConnectivityEdgeKey | None:
    from_lane = edge.get("from")
    to_lane = edge.get("to")
    if not isinstance(from_lane, dict) or not isinstance(to_lane, dict):
        return None
    from_key = lane_key(from_lane)
    to_key = lane_key(to_lane)
    from_type = from_lane.get("lane_type")
    to_type = to_lane.get("lane_type")
    connection_type = edge.get("connection_type")
    if (
        from_key is None
        or to_key is None
        or not isinstance(from_type, str)
        or not isinstance(to_type, str)
        or not isinstance(connection_type, str)
    ):
        return None
    return (*from_key, from_type, *to_key, to_type, connection_type)


def classify_result(
    tool: str,
    payload: dict[str, Any],
    *,
    expected_road_ids: list[str] | None,
    expected_road_lengths: dict[str, float] | None,
    expected_junction_count: int | None,
    lane_by_key: dict[LaneKey, dict[str, Any]] | None = None,
    driving_lane_keys: set[LaneKey] | None = None,
    expected_connectivity_edges: set[ConnectivityEdgeKey] | None = None,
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
                expected_end = (
                    sections[index + 1]["s0"] if index + 1 < len(sections) else road_length
                )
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
    elif tool == "get_lane_connectivity":
        if lane_by_key is None:
            return {"status": "failed", "reason": "BASELINE_FAILED"}
        edges = payload.get("edges")
        if not isinstance(edges, list) or payload.get("edge_count") != len(edges):
            return {"status": "failed", "reason": "INVALID_EDGE_COUNT"}
        edge_keys: list[ConnectivityEdgeKey] = []
        for edge in edges:
            if not isinstance(edge, dict):
                return {"status": "failed", "reason": "INVALID_CONNECTIVITY_ENDPOINT"}
            edge_key = connectivity_edge_key(edge)
            if edge_key is None:
                return {"status": "failed", "reason": "INVALID_CONNECTIVITY_ENDPOINT"}
            from_lane = edge["from"]
            to_lane = edge["to"]
            from_key = lane_key(from_lane)
            to_key = lane_key(to_lane)
            if from_key not in lane_by_key or to_key not in lane_by_key:
                return {"status": "failed", "reason": "INVALID_CONNECTIVITY_ENDPOINT"}
            if (
                from_lane.get("lane_type") != lane_by_key[from_key]["type"]
                or to_lane.get("lane_type") != lane_by_key[to_key]["type"]
            ):
                return {"status": "failed", "reason": "CONNECTIVITY_LANE_TYPE_MISMATCH"}
            if edge_key[-1] not in {"same_road", "road_link", "junction"}:
                return {"status": "failed", "reason": "INVALID_CONNECTION_TYPE"}
            edge_keys.append(edge_key)
        if len(set(edge_keys)) != len(edge_keys):
            return {"status": "failed", "reason": "DUPLICATE_CONNECTIVITY_EDGE"}
        if edge_keys != sorted(edge_keys):
            return {"status": "failed", "reason": "INVALID_CONNECTIVITY_EDGE_ORDER"}
        if expected_connectivity_edges is None:
            return {"status": "failed", "reason": "CONNECTIVITY_BASELINE_FAILED"}
        if set(edge_keys) != expected_connectivity_edges:
            return {"status": "failed", "reason": "CONNECTIVITY_EDGE_MISMATCH"}
    elif tool == "find_driving_lanes":
        if lane_by_key is None or driving_lane_keys is None:
            return {"status": "failed", "reason": "BASELINE_FAILED"}
        lanes = payload.get("lanes")
        if not isinstance(lanes, list) or payload.get("lane_count") != len(lanes):
            return {"status": "failed", "reason": "INVALID_DRIVING_LANE_COUNT"}
        found_driving_lane_keys: list[tuple[str, float, int]] = []
        for lane in lanes:
            if not isinstance(lane, dict):
                return {"status": "failed", "reason": "DRIVING_LANE_KEY_MISMATCH"}
            key = lane_key(lane)
            if key is None or key not in lane_by_key:
                return {"status": "failed", "reason": "DRIVING_LANE_KEY_MISMATCH"}
            if lane.get("lane_type") != "driving":
                return {"status": "failed", "reason": "INVALID_DRIVING_LANE_TYPE"}
            expected_s_end = lane_by_key[key]["s_end"]
            actual_s_end = lane.get("lane_section_s_end")
            if not isinstance(actual_s_end, (int, float)) or not math.isclose(
                actual_s_end, expected_s_end, abs_tol=1e-6
            ):
                return {"status": "failed", "reason": "DRIVING_LANE_SECTION_MISMATCH"}
            found_driving_lane_keys.append(key)
        if len(set(found_driving_lane_keys)) != len(found_driving_lane_keys):
            return {"status": "failed", "reason": "DUPLICATE_DRIVING_LANE"}
        if set(found_driving_lane_keys) != driving_lane_keys:
            return {"status": "failed", "reason": "DRIVING_LANE_KEY_MISMATCH"}
    else:
        return {"status": "failed", "reason": "UNKNOWN_TOOL"}

    return {"status": "supported", "reason": None}


def probe_file(path: Path) -> list[dict[str, Any]]:
    run_prefix = "example-road-phase-b-" + "-".join(path.with_suffix("").parts[-3:])
    roads_baseline = list_roads(str(path), run_id=f"{run_prefix}-baseline-roads")
    summary_baseline = summarize_map(str(path), run_id=f"{run_prefix}-baseline-summary")
    roads_baseline_payload = roads_baseline.model_dump(mode="json", by_alias=True)
    summary_baseline_payload = summary_baseline.model_dump(mode="json", by_alias=True)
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
        "get_lane_connectivity": get_lane_connectivity(
            str(path), run_id=f"{run_prefix}-lane-connectivity"
        ),
        "find_driving_lanes": find_driving_lanes(
            str(path), run_id=f"{run_prefix}-find-driving-lanes"
        ),
    }

    payloads = {
        tool: response.model_dump(mode="json", by_alias=True)
        for tool, response in responses.items()
    }
    baseline_tools = ("get_road_links", "get_junction_summary", "get_lane_summary")
    baseline_classifications = {
        tool: classify_result(
            tool,
            payloads[tool],
            expected_road_ids=expected_road_ids,
            expected_road_lengths=expected_road_lengths,
            expected_junction_count=expected_junction_count,
        )
        for tool in baseline_tools
    }
    lane_summary_classification = baseline_classifications["get_lane_summary"]
    if lane_summary_classification["status"] == "supported":
        lane_by_key, driving_lane_keys = build_lane_baselines(payloads["get_lane_summary"])
    else:
        lane_by_key = None
        driving_lane_keys = None
    expected_connectivity_edges = None
    if all(baseline_classifications[tool]["status"] == "supported" for tool in baseline_tools):
        try:
            expected_connectivity_edges = derive_expected_connectivity_edges(
                payloads["get_lane_summary"],
                payloads["get_road_links"],
                payloads["get_junction_summary"],
            )
        except ConnectivityBaselineError:
            pass

    results = []
    for tool in PHASE_B_TOOLS:
        payload = payloads[tool]
        classification = (
            baseline_classifications[tool]
            if tool in baseline_classifications
            else classify_result(
                tool,
                payload,
                expected_road_ids=expected_road_ids,
                expected_road_lengths=expected_road_lengths,
                expected_junction_count=expected_junction_count,
                lane_by_key=lane_by_key,
                driving_lane_keys=driving_lane_keys,
                expected_connectivity_edges=expected_connectivity_edges,
            )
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
    compact = {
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
    if result["tool"] == "get_lane_connectivity":
        compact["edge_count"] = response.get("edge_count")
    elif result["tool"] == "find_driving_lanes":
        compact["lane_count"] = response.get("lane_count")
    return compact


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
