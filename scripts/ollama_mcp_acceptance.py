from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


DEFAULT_HOST = "http://127.0.0.1:11434"


def _post_json(url: str, payload: dict[str, Any], timeout: float = 120.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _get_json(url: str, timeout: float = 5.0) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _ollama_ready(host: str) -> bool:
    try:
        _get_json(f"{host}/api/tags")
    except Exception:
        return False
    return True


def ensure_ollama(host: str) -> subprocess.Popen | None:
    if _ollama_ready(host):
        return None
    process = subprocess.Popen(
        ["ollama", "serve"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(30):
        if _ollama_ready(host):
            return process
        time.sleep(1)
    process.terminate()
    raise RuntimeError("Ollama server did not become ready at " + host)


def choose_qwen_model(host: str, requested: str | None) -> str:
    if requested:
        return requested
    tags = _get_json(f"{host}/api/tags")
    models = [item["name"] for item in tags.get("models", [])]
    for model in models:
        if "qwen" in model.lower():
            return model
    raise RuntimeError("No local qwen model found. Set OLLAMA_MODEL or pull a qwen model first.")


def ask_llm_for_tool_call(host: str, model: str, file_path: str) -> dict[str, Any]:
    payload = {
        "model": model,
        "stream": False,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are testing an MCP server. Use exactly one available tool. "
                    "Do not answer directly when a tool can answer."
                ),
            },
            {
                "role": "user",
                "content": f"Summarize this OpenDRIVE file via a tool: {file_path}",
            },
        ],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "summarize_map",
                    "description": "Summarize an OpenDRIVE file.",
                    "parameters": {
                        "type": "object",
                        "properties": {"file_path": {"type": "string"}},
                        "required": ["file_path"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "list_roads",
                    "description": "List roads in an OpenDRIVE file.",
                    "parameters": {
                        "type": "object",
                        "properties": {"file_path": {"type": "string"}},
                        "required": ["file_path"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "get_xyz",
                    "description": "Convert OpenDRIVE road coordinates to world coordinates.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string"},
                            "road_id": {"type": "string"},
                            "s": {"type": "number"},
                            "t": {"type": "number"},
                            "h": {"type": "number"},
                        },
                        "required": ["file_path", "road_id", "s", "t", "h"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "validate_basic",
                    "description": "Run basic sanity checks on an OpenDRIVE file.",
                    "parameters": {
                        "type": "object",
                        "properties": {"file_path": {"type": "string"}},
                        "required": ["file_path"],
                    },
                },
            },
        ],
    }
    response = _post_json(f"{host}/api/chat", payload)
    tool_calls = response.get("message", {}).get("tool_calls", [])
    if not tool_calls:
        raise RuntimeError("Ollama response did not include tool_calls: " + json.dumps(response))
    function = tool_calls[0].get("function", {})
    return {
        "name": function.get("name"),
        "arguments": function.get("arguments", {}),
        "raw": response,
    }


class McpProcess:
    def __init__(self) -> None:
        self.process = subprocess.Popen(
            [sys.executable, "-m", "opendrive_mcp.server", "--mcp"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def request(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.process.stdin is None or self.process.stdout is None:
            raise RuntimeError("MCP process pipes are unavailable.")
        self.process.stdin.write(json.dumps(payload) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            stderr = self.process.stderr.read() if self.process.stderr else ""
            raise RuntimeError("MCP process exited without response: " + stderr)
        return json.loads(line)

    def close(self) -> None:
        self.process.terminate()
        self.process.wait(timeout=5)


def _mcp_tool_call(mcp: McpProcess, call_id: int, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    response = mcp.request(
        {
            "jsonrpc": "2.0",
            "id": call_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    result_text = response["result"]["content"][0]["text"]
    result = json.loads(result_text)
    if result.get("ok") is not True:
        raise RuntimeError(f"MCP Tier 1 tool {name} failed: " + result_text)
    if result.get("backend", {}).get("name") != "libOpenDRIVE":
        raise RuntimeError(f"MCP Tier 1 tool {name} did not use libOpenDRIVE: " + result_text)
    return result


def run_acceptance(host: str, model: str | None, file_path: str) -> dict[str, Any]:
    ollama_process = ensure_ollama(host)
    selected_model = choose_qwen_model(host, model)
    tool_call = ask_llm_for_tool_call(host, selected_model, file_path)

    mcp = McpProcess()
    try:
        initialize = mcp.request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        tools = mcp.request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        available_tools = {tool["name"] for tool in tools["result"]["tools"]}
        tier1_tools = {"summarize_map", "list_roads", "list_lanes", "get_xyz", "validate_basic"}
        missing_tools = sorted(tier1_tools - available_tools)
        if missing_tools:
            raise RuntimeError("MCP server is missing Tier 1 tools: " + ", ".join(missing_tools))

        llm_result = _mcp_tool_call(mcp, 3, tool_call["name"], tool_call["arguments"])
        tier1_results = {
            "summarize_map": _mcp_tool_call(mcp, 4, "summarize_map", {"file_path": file_path}),
            "list_roads": _mcp_tool_call(mcp, 5, "list_roads", {"file_path": file_path}),
            "list_lanes": _mcp_tool_call(mcp, 6, "list_lanes", {"file_path": file_path, "road_id": "17"}),
            "get_xyz": _mcp_tool_call(
                mcp,
                7,
                "get_xyz",
                {"file_path": file_path, "road_id": "17", "s": 2.1, "t": 1.0, "h": 0.0},
            ),
            "validate_basic": _mcp_tool_call(mcp, 8, "validate_basic", {"file_path": file_path}),
        }
    finally:
        mcp.close()
        if ollama_process is not None:
            ollama_process.terminate()

    return {
        "ok": True,
        "ollama_host": host,
        "model": selected_model,
        "llm_tool_call": {"name": tool_call["name"], "arguments": tool_call["arguments"]},
        "mcp_initialize": initialize["result"],
        "mcp_tool_count": len(tools["result"]["tools"]),
        "llm_mcp_result": llm_result,
        "tier1_results": tier1_results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a real Ollama/Qwen -> MCP Tier 1 acceptance test.")
    parser.add_argument("--host", default=os.environ.get("OLLAMA_HOST", DEFAULT_HOST))
    parser.add_argument("--model", default=os.environ.get("OLLAMA_MODEL"))
    parser.add_argument("--file-path", default="third_party/libOpenDRIVE/tests/test.xodr")
    args = parser.parse_args()

    file_path = str(Path(args.file_path))
    try:
        result = run_acceptance(args.host.rstrip("/"), args.model, file_path)
    except (RuntimeError, urllib.error.URLError, FileNotFoundError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2), file=sys.stderr)
        raise SystemExit(1) from exc
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
