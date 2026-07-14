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


def _lane(lane_id, lane_type, *, predecessor=None, successor=None):
    return {
        "lane_id": lane_id,
        "type": lane_type,
        "side": "left" if lane_id > 0 else "center" if lane_id == 0 else "right",
        "level": False,
        "predecessor_lane_id": predecessor,
        "successor_lane_id": successor,
    }


def _lane_section(s0, s_end, *lanes):
    ordered_lanes = sorted(lanes, key=lambda lane: lane["lane_id"])
    return {
        "s0": float(s0),
        "s_end": float(s_end),
        "length_m": float(s_end - s0),
        "lane_count": len(ordered_lanes),
        "driving_lane_count": sum(lane["type"] == "driving" for lane in ordered_lanes),
        "lanes": ordered_lanes,
    }


def _lane_road(road_id, length_m, *sections):
    return {
        "road_id": road_id,
        "name": "",
        "length_m": float(length_m),
        "lane_section_count": len(sections),
        "lane_sections": list(sections),
    }


def _road_links(road_id, *, predecessor=None, successor=None):
    return {
        "road_id": road_id,
        "predecessor": predecessor,
        "successor": successor,
        "neighbors": [],
    }


def _road_target(element_id, contact_point, *, element_type="road"):
    return {
        "element_type": element_type,
        "element_id": element_id,
        "contact_point": contact_point,
    }


def _linked_lane_baselines():
    lane_summary = _response(
        roads=[
            _lane_road(
                "1",
                20,
                _lane_section(
                    0,
                    10,
                    _lane(-1, "driving", successor=-1),
                    _lane(0, "none"),
                ),
                _lane_section(
                    10,
                    20,
                    _lane(-1, "shoulder", predecessor=-1),
                    _lane(0, "none"),
                ),
            )
        ]
    )
    road_links = _response(roads=[_road_links("1")])
    junction_summary = _response(junctions=[])
    return lane_summary, road_links, junction_summary


def _classify_connectivity(payload, *, lane_summary, expected_edges):
    lane_by_key, driving_lane_keys = probe.build_lane_baselines(lane_summary)
    return probe.classify_result(
        "get_lane_connectivity",
        payload,
        expected_road_ids=[road["road_id"] for road in lane_summary["roads"]],
        expected_road_lengths={road["road_id"]: road["length_m"] for road in lane_summary["roads"]},
        expected_junction_count=0,
        lane_by_key=lane_by_key,
        driving_lane_keys=driving_lane_keys,
        expected_connectivity_edges=expected_edges,
    )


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


def test_classify_rejects_empty_connectivity_when_raw_baselines_imply_edges():
    lane_summary, road_links, junction_summary = _linked_lane_baselines()
    expected_edges = probe.derive_expected_connectivity_edges(
        lane_summary, road_links, junction_summary
    )

    result = _classify_connectivity(
        _response(file_path="map.xodr", road_id=None, edge_count=0, edges=[]),
        lane_summary=lane_summary,
        expected_edges=expected_edges,
    )

    assert result == {"status": "failed", "reason": "CONNECTIVITY_EDGE_MISMATCH"}


def test_classify_accepts_nonempty_connectivity_that_exactly_matches_raw_baseline():
    lane_summary, road_links, junction_summary = _linked_lane_baselines()
    expected_edges = probe.derive_expected_connectivity_edges(
        lane_summary, road_links, junction_summary
    )
    edges = [
        _connectivity_edge(
            to_lane={
                "road_id": "1",
                "lane_section_s0": 10.0,
                "lane_id": -1,
                "lane_type": "shoulder",
            }
        )
    ]

    result = _classify_connectivity(
        _response(file_path="map.xodr", road_id=None, edge_count=1, edges=edges),
        lane_summary=lane_summary,
        expected_edges=expected_edges,
    )

    assert expected_edges == {
        ("1", 0.0, -1, "driving", "1", 10.0, -1, "shoulder", "same_road")
    }
    assert result == {"status": "supported", "reason": None}


@pytest.mark.parametrize(
    "edges",
    [
        [
            _connectivity_edge(
                to_lane={
                    "road_id": "1",
                    "lane_section_s0": 10.0,
                    "lane_id": -1,
                    "lane_type": "shoulder",
                }
            ),
            _connectivity_edge(
                from_lane={
                    "road_id": "1",
                    "lane_section_s0": 10.0,
                    "lane_id": -1,
                    "lane_type": "shoulder",
                },
                to_lane={
                    "road_id": "1",
                    "lane_section_s0": 0.0,
                    "lane_id": -1,
                    "lane_type": "driving",
                },
            ),
        ],
        [
            _connectivity_edge(
                to_lane={
                    "road_id": "1",
                    "lane_section_s0": 10.0,
                    "lane_id": -1,
                    "lane_type": "shoulder",
                },
                connection_type="road_link",
            )
        ],
    ],
    ids=["fabricated-extra-edge", "wrong-connection-type"],
)
def test_classify_rejects_connectivity_that_differs_from_exact_raw_baseline(edges):
    lane_summary, road_links, junction_summary = _linked_lane_baselines()
    expected_edges = probe.derive_expected_connectivity_edges(
        lane_summary, road_links, junction_summary
    )

    result = _classify_connectivity(
        _response(file_path="map.xodr", road_id=None, edge_count=len(edges), edges=edges),
        lane_summary=lane_summary,
        expected_edges=expected_edges,
    )

    assert result == {"status": "failed", "reason": "CONNECTIVITY_EDGE_MISMATCH"}


def test_classify_accepts_empty_connectivity_only_when_raw_baseline_is_empty():
    lane_summary = _response(
        roads=[
            _lane_road(
                "1",
                10,
                _lane_section(0, 10, _lane(-1, "driving"), _lane(0, "none")),
            )
        ]
    )
    expected_edges = probe.derive_expected_connectivity_edges(
        lane_summary,
        _response(roads=[_road_links("1")]),
        _response(junctions=[]),
    )

    result = _classify_connectivity(
        _response(file_path="map.xodr", road_id=None, edge_count=0, edges=[]),
        lane_summary=lane_summary,
        expected_edges=expected_edges,
    )

    assert expected_edges == set()
    assert result == {"status": "supported", "reason": None}


def test_derive_expected_connectivity_respects_lane_direction_and_road_boundaries():
    lane_summary = _response(
        roads=[
            _lane_road(
                "A",
                20,
                _lane_section(
                    0,
                    10,
                    _lane(-1, "driving", successor=-2),
                    _lane(0, "none"),
                    _lane(1, "shoulder", predecessor=2),
                ),
                _lane_section(
                    10,
                    20,
                    _lane(-2, "shoulder", predecessor=-1, successor=-3),
                    _lane(0, "none"),
                    _lane(2, "driving", predecessor=1),
                ),
            ),
            _lane_road(
                "B",
                30,
                _lane_section(0, 20, _lane(0, "none")),
                _lane_section(20, 30, _lane(0, "none"), _lane(2, "border")),
            ),
            _lane_road(
                "C",
                30,
                _lane_section(0, 15, _lane(-3, "border"), _lane(0, "none")),
                _lane_section(15, 30, _lane(0, "none")),
            ),
        ]
    )
    road_links = _response(
        roads=[
            _road_links(
                "A",
                predecessor=_road_target("B", "end"),
                successor=_road_target("C", "start"),
            ),
            _road_links("B"),
            _road_links("C"),
        ]
    )

    result = probe.derive_expected_connectivity_edges(
        lane_summary, road_links, _response(junctions=[])
    )

    assert result == {
        ("A", 0.0, -1, "driving", "A", 10.0, -2, "shoulder", "same_road"),
        ("A", 10.0, 2, "driving", "A", 0.0, 1, "shoulder", "same_road"),
        ("A", 0.0, 1, "shoulder", "B", 20.0, 2, "border", "road_link"),
        ("A", 10.0, -2, "shoulder", "C", 0.0, -3, "border", "road_link"),
    }


def test_derive_expected_connectivity_treats_center_lane_as_reverse_direction():
    lane_summary = _response(
        roads=[
            _lane_road(
                "A",
                20,
                _lane_section(0, 10, _lane(0, "none", successor=0)),
                _lane_section(10, 20, _lane(0, "none", predecessor=0)),
            )
        ]
    )

    result = probe.derive_expected_connectivity_edges(
        lane_summary,
        _response(roads=[_road_links("A")]),
        _response(junctions=[]),
    )

    assert result == {
        ("A", 10.0, 0, "none", "A", 0.0, 0, "none", "same_road")
    }


def test_derive_expected_connectivity_uses_junction_first_and_last_boundaries():
    lane_summary = _response(
        roads=[
            _lane_road(
                "I-last",
                24,
                _lane_section(0, 12, _lane(0, "none")),
                _lane_section(12, 24, _lane(-1, "driving"), _lane(0, "none")),
            ),
            _lane_road(
                "C-end",
                28,
                _lane_section(0, 14, _lane(0, "none")),
                _lane_section(14, 28, _lane(-2, "shoulder"), _lane(0, "none")),
            ),
            _lane_road(
                "I-first",
                32,
                _lane_section(0, 16, _lane(0, "none"), _lane(1, "driving")),
                _lane_section(16, 32, _lane(0, "none")),
            ),
            _lane_road(
                "C-start",
                36,
                _lane_section(0, 18, _lane(0, "none"), _lane(2, "border")),
                _lane_section(18, 36, _lane(0, "none")),
            ),
        ]
    )
    road_links = _response(
        roads=[
            _road_links("I-last", successor=_road_target("J-last", None, element_type="junction")),
            _road_links("C-end"),
            _road_links(
                "I-first", predecessor=_road_target("J-first", None, element_type="junction")
            ),
            _road_links("C-start"),
        ]
    )
    junction_summary = _response(
        junctions=[
            {
                "junction_id": "J-last",
                "connections": [
                    {
                        "incoming_road_id": "I-last",
                        "connecting_road_id": "C-end",
                        "contact_point": "end",
                        "lane_links": [{"from_lane_id": -1, "to_lane_id": -2}],
                    }
                ],
            },
            {
                "junction_id": "J-first",
                "connections": [
                    {
                        "incoming_road_id": "I-first",
                        "connecting_road_id": "C-start",
                        "contact_point": "start",
                        "lane_links": [{"from_lane_id": 1, "to_lane_id": 2}],
                    }
                ],
            },
        ]
    )

    result = probe.derive_expected_connectivity_edges(lane_summary, road_links, junction_summary)

    assert result == {
        (
            "I-last",
            12.0,
            -1,
            "driving",
            "C-end",
            14.0,
            -2,
            "shoulder",
            "junction",
        ),
        (
            "I-first",
            0.0,
            1,
            "driving",
            "C-start",
            0.0,
            2,
            "border",
            "junction",
        ),
    }


def test_derive_expected_connectivity_junction_overrides_coincident_derived_edge():
    lane_summary = _response(
        roads=[
            _lane_road(
                "A",
                10,
                _lane_section(
                    0,
                    10,
                    _lane(-1, "driving", successor=-1),
                    _lane(0, "none"),
                ),
            ),
            _lane_road(
                "B",
                10,
                _lane_section(
                    0,
                    10,
                    _lane(-1, "shoulder", predecessor=-1),
                    _lane(0, "none"),
                ),
            ),
        ]
    )
    road_links = _response(
        roads=[
            _road_links("A", successor=_road_target("B", "start")),
            _road_links("B", predecessor=_road_target("A", "end")),
        ]
    )
    junction_summary = _response(
        junctions=[
            {
                "junction_id": "J",
                "connections": [
                    {
                        "incoming_road_id": "A",
                        "connecting_road_id": "B",
                        "contact_point": "start",
                        "lane_links": [{"from_lane_id": -1, "to_lane_id": -1}],
                    }
                ],
            }
        ]
    )

    result = probe.derive_expected_connectivity_edges(
        lane_summary, road_links, junction_summary
    )

    assert result == {
        ("A", 0.0, -1, "driving", "B", 0.0, -1, "shoulder", "junction")
    }


def test_classify_reports_connectivity_baseline_derivation_failure_explicitly():
    result = probe.classify_result(
        "get_lane_connectivity",
        _response(file_path="map.xodr", road_id=None, edge_count=0, edges=[]),
        expected_road_ids=["1"],
        expected_road_lengths={"1": 10.0},
        expected_junction_count=0,
        lane_by_key=LANE_BY_KEY,
        driving_lane_keys=DRIVING_LANE_KEYS,
        expected_connectivity_edges=None,
    )

    assert result == {"status": "failed", "reason": "CONNECTIVITY_BASELINE_FAILED"}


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
        lambda path, run_id=None: Response(_response(roads=[{"road_id": "1", "length_m": 10.0}])),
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


@pytest.mark.parametrize(
    ("tool", "response", "count_field", "expected_count"),
    [
        (
            "get_lane_connectivity",
            _response(edge_count=4, edges=[{}, {}, {}, {}]),
            "edge_count",
            4,
        ),
        (
            "find_driving_lanes",
            _response(lane_count=3, lanes=[{}, {}, {}]),
            "lane_count",
            3,
        ),
    ],
)
def test_compact_result_keeps_lane_query_count(tool, response, count_field, expected_count):
    compact = probe.compact_result(
        {
            "file_path": "example_road/NCAP/road.xodr",
            "tool": tool,
            "status": "supported",
            "reason": None,
            "response": response,
        }
    )

    assert compact[count_field] == expected_count
