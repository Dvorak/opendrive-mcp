# MCP Tools

The server exposes a minimal stdio JSON-RPC MCP surface. Run it with:

```bash
python -m opendrive_mcp.server --mcp
```

Supported MCP methods:

- `initialize`
- `tools/list`
- `tools/call`

All tool responses include:

- `ok`
- `warnings`
- `error`
- `backend`

Errors use stable error objects:

```json
{
  "code": "FILE_NOT_FOUND",
  "message": "File not found: examples/maps/example.xodr"
}
```

## Tool Admission

The MCP surface is intentionally conservative. Developer-facing admission rules live in
`docs/tool_admission_policy.md`; this document records the public tool schemas and currently exposed
tool set.

Current Tier 1 tools:

- `summarize_map`
- `list_roads`
- `list_lanes`
- `get_xyz`
- `validate_basic`

Current Tier 2 road fact tools:

- `get_road_geometry_summary`

Deferred tools, as currently classified by the admission policy:

- `sample_lane_centerline`, pending lane center offset verification
- `find_candidate_road`, pending concrete external-agent placement requirements
- `generate_preview_svg`, pending artifact and preview requirements

## summarize_map

Input:

```json
{
  "file_path": "examples/maps/example.xodr"
}
```

Real libOpenDRIVE output shape:

```json
{
  "ok": true,
  "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
  "file_hash": "sha256:...",
  "road_count": 234,
  "junction_count": 31,
  "total_length_m": 4996.81,
  "warnings": [],
  "error": null,
  "backend": {
    "name": "libOpenDRIVE",
    "mode": "cli",
    "source": "pageldev/libOpenDRIVE",
    "commit": "unknown"
  }
}
```

## list_roads

Input:

```json
{
  "file_path": "examples/maps/example.xodr"
}
```

Real libOpenDRIVE output shape:

```json
{
  "ok": true,
  "roads": [
    {
      "road_id": "17",
      "name": "Road 17",
      "length_m": 72.491,
      "junction_id": "-1"
    }
  ],
  "warnings": [],
  "error": null,
  "backend": {
    "name": "libOpenDRIVE",
    "mode": "cli",
    "source": "pageldev/libOpenDRIVE",
    "commit": "unknown"
  }
}
```

## list_lanes

Input:

```json
{
  "file_path": "examples/maps/example.xodr",
  "road_id": "1"
}
```

Real libOpenDRIVE output shape:

```json
{
  "ok": true,
  "road_id": "17",
  "lanes": [
    {
      "lane_id": -1,
      "type": "driving",
      "side": "right"
    },
    {
      "lane_id": 1,
      "type": "driving",
      "side": "left"
    }
  ],
  "warnings": [],
  "error": null,
  "backend": {
    "name": "libOpenDRIVE",
    "mode": "cli",
    "source": "pageldev/libOpenDRIVE",
    "commit": "unknown"
  }
}
```

## get_road_geometry_summary

Input for all roads:

```json
{
  "file_path": "examples/maps/example.xodr"
}
```

Input for one road:

```json
{
  "file_path": "examples/maps/example.xodr",
  "road_id": "17"
}
```

Real libOpenDRIVE output shape:

```json
{
  "ok": true,
  "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
  "road_id": "17",
  "roads": [
    {
      "road_id": "17",
      "name": "Road 17",
      "length_m": 72.491,
      "junction_id": "-1",
      "geometry_count": 2,
      "geometries": [
        {
          "type": "line",
          "s0": 0.0,
          "length_m": 20.0,
          "x0": -19.0,
          "y0": 62.0,
          "hdg_rad": 0.74,
          "curvature": null,
          "curv_start": null,
          "curv_end": null
        }
      ]
    }
  ],
  "warnings": [],
  "error": null,
  "backend": {
    "name": "libOpenDRIVE",
    "mode": "cli",
    "source": "pageldev/libOpenDRIVE",
    "commit": "unknown"
  }
}
```

## get_xyz

Input:

```json
{
  "file_path": "examples/maps/example.xodr",
  "road_id": "17",
  "s": 2.1,
  "t": 1.0,
  "h": 0.0
}
```

Real libOpenDRIVE output shape:

```json
{
  "ok": true,
  "road_id": "17",
  "s": 2.1,
  "t": 1.0,
  "h": 0.0,
  "x": -17.9577,
  "y": 63.3142,
  "z": 0.0,
  "warnings": [],
  "error": null,
  "backend": {
    "name": "libOpenDRIVE",
    "mode": "cli",
    "source": "pageldev/libOpenDRIVE",
    "commit": "unknown"
  }
}
```

## validate_basic

Input:

```json
{
  "file_path": "examples/maps/example.xodr"
}
```

Real libOpenDRIVE output shape:

```json
{
  "ok": true,
  "valid": true,
  "checks": [
    {
      "name": "libopendrive_parse_opened",
      "passed": true
    },
    {
      "name": "roads_present",
      "passed": true
    }
  ],
  "warnings": [],
  "error": null,
  "backend": {
    "name": "libOpenDRIVE",
    "mode": "cli",
    "source": "pageldev/libOpenDRIVE",
    "commit": "unknown"
  }
}
```
