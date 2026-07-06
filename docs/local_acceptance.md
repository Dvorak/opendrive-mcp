# Local MCP Acceptance Testing

Tier 1 acceptance testing must use a real local LLM client against the MCP server, not only direct
Python tests or direct CLI calls.

The preferred local LLM path is:

```text
Ollama server
  -> local Qwen model
  -> MCP stdio client/test harness
  -> opendrive-mcp-server tools
  -> pageldev/libOpenDRIVE backend through C++ CLI tools
```

This does not change the core architecture: the MCP server itself must remain deterministic and must
not call an LLM internally. The LLM belongs in the external test/client layer.

## Local Requirements

- Ollama installed locally.
- A local Qwen model available in `ollama list`.
- `pageldev/libOpenDRIVE` available under `third_party/libOpenDRIVE`.
- libOpenDRIVE-backed C++ CLI tools built and available to the Python backend adapter.
- `OLLAMA_MODEL` set when multiple Qwen models are installed or when the preferred model name is not
  auto-detected.

Example:

```bash
export OLLAMA_MODEL=qwen2.5:7b
.venv/bin/python scripts/ollama_mcp_acceptance.py
```

The default acceptance fixture is:

```text
third_party/libOpenDRIVE/tests/test.xodr
```

If the Ollama server is not reachable at `OLLAMA_HOST` or `http://127.0.0.1:11434`, the acceptance
script will attempt to start `ollama serve`.

## What The Acceptance Test Verifies

The local Ollama/Qwen acceptance script verifies that:

- a real local Qwen model can choose an MCP tool call,
- the MCP stdio server can initialize,
- the MCP server can list all Tier 1 tools,
- the LLM-selected tool can be called through `tools/call`,
- every Tier 1 tool can be called through the same MCP session,
- every Tier 1 tool response is structured JSON with `ok: true`,
- every Tier 1 response includes `backend.name == "libOpenDRIVE"`.

Current Tier 1 tools covered:

- `summarize_map`
- `list_roads`
- `list_lanes`
- `get_xyz`
- `validate_basic`

## Role Of Unit Tests

Small deterministic unit tests still protect schemas, error handling, and trace logging. They should
not be the only acceptance signal for the MCP server. User-facing validation should include the
Ollama/Qwen MCP acceptance path whenever local model infrastructure is available.

Mock backend results are not acceptable as final development or acceptance evidence. When
`third_party/libOpenDRIVE` or the compiled libOpenDRIVE CLI tools are missing, tests should report
the missing prerequisite clearly instead of falling back to mock output.
