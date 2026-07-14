from __future__ import annotations

from pathlib import Path

from scripts import example_road_phase_b_probe as probe


def _response(**values):
    return {
        "ok": True,
        "warnings": [],
        "error": None,
        "backend": {"name": "libOpenDRIVE"},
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


def test_probe_file_runs_every_phase_b_tool(monkeypatch, tmp_path):
    file_path = tmp_path / "road.xodr"
    file_path.write_text("<OpenDRIVE />", encoding="utf-8")
    calls = []

    class Response:
        def __init__(self, payload):
            self.payload = payload

        def model_dump(self, mode):
            assert mode == "json"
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
                                "lane_count": 1,
                                "driving_lane_count": 0,
                                "lanes": [{"lane_id": 0, "type": "none"}],
                            }
                        ],
                    }
                ],
            )
        )

    monkeypatch.setattr(probe, "get_road_links", fake_road_links)
    monkeypatch.setattr(probe, "get_junction_summary", fake_junctions)
    monkeypatch.setattr(probe, "get_lane_summary", fake_lanes)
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

    assert calls == [(tool, str(file_path)) for tool in probe.PHASE_B_TOOLS]
    assert [result["tool"] for result in results] == list(probe.PHASE_B_TOOLS)
    assert [result["status"] for result in results] == ["supported"] * 3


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
