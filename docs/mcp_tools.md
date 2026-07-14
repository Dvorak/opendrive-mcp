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

MCP calls are validated against the advertised input schema. Unknown arguments, empty string paths
or identifiers, missing required values, and incorrect JSON types return JSON-RPC error `-32602`
without executing the tool.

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
- `get_road_links`
- `get_junction_summary`
- `get_lane_summary`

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

## get_road_links

Input for all roads:

```json
{
  "file_path": "examples/maps/example.xodr"
}
```

Add `"road_id": "17"` to request one road. Missing predecessor or successor declarations are
returned as `null`. A junction target has a null `contact_point` when OpenDRIVE does not declare one.

```json
{
  "ok": true,
  "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
  "road_id": "17",
  "roads": [
    {
      "road_id": "17",
      "predecessor": {
        "element_type": "road",
        "element_id": "16",
        "contact_point": "end"
      },
      "successor": {
        "element_type": "road",
        "element_id": "18",
        "contact_point": "start"
      },
      "neighbors": []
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

An unknown `road_id` returns `ROAD_NOT_FOUND`.

## get_junction_summary

Input for all junctions:

```json
{
  "file_path": "examples/maps/example.xodr"
}
```

Add `"junction_id": "440"` to request one junction. A valid map without junctions returns
`ok: true` with an empty `junctions` list.

```json
{
  "ok": true,
  "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
  "junction_id": "440",
  "junctions": [
    {
      "junction_id": "440",
      "name": "junction440",
      "connection_count": 2,
      "connections": [
        {
          "connection_id": "0",
          "incoming_road_id": "61",
          "connecting_road_id": "444",
          "contact_point": "end",
          "lane_links": [
            {
              "from_lane_id": 1,
              "to_lane_id": 1
            }
          ]
        },
        {
          "connection_id": "1",
          "incoming_road_id": "60",
          "connecting_road_id": "445",
          "contact_point": "start",
          "lane_links": [
            {
              "from_lane_id": -1,
              "to_lane_id": -1
            }
          ]
        }
      ],
      "priorities": [],
      "controllers": []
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

An unknown `junction_id` returns `JUNCTION_NOT_FOUND`.

## get_lane_summary

Input for all roads:

```json
{
  "file_path": "examples/maps/example.xodr"
}
```

Add `"road_id": "69"` to request one road. Unlike `list_lanes`, this tool retains every lane
section and includes the center lane.

```json
{
  "ok": true,
  "file_path": "third_party/libOpenDRIVE/tests/test.xodr",
  "road_id": "69",
  "roads": [
    {
      "road_id": "69",
      "name": "Road 69",
      "length_m": 13.4567,
      "lane_section_count": 2,
      "lane_sections": [
        {
          "s0": 0.0,
          "s_end": 11.0495,
          "length_m": 11.0495,
          "lane_count": 2,
          "driving_lane_count": 1,
          "lanes": [
            {
              "lane_id": -1,
              "type": "driving",
              "side": "right",
              "level": false,
              "predecessor_lane_id": -1,
              "successor_lane_id": -1
            },
            {
              "lane_id": 0,
              "type": "none",
              "side": "center",
              "level": false,
              "predecessor_lane_id": null,
              "successor_lane_id": null
            }
          ]
        },
        {
          "s0": 11.0495,
          "s_end": 13.4567,
          "length_m": 2.4072,
          "lane_count": 2,
          "driving_lane_count": 1,
          "lanes": [
            {
              "lane_id": -1,
              "type": "driving",
              "side": "right",
              "level": false,
              "predecessor_lane_id": -1,
              "successor_lane_id": -1
            },
            {
              "lane_id": 0,
              "type": "none",
              "side": "center",
              "level": false,
              "predecessor_lane_id": null,
              "successor_lane_id": null
            }
          ]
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

Lane IDs are scoped to their containing section and are not collapsed across sections. An unknown
`road_id` returns `ROAD_NOT_FOUND`.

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
