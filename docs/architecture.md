# Architecture

The project follows a layered architecture:

```text
LLM / Agent
    -> MCP tool call
OpenDRIVE MCP Server
    -> stable JSON interface
Backend Adapter
    -> pageldev/libOpenDRIVE C++ library
    -> .xodr files, geometry, topology, preview artifacts
```

The current default backend adapter is `cli`. It calls C++ tools linked against
`third_party/libOpenDRIVE` and validates JSON responses in Python. The mock backend exists only as an
explicit diagnostic fallback and is not valid acceptance evidence.

The server owns validation, schema stability, trace logging, and JSON responses. It does not own
scenario-generation logic, OpenSCENARIO generation, or free-form OpenDRIVE editing.
