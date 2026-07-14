# Changelog

## Unreleased

### Added

- Initial repository skeleton for the OpenDRIVE MCP server.
- Temporary deterministic mock backend.
- Pydantic schemas for tool responses, backend metadata, and trace records.
- Initial read-only tools: `summarize_map`, `list_roads`, and `list_lanes`.
- JSONL trace logging under `runs/<run_id>/trace.jsonl`.
- Initial C++ CLI target structure for pageldev/libOpenDRIVE integration.
- Minimal stdio JSON-RPC MCP surface for `initialize`, `tools/list`, and `tools/call`.
- Ollama/Qwen acceptance script for real local LLM-driven MCP testing.
- Developer-facing `docs/tool_admission_policy.md` as the source of truth for MCP tool admission.
- `pageldev/libOpenDRIVE` checkout under `third_party/libOpenDRIVE`.
- Real libOpenDRIVE-backed C++ CLI tools: `odr-summary`, `odr-list-roads`, and `odr-list-lanes`.
- Real libOpenDRIVE-backed C++ CLI tools: `odr-get-xyz` and `odr-validate-basic`.
- Python `cli_backend` subprocess adapter for the real C++ tools.
- Default real-backend integration tests.
- Tier 1 MCP tools: `get_xyz` and `validate_basic`.
- Public `CONTRIBUTING.md` with contribution and validation rules.
- Public `docs/local_acceptance.md` for the local Ollama/Qwen acceptance path.
- `.gitmodules` entry for `third_party/libOpenDRIVE`.
- Public commit style guidance based on Conventional Commits.
- Phase B road fact tools: `get_road_geometry_summary`, `get_road_links`,
  `get_junction_summary`, and `get_lane_summary`.
- Phase B lane query tools: `get_lane_connectivity` for resolved directed lane edges and
  `find_driving_lanes` for section-aware `driving` lane records.
- Full-corpus deterministic Phase B probing and per-tool local LLM acceptance reports.

### Changed

- Documented the shared lane identity `(road_id, lane_section_s0, lane_id)`, the distinction
  between raw lane-summary IDs and resolved connectivity edges, and public `from`/`to` aliases.
- Classified the completed lane queries as verified Tier 2 capabilities after real-backend tests and
  30/30 deterministic Phase B corpus rows across six files.
- Documented `pageldev/libOpenDRIVE` under `third_party/libOpenDRIVE` as the required default
  backend prerequisite for development and acceptance testing.
- Clarified that mock backend behavior must not be treated as default MCP validation.
- Changed the default backend from `mock` to `cli`.
- Updated Ollama/Qwen acceptance testing to require `backend.name == "libOpenDRIVE"`.
- Clarified MCP tool admission policy: direct stable libOpenDRIVE wrappers first; derived or
  agent-need-driven tools only after semantics and requirements are concrete.
- Reduced duplicated Tier policy text by making other docs reference `docs/tool_admission_policy.md`.
- Tightened local Ollama/Qwen acceptance testing so every Tier 1 MCP tool must pass with
  `backend.name == "libOpenDRIVE"`.
- Reworked `README.md` as a user-facing open-source entry point.
- Moved local agent guidance and local development trace notes out of public documentation.

### Fixed

- Normalized malformed successful lane-query CLI payloads to `BACKEND_OUTPUT_INVALID`, including
  missing or incorrectly typed count/list fields and count/list mismatches, without changing error
  payload defaults.
- Included `edge_count` and `lane_count` in the corresponding compact Phase B corpus-probe rows.

### Deprecated

### Removed

- Removed obsolete staged prompt backup; public maintainer guidance now lives in `CONTRIBUTING.md`
  and `docs/tool_admission_policy.md`.
