from __future__ import annotations

import importlib.util
from pathlib import Path


def _load_probe_module():
    module_path = Path("scripts/example_road_tier1_probe.py")
    spec = importlib.util.spec_from_file_location("example_road_tier1_probe", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_discover_xodr_files_recurses_under_example_road(tmp_path):
    module = _load_probe_module()
    root = tmp_path / "example_road"
    nested = root / "NCAP"
    nested.mkdir(parents=True)
    first = nested / "a.xodr"
    second = nested / "b.xodr"
    ignored = root / "notes.txt"
    first.write_text("<OpenDRIVE />", encoding="utf-8")
    second.write_text("<OpenDRIVE />", encoding="utf-8")
    ignored.write_text("not a road", encoding="utf-8")

    assert module.discover_xodr_files(root) == [first, second]


def test_compact_result_reports_required_tier1_fields():
    module = _load_probe_module()
    result = {
        "file_path": "example_road/NCAP/demo.xodr",
        "validate_basic": {
            "ok": True,
            "valid": True,
            "backend": {"name": "libOpenDRIVE"},
        },
        "summarize_map": {
            "road_count": 1,
            "junction_count": 0,
            "total_length_m": 10.0,
        },
        "list_roads": {"roads": [{"road_id": "0"}]},
        "first_road_probe": {
            "road_id": "0",
            "list_lanes": {"lanes": [{"lane_id": -1, "type": "driving", "side": "right"}]},
            "get_xyz": {"ok": True, "x": 1.0, "y": 2.0, "z": 0.0},
        },
    }

    assert module.compact_result(result) == {
        "file_path": "example_road/NCAP/demo.xodr",
        "validate_ok": True,
        "valid": True,
        "backend": "libOpenDRIVE",
        "road_count": 1,
        "junction_count": 0,
        "total_length_m": 10.0,
        "road_ids": ["0"],
        "first_road_id": "0",
        "first_road_lanes": [[-1, "driving", "right"]],
        "first_road_xyz_ok": True,
        "first_road_xyz": [1.0, 2.0, 0.0],
    }
