from __future__ import annotations

from pathlib import Path

import pytest

from scripts import example_road_phase_b_probe as probe


def _response(**values):
    return {
        "ok": True,
        "warnings": [],
        "error": None,
        "backend": {"name": "libOpenDRIVE"},
        **values,
    }


LANE_BY_KEY = {
    ("1", 0.0, -1): {"type": "driving", "s_end": 10.0},
    ("1", 0.0, 0): {"type": "none", "s_end": 10.0},
}
DRIVING_LANE_KEYS = {("1", 0.0, -1)}


def _connectivity_edge(
    *,
    from_lane=None,
    to_lane=None,
    connection_type="same_road",
):
    return {
        "from": from_lane
        or {"road_id": "1", "lane_section_s0": 0.0, "lane_id": -1, "lane_type": "driving"},
        "to": to_lane
        or {"road_id": "1", "lane_section_s0": 0.0, "lane_id": 0, "lane_type": "none"},
        "connection_type": connection_type,
    }


def _driving_lane(**values):
    return {
        "road_id": "1",
        "lane_section_s0": 0.0,
        "lane_section_s_end": 10.0,
        "lane_id": -1,
        "lane_type": "driving",
        **values,
    }


def test_classify_accepts_valid_map_without_junctions():
    result = probe.classify_result(
        "get_junction_summary",
        _response(file_path="map.xodr", junction_id=None, junctions=[]),
        expected_road_ids=["1"],
        expected_road_lengths={"1": 10.0},
        expected_junction_count=0,
    )

    assert result == {"status": "supported", "reason": None}


def test_classify_rejects_lane_summary_without_sections():
    result = probe.classify_result(
        "get_lane_summary",
        _response(
            file_path="map.xodr",
            road_id=None,
            roads=[
                {
                    "road_id": "1",
                    "lane_section_count": 0,
                    "lane_sections": [],
                }
            ],
        ),
        expected_road_ids=["1"],
        expected_road_lengths={"1": 10.0},
        expected_junction_count=0,
    )

    assert result == {"status": "failed", "reason": "EMPTY_LANE_SECTIONS"}


def test_classify_rejects_road_link_ids_that_do_not_match_baseline():
    result = probe.classify_result(
        "get_road_links",
        _response(
            file_path="map.xodr",
            road_id=None,
            roads=[
                {
                    "road_id": "wrong",
                    "predecessor": None,
                    "successor": None,
                    "neighbors": [],
                }
            ],
        ),
        expected_road_ids=["1"],
        expected_road_lengths={"1": 10.0},
        expected_junction_count=0,
    )

    assert result == {"status": "failed", "reason": "ROAD_ID_MISMATCH"}


def test_classify_rejects_missing_expected_junction():
    result = probe.classify_result(
        "get_junction_summary",
        _response(file_path="map.xodr", junction_id=None, junctions=[]),
        expected_road_ids=["1"],
        expected_road_lengths={"1": 10.0},
        expected_junction_count=1,
    )

    assert result == {"status": "failed", "reason": "JUNCTION_COUNT_MISMATCH"}


def test_classify_rejects_lane_section_without_center_lane():
    result = probe.classify_result(
        "get_lane_summary",
        _response(
            file_path="map.xodr",
            road_id=None,
            roads=[
                {
                    "road_id": "1",
                    "length_m": 10.0,
                    "lane_section_count": 1,
                    "lane_sections": [
                        {
                            "s0": 0.0,
                            "s_end": 10.0,
                            "length_m": 10.0,
                            "lane_count": 1,
                            "driving_lane_count": 1,
                            "lanes": [{"lane_id": -1, "type": "driving"}],
                        }
                    ],
                }
            ],
        ),
        expected_road_ids=["1"],
        expected_road_lengths={"1": 10.0},
        expected_junction_count=0,
    )

    assert result == {"status": "failed", "reason": "MISSING_CENTER_LANE"}


def test_classify_rejects_connectivity_endpoint_missing_from_lane_summary():
    result = probe.classify_result(
        "get_lane_connectivity",
        _response(
            file_path="map.xodr",
            road_id=None,
            edge_count=1,
            edges=[
                _connectivity_edge(
                    to_lane={
                        "road_id": "1",
                        "lane_section_s0": 0.0,
                        "lane_id": 99,
                        "lane_type": "driving",
                    }
                )
            ],
        ),
        expected_road_ids=["1"],
        expected_road_lengths={"1": 10.0},
        expected_junction_count=0,
        lane_by_key=LANE_BY_KEY,
        driving_lane_keys=DRIVING_LANE_KEYS,
    )

    assert result == {"status": "failed", "reason": "INVALID_CONNECTIVITY_ENDPOINT"}


@pytest.mark.parametrize(
    ("edge_count", "edges", "expected_reason"),
    [
        (0, [_connectivity_edge()], "INVALID_EDGE_COUNT"),
        (
            1,
            [
                _connectivity_edge(
                    from_lane={
                        "road_id": "1",
                        "lane_section_s0": 0.0,
                        "lane_id": -1,
                        "lane_type": "shoulder",
                    }
                )
            ],
            "CONNECTIVITY_LANE_TYPE_MISMATCH",
        ),
    ],
)
def test_classify_rejects_connectivity_counts_or_lane_types_that_diverge_from_lane_summary(
    edge_count, edges, expected_reason
):
    result = probe.classify_result(
        "get_lane_connectivity",
        _response(file_path="map.xodr", road_id=None, edge_count=edge_count, edges=edges),
        expected_road_ids=["1"],
        expected_road_lengths={"1": 10.0},
        expected_junction_count=0,
        lane_by_key=LANE_BY_KEY,
        driving_lane_keys=DRIVING_LANE_KEYS,
    )

    assert result == {"status": "failed", "reason": expected_reason}


@pytest.mark.parametrize(
    ("edges", "expected_reason"),
    [
        ([_connectivity_edge(connection_type="unsupported")], "INVALID_CONNECTION_TYPE"),
        (
            [_connectivity_edge(), _connectivity_edge()],
            "DUPLICATE_CONNECTIVITY_EDGE",
        ),
        (
            [
                _connectivity_edge(
                    from_lane={
                        "road_id": "1",
                        "lane_section_s0": 0.0,
                        "lane_id": 0,
                        "lane_type": "none",
                    },
                    to_lane={
                        "road_id": "1",
                        "lane_section_s0": 0.0,
                        "lane_id": -1,
                        "lane_type": "driving",
                    },
                ),
                _connectivity_edge(),
            ],
            "INVALID_CONNECTIVITY_EDGE_ORDER",
        ),
    ],
)
def test_classify_rejects_invalid_or_nondeterministic_connectivity(edges, expected_reason):
    result = probe.classify_result(
        "get_lane_connectivity",
        _response(file_path="map.xodr", road_id=None, edge_count=len(edges), edges=edges),
        expected_road_ids=["1"],
        expected_road_lengths={"1": 10.0},
        expected_junction_count=0,
        lane_by_key=LANE_BY_KEY,
        driving_lane_keys=DRIVING_LANE_KEYS,
    )

    assert result == {"status": "failed", "reason": expected_reason}


@pytest.mark.parametrize(
    ("lanes", "expected_reason"),
    [
        ([_driving_lane(lane_id=0)], "DRIVING_LANE_KEY_MISMATCH"),
        ([_driving_lane(lane_type="shoulder")], "INVALID_DRIVING_LANE_TYPE"),
        ([_driving_lane(lane_section_s_end=9.0)], "DRIVING_LANE_SECTION_MISMATCH"),
    ],
)
def test_classify_rejects_driving_lanes_that_diverge_from_lane_summary(lanes, expected_reason):
    result = probe.classify_result(
        "find_driving_lanes",
        _response(file_path="map.xodr", road_id=None, lane_count=len(lanes), lanes=lanes),
        expected_road_ids=["1"],
        expected_road_lengths={"1": 10.0},
        expected_junction_count=0,
        lane_by_key=LANE_BY_KEY,
        driving_lane_keys=DRIVING_LANE_KEYS,
    )

    assert result == {"status": "failed", "reason": expected_reason}


def test_classify_rejects_driving_lane_count_that_differs_from_lanes():
    result = probe.classify_result(
        "find_driving_lanes",
        _response(file_path="map.xodr", road_id=None, lane_count=0, lanes=[_driving_lane()]),
        expected_road_ids=["1"],
        expected_road_lengths={"1": 10.0},
        expected_junction_count=0,
        lane_by_key=LANE_BY_KEY,
        driving_lane_keys=DRIVING_LANE_KEYS,
    )

    assert result == {"status": "failed", "reason": "INVALID_DRIVING_LANE_COUNT"}


def test_probe_file_runs_every_phase_b_tool(monkeypatch, tmp_path):
    file_path = tmp_path / "road.xodr"
    file_path.write_text("<OpenDRIVE />", encoding="utf-8")
    calls = []

    class Response:
        def __init__(self, payload):
            self.payload = payload

        def model_dump(self, mode, *, by_alias=False):
            assert mode == "json"
            assert by_alias is True
            return self.payload

    def fake_road_links(path, run_id=None):
        calls.append(("get_road_links", path))
        return Response(
            _response(
                file_path=path,
                road_id=None,
                roads=[
                    {
                        "road_id": "1",
                        "predecessor": None,
                        "successor": None,
                        "neighbors": [],
                    }
                ],
            )
        )

    def fake_junctions(path, run_id=None):
        calls.append(("get_junction_summary", path))
        return Response(_response(file_path=path, junction_id=None, junctions=[]))

    def fake_lanes(path, run_id=None):
        calls.append(("get_lane_summary", path))
        return Response(
            _response(
                file_path=path,
                road_id=None,
                roads=[
                    {
                        "road_id": "1",
                        "length_m": 10.0,
                        "lane_section_count": 1,
                        "lane_sections": [
                            {
                                "s0": 0.0,
                                "s_end": 10.0,
                                "length_m": 10.0,
                                "lane_count": 2,
                                "driving_lane_count": 1,
                                "lanes": [
                                    {"lane_id": -1, "type": "driving"},
                                    {"lane_id": 0, "type": "none"},
                                ],
                            }
                        ],
                    }
                ],
            )
        )

    def fake_connectivity(path, run_id=None):
        calls.append(("get_lane_connectivity", path))
        return Response(_response(file_path=path, road_id=None, edge_count=0, edges=[]))

    def fake_driving_lanes(path, run_id=None):
        calls.append(("find_driving_lanes", path))
        return Response(
            _response(
                file_path=path,
                road_id=None,
                lane_count=1,
                lanes=[_driving_lane()],
            )
        )

    monkeypatch.setattr(probe, "get_road_links", fake_road_links)
    monkeypatch.setattr(probe, "get_junction_summary", fake_junctions)
    monkeypatch.setattr(probe, "get_lane_summary", fake_lanes)
    monkeypatch.setattr(probe, "get_lane_connectivity", fake_connectivity, raising=False)
    monkeypatch.setattr(probe, "find_driving_lanes", fake_driving_lanes, raising=False)
    monkeypatch.setattr(
        probe,
        "list_roads",
        lambda path, run_id=None: Response(
            _response(roads=[{"road_id": "1", "length_m": 10.0}])
        ),
    )
    monkeypatch.setattr(
        probe,
        "summarize_map",
        lambda path, run_id=None: Response(_response(junction_count=0)),
    )

    results = probe.probe_file(Path(file_path))

    expected_tools = (
        "get_road_links",
        "get_junction_summary",
        "get_lane_summary",
        "get_lane_connectivity",
        "find_driving_lanes",
    )
    assert probe.PHASE_B_TOOLS == expected_tools
    assert calls == [(tool, str(file_path)) for tool in expected_tools]
    assert [result["tool"] for result in results] == list(expected_tools)
    assert [result["status"] for result in results] == ["supported"] * 5


def test_compact_result_keeps_per_tool_counts():
    compact = probe.compact_result(
        {
            "file_path": "example_road/NCAP/road.xodr",
            "tool": "get_lane_summary",
            "status": "supported",
            "reason": None,
            "response": _response(
                roads=[
                    {
                        "road_id": "1",
                        "lane_section_count": 2,
                        "lane_sections": [
                            {"driving_lane_count": 1},
                            {"driving_lane_count": 2},
                        ],
                    }
                ]
            ),
        }
    )

    assert compact == {
        "file_path": "example_road/NCAP/road.xodr",
        "tool": "get_lane_summary",
        "status": "supported",
        "reason": None,
        "backend": "libOpenDRIVE",
        "road_count": 1,
        "junction_count": None,
        "lane_section_count": 2,
        "driving_lane_count": 3,
    }
