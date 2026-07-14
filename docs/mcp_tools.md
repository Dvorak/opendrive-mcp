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
- `get_lane_connectivity`
- `find_driving_lanes`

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

## get_lane_connectivity

Returns resolved, directed lane-to-lane edges from the backend routing graph. An endpoint uses the
shared lane identity `(road_id, lane_section_s0, lane_id)`; `lane_type` describes the resolved lane
at that identity. Lane IDs alone are not map-wide identifiers because a road can reuse an ID in
multiple lane sections.

Input for all roads:

```json
{
  "file_path": "examples/maps/example.xodr"
}
```

Input for a road filter:

```json
{
  "file_path": "examples/maps/example.xodr",
  "road_id": "17"
}
```

`road_id` is optional. Omit it to inspect all edges; do not send `"road_id": ""`. With a road
filter, the result includes every edge whose `from` or `to` endpoint belongs to that road, including
an edge that crosses from another road into the selected road.

```json
{
  "ok": true,
  "file_path": "examples/maps/example.xodr",
  "road_id": "17",
  "edge_count": 2,
  "edges": [
    {
      "from": {
        "road_id": "17",
        "lane_section_s0": 0.0,
        "lane_id": -1,
        "lane_type": "driving"
      },
      "to": {
        "road_id": "17",
        "lane_section_s0": 25.0,
        "lane_id": -1,
        "lane_type": "driving"
      },
      "connection_type": "same_road"
    },
    {
      "from": {
        "road_id": "17",
        "lane_section_s0": 25.0,
        "lane_id": -1,
        "lane_type": "driving"
      },
      "to": {
        "road_id": "18",
        "lane_section_s0": 0.0,
        "lane_id": -1,
        "lane_type": "driving"
      },
      "connection_type": "road_link"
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

The public response keys are exactly `from` and `to`; they are not `from_lane` and `to_lane`.
`connection_type` is one of `same_road`, `road_link`, or `junction`. The ordered endpoints describe
the direction of travel represented by the backend graph. For example, ask: "Which lane transitions
lead into road 17?" or "Show the lane connections through this junction." Every successful response
explicitly includes `edge_count` and `edges`, and `edge_count` equals the number of entries in
`edges`.

An otherwise valid map or selected road can have no resolved edges. That is a successful response
with `"edge_count": 0` and `"edges": []`, not an error. A missing file returns `FILE_NOT_FOUND`, an
unknown non-empty `road_id` returns `ROAD_NOT_FOUND`, and an unreadable or invalid map returns
`PARSE_FAILED`. If the backend cannot resolve a routing-graph endpoint, it returns
`BACKEND_EXECUTION_FAILED`. Failure to launch the CLI or a CLI timeout uses the same code. Empty,
non-JSON, non-object, or schema-invalid CLI output returns an `ok: false` tool response with
`BACKEND_OUTPUT_INVALID`; this includes missing or incorrectly typed count/list fields and an
`edge_count` that differs from the length of `edges`. As with every MCP tool, missing required
inputs, empty strings, unknown arguments, and wrong input types are rejected by MCP schema
validation with JSON-RPC `-32602` before the tool runs. Malformed backend output is not reported as
`-32602`.

This is a resolved topology query, not a route planner, legality evaluator, lane-width query, or
scenario-placement decision. It includes every linked lane type exposed by the routing graph, not
only `driving` lanes. Use `get_lane_summary` to inspect the raw declared
`predecessor_lane_id` and `successor_lane_id` values; those raw IDs are not themselves resolved
directed edges.

## find_driving_lanes

Returns only lanes whose OpenDRIVE lane type is `driving`. Each result preserves its lane-section
boundaries, so repeated lane IDs in different sections remain separate records. Its shared lane
identity is `(road_id, lane_section_s0, lane_id)`.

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

`road_id` is optional. Omit it for every road in the file; do not use an empty string as an
all-roads filter.

```json
{
  "ok": true,
  "file_path": "examples/maps/example.xodr",
  "road_id": "17",
  "lane_count": 2,
  "lanes": [
    {
      "road_id": "17",
      "road_name": "Main Street",
      "junction_id": null,
      "lane_section_s0": 0.0,
      "lane_section_s_end": 25.0,
      "lane_id": -1,
      "lane_type": "driving",
      "side": "right",
      "length_m": 25.0
    },
    {
      "road_id": "17",
      "road_name": "Main Street",
      "junction_id": null,
      "lane_section_s0": 25.0,
      "lane_section_s_end": 50.0,
      "lane_id": -1,
      "lane_type": "driving",
      "side": "right",
      "length_m": 25.0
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

For example, ask: "List the driving lanes on road 17" or "Which driving lanes does this map
contain?" A valid map or selected road with no driving lanes returns `"lane_count": 0` and
`"lanes": []` with `ok: true`. It does not mean the map failed to load. Every successful response
explicitly includes `lane_count` and `lanes`, and `lane_count` equals the number of entries in
`lanes`.

A missing file returns `FILE_NOT_FOUND`, an unknown non-empty `road_id` returns `ROAD_NOT_FOUND`,
and an unreadable or invalid map returns `PARSE_FAILED`. A missing executable, launch failure, or
timeout returns an `ok: false` `BACKEND_EXECUTION_FAILED` tool response. Empty, non-JSON,
non-object, or schema-invalid CLI output returns an `ok: false` `BACKEND_OUTPUT_INVALID` response;
this includes missing or incorrectly typed count/list fields and a `lane_count` that differs from
the length of `lanes`. MCP schema validation rejects missing required inputs, empty strings, unknown
arguments, and wrong input types with JSON-RPC `-32602` before the tool runs. Malformed backend
output is not reported as `-32602`.

This tool does not merge adjacent lane sections, infer a centerline or width, resolve connectivity,
or determine whether a lane is suitable for a route, actor, or scenario. Use
`get_lane_connectivity` when directed resolved transitions are required.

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
