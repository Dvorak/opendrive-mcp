# Contributing

Thanks for helping improve `opendrive-mcp-server`.

This project exposes deterministic OpenDRIVE capabilities through MCP. Contributions should keep the
server useful as a road-network capability layer without turning it into a scenario-generation agent
or a free-form XML editor.

## Development Principles

- Use `pageldev/libOpenDRIVE` as the first-stage backend.
- Keep the MCP server deterministic; do not add LLM calls inside the server.
- Do not add tools that accept natural language and directly rewrite `.xodr` XML.
- Return structured JSON responses with stable error objects.
- Preserve traceability through `runs/<run_id>/trace.jsonl`.
- Prefer small, reviewable changes.

## Backend Requirement

The default development and acceptance path requires the real backend:

```text
third_party/libOpenDRIVE
```

Use the configured submodule when working from git:

```bash
git submodule update --init --recursive
```

Build the CLI tools before running integration tests:

```bash
cmake -S . -B build
cmake --build build
```

Mock behavior may exist for explicit diagnostics, but it must not be used as release or acceptance
evidence.

## Tool Admission

Before adding a new MCP tool, read `docs/tool_admission_policy.md`.

The current policy is:

- Tier 1: direct stable libOpenDRIVE wrappers.
- Tier 2: libOpenDRIVE-backed tools whose geometry or topology semantics need verification.
- Tier 3: derived or agent-need-driven tools with concrete external-agent requirements.

If the backend support, semantics, schema, or acceptance path is unclear, defer the tool.

## Validation

Run:

```bash
.venv/bin/python -m pytest
.venv/bin/python -m ruff check .
.venv/bin/python -m compileall src tests scripts
```

When local Ollama/Qwen infrastructure is available, also run:

```bash
export OLLAMA_MODEL=qwen2.5:7b
.venv/bin/python scripts/ollama_mcp_acceptance.py
```

The local acceptance script must verify real MCP calls and `backend.name == "libOpenDRIVE"`.

## Commit Style

Use Conventional Commits for public history:

```text
<type>(optional-scope): <summary>
```

Recommended types:

- `feat`: user-facing capability or MCP tool.
- `fix`: bug fix.
- `docs`: documentation-only change.
- `test`: tests or test fixtures.
- `refactor`: internal code change without behavior change.
- `build`: CMake, packaging, dependency, or build-system change.
- `chore`: repository maintenance.

Examples:

```text
chore: initial open-source release
feat: add validate_basic MCP tool
docs: document local Ollama acceptance
test: cover real libOpenDRIVE CLI backend
build: add libOpenDRIVE submodule metadata
```

Keep commit summaries imperative, lowercase after the type, and under 72 characters when practical.
Use the commit body for context, tradeoffs, and validation notes when the change is non-trivial.

For the first public push, prefer one curated initial commit over many noisy local development
commits. After the repository is public, use smaller focused commits or pull requests.

## Documentation Updates

Update documentation when behavior changes:

- `docs/mcp_tools.md` for tool schemas or examples.
- `CHANGELOG.md` for user-facing changes.
- `docs/supported_opendrive_subset.md` for backend support assumptions.
- `docs/tool_admission_policy.md` for maintainer policy changes.

Keep local agent instructions, private prompts, build products, run traces, and machine-specific notes
out of public documentation.
