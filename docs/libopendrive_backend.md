# pageldev/libOpenDRIVE Backend

The first-stage backend is explicitly `pageldev/libOpenDRIVE`.

Known backend facts:

- libOpenDRIVE is a lightweight C++ library for OpenDRIVE parsing and 3D model generation.
- It targets OpenDRIVE 1.4.
- It is licensed under Apache-2.0.
- It provides APIs for loading OpenDRIVE maps, iterating roads, accessing lane information,
  calculating xyz from road coordinates, using routing graph functions, and generating road-network
  mesh data.

The repository contains C++ CLI tools under `cpp/opendrive_tools` and uses libOpenDRIVE through
CMake target `OpenDrive::OpenDrive`.

Build:

```bash
cmake -S . -B build
cmake --build build
```

The tools are:

- `odr-summary <file_path>`
- `odr-list-roads <file_path>`
- `odr-list-lanes <file_path> <road_id>`
- `odr-get-xyz <file_path> <road_id> <s> <t> <h>`
- `odr-validate-basic <file_path>`

The Python `cli_backend` adapter calls those executables, parses stdout as JSON, validates the
payload with Pydantic models, and preserves structured errors. Stdout from C++ tools must be JSON
only; diagnostics belong on stderr.

The mock backend remains available only as an explicit diagnostic fallback through
`OPENDRIVE_MCP_BACKEND=mock`. It is not the default backend and is not valid acceptance evidence.

## Tool Admission

Backend facts alone do not admit new MCP tools. Tool admission is governed by
`docs/tool_admission_policy.md`, which separates direct stable wrappers, tools whose semantics need
verification, and agent-need-driven derived tools.
