# Traceability

Every Python tool call writes a JSONL trace record to:

```text
runs/<run_id>/trace.jsonl
```

Each line is one JSON object with:

- `timestamp`
- `run_id`
- `tool_name`
- `arguments`
- `input_file_hash`
- `output.ok`
- `warnings`
- `errors`
- `artifacts`
- `backend`
- `git.commit`

Large payloads should not be embedded in trace files. Future preview and mesh tools should write
artifacts to run directories and store artifact paths plus hashes in trace records.
