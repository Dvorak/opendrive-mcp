# MCP Tool Admission Policy

This document is the developer-facing source of truth for deciding which MCP tools belong in
`opendrive-mcp-server`.

It is not runtime user documentation, not a prompt for agents to generate OpenDRIVE XML, and not an
OpenDRIVE authoring guide. The MCP server must not encourage free-form XML edits. It exposes
deterministic road-network capabilities backed by `pageldev/libOpenDRIVE`.

## Admission Rule

Add an MCP tool only when all of these are true:

1. `pageldev/libOpenDRIVE` directly and reliably supports the required data or operation, or the
   additional semantics have been verified with fixtures and tests.
2. The capability is a reusable road-network query or artifact operation, not ScenarioCraft-specific
   scenario logic.
3. The input and output schema can remain stable, machine-readable, validated, and traceable.
4. The implementation can be accepted with the real libOpenDRIVE backend. Mock, fake, or placeholder
   behavior must not satisfy acceptance.

If any condition is unclear, defer the tool and document the uncertainty instead of wrapping a guess.

## Tier 1: Direct Stable Backend Wrappers

Tier 1 tools are conservative wrappers around stable libOpenDRIVE capabilities. They should expose
data or operations that are already clear in the backend API, such as map loading, road iteration,
lane access, road-coordinate conversion, and basic parse/sanity checks.

Current Tier 1 tools:

- `summarize_map`
- `list_roads`
- `list_lanes`
- `get_xyz`
- `validate_basic`

Tier 1 completion requires all of the following:

- C++ CLI implementation linked against `third_party/libOpenDRIVE`.
- Python backend adapter support through the default `cli` backend.
- MCP stdio coverage.
- Integration tests using real `.xodr` fixtures.
- Local Ollama/Qwen acceptance that calls the MCP server and verifies `backend.name == "libOpenDRIVE"`.

Mock tests may exist only for explicit diagnostic fallback paths and must set
`OPENDRIVE_MCP_BACKEND=mock`.

## Tier 2: Semantics Need Verification

Tier 2 tools use libOpenDRIVE data but require project-level semantic decisions before they are
stable enough to expose. These tools often combine geometry, lanes, offsets, sampling intervals, or
topology details where an incorrect interpretation would look plausible but mislead an agent.

Current verified Tier 2 tools:

- `get_road_geometry_summary`
- `get_road_links`
- `get_junction_summary`
- `get_lane_summary`
- `get_lane_connectivity`
- `find_driving_lanes`

`get_lane_connectivity` exposes resolved directed edges using the public `from` and `to` aliases;
`get_lane_summary` retains raw declared lane predecessor/successor IDs. `find_driving_lanes`
preserves lane-section identity rather than collapsing repeated lane IDs. These tools are implemented
only because their real libOpenDRIVE tests and the current six-file deterministic corpus probe passed
all 30 of 30 Phase B tool/file rows. This evidence does not establish full OpenDRIVE compatibility or
scenario suitability.

Deferred Tier 2 tool:

- `sample_lane_centerline`, pending lane center offset verification against fixtures.

A Tier 2 tool can move to implementation only after the semantics are specified, tested against real
fixtures, and documented in `docs/mcp_tools.md`.

Here, **deferred** means eligible for a later `opendrive-mcp-server` phase after separate semantic
admission. It does not assign the capability to ScenarioCraft. Scenario-specific placement,
actor-role, trigger, and scenario-family decisions remain outside this MCP server.

## Tier 3: Agent Need Driven And Derived

Tier 3 tools are derived, artifact-producing, or guided by concrete external-agent workflows. They
should not be implemented merely because a generated roadmap mentioned them.

Deferred Tier 3 tools:

- `find_candidate_road`, pending concrete external-agent placement requirements.
- `generate_preview_svg`, pending deterministic preview and artifact requirements.

Tier 3 tools must remain scenario-neutral. For example, a generic road candidate query may be
acceptable after requirements are clear; a `pedestrian_occlusion` scenario tool belongs outside this
MCP server.

## Scope Guardrails

Do not add tools that:

- call an LLM inside the MCP server,
- accept natural language and directly rewrite `.xodr` XML,
- embed ScenarioCraft-specific scenario logic,
- claim broad OpenDRIVE version support that is not verified,
- silently fall back from libOpenDRIVE to mock behavior.

Any future editing tool must use controlled patch schemas, validation, diff output, rollback-safe
behavior, and artifact traces.
