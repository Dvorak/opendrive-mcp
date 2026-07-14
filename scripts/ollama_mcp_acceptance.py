from __future__ import annotations

import argparse
import json
import os
import select
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


DEFAULT_HOST = "http://127.0.0.1:11434"
TIER1_TOOLS = {"summarize_map", "list_roads", "list_lanes", "get_xyz", "validate_basic"}


class McpToolCallError(RuntimeError):
    def __init__(
        self,
        tool_name: str,
        result: dict[str, Any],
        arguments: dict[str, Any] | None = None,
    ) -> None:
        self.tool_name = tool_name
        self.result = result
        self.arguments = arguments or {}
        error = result.get("error") or {}
        code = error.get("code") or "MCP_TOOL_FAILED"
        message = error.get("message") or "MCP tool returned ok=false."
        super().__init__(f"MCP tool {tool_name} failed ({code}): {message}")


class LlmToolCallValidationError(RuntimeError):
    def __init__(
        self,
        code: str,
        message: str,
        expected_tool: str | None,
        actual_tool: str | None,
        arguments: dict[str, Any],
    ) -> None:
        self.code = code
        self.expected_tool = expected_tool
        self.actual_tool = actual_tool
        self.arguments = arguments
        super().__init__(message)


def terminate_process(process: subprocess.Popen) -> None:
    try:
        if process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
    except ProcessLookupError:
        return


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
    terminate_process(process)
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


def ask_llm_for_tool_call(
    host: str,
    model: str,
    file_path: str,
    prompt: str | None = None,
    allowed_tool_names: set[str] | None = None,
) -> dict[str, Any]:
    user_prompt = prompt or f"Summarize this OpenDRIVE file via a tool: {file_path}"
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
                "content": user_prompt.format(file_path=file_path),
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
                    "name": "get_road_geometry_summary",
                    "description": (
                        "Summarize OpenDRIVE reference-line geometry segments for one road or all roads."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string"},
                            "road_id": {"type": "string"},
                        },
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
    allowed_tools = allowed_tool_names if allowed_tool_names is not None else TIER1_TOOLS
    payload["tools"] = [
        tool for tool in payload["tools"] if tool["function"]["name"] in allowed_tools
    ]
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


def validate_llm_tool_call(
    tool_call: dict[str, Any],
    expected_tool: str | None,
    expected_file_path: str,
) -> None:
    actual_tool = tool_call.get("name")
    raw_arguments = tool_call.get("arguments")
    arguments = raw_arguments if isinstance(raw_arguments, dict) else {}
    if not isinstance(actual_tool, str) or not actual_tool:
        raise LlmToolCallValidationError(
            "UNEXPECTED_TOOL",
            "LLM tool call did not include a valid tool name.",
            expected_tool,
            actual_tool,
            arguments,
        )
    if expected_tool and actual_tool != expected_tool:
        raise LlmToolCallValidationError(
            "UNEXPECTED_TOOL",
            f"Expected LLM tool {expected_tool}, got {actual_tool}.",
            expected_tool,
            actual_tool,
            arguments,
        )

    actual_file_path = arguments.get("file_path")
    if not isinstance(actual_file_path, str) or not actual_file_path:
        raise LlmToolCallValidationError(
            "MISSING_FILE_PATH",
            "LLM tool call did not include a non-empty file_path argument.",
            expected_tool,
            actual_tool,
            arguments,
        )
    if Path(actual_file_path).expanduser().resolve() != Path(expected_file_path).expanduser().resolve():
        raise LlmToolCallValidationError(
            "UNEXPECTED_FILE_PATH",
            f"Expected LLM file_path {expected_file_path}, got {actual_file_path}.",
            expected_tool,
            actual_tool,
            arguments,
        )


class McpProcess:
    def __init__(self, request_timeout: float | None = None) -> None:
        self.request_timeout = (
            request_timeout
            if request_timeout is not None
            else float(os.environ.get("OPENDRIVE_MCP_REQUEST_TIMEOUT", "30"))
        )
        if self.request_timeout <= 0:
            raise ValueError("MCP request timeout must be greater than zero.")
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
        ready, _, _ = select.select(
            [self.process.stdout],
            [],
            [],
            self.request_timeout,
        )
        if not ready:
            self.close()
            raise TimeoutError(f"MCP request timed out after {self.request_timeout:g} seconds.")
        line = self.process.stdout.readline()
        if not line:
            stderr = self.process.stderr.read() if self.process.stderr else ""
            raise RuntimeError("MCP process exited without response: " + stderr)
        return json.loads(line)

    def close(self) -> None:
        terminate_process(self.process)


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
    if result.get("backend", {}).get("name") != "libOpenDRIVE":
        raise RuntimeError(f"MCP tool {name} did not use libOpenDRIVE: " + result_text)
    if result.get("ok") is not True:
        raise McpToolCallError(name, result, arguments)
    return result


def run_acceptance(
    host: str,
    model: str | None,
    file_path: str,
    prompt: str | None = None,
    expect_tool: str | None = None,
    run_tool_probes: bool = True,
) -> dict[str, Any]:
    ollama_process = None
    mcp = None
    try:
        ollama_process = ensure_ollama(host)
        selected_model = choose_qwen_model(host, model)
        allowed_tool_names = TIER1_TOOLS | ({expect_tool} if expect_tool else set())
        tool_call = ask_llm_for_tool_call(
            host,
            selected_model,
            file_path,
            prompt,
            allowed_tool_names,
        )
        validate_llm_tool_call(tool_call, expect_tool, file_path)

        mcp = McpProcess()
        initialize = mcp.request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        tools = mcp.request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        available_tools = {tool["name"] for tool in tools["result"]["tools"]}
        required_tools = {tool_call["name"]}
        if run_tool_probes:
            required_tools |= TIER1_TOOLS
        missing_tools = sorted(required_tools - available_tools)
        if missing_tools:
            raise RuntimeError("MCP server is missing required acceptance tools: " + ", ".join(missing_tools))

        llm_result = _mcp_tool_call(mcp, 3, tool_call["name"], tool_call["arguments"])
        probe_road_id = None
        tier1_results = {}
        if run_tool_probes:
            roads_result = _mcp_tool_call(mcp, 5, "list_roads", {"file_path": file_path})
            if not roads_result.get("roads"):
                raise RuntimeError("MCP Tier 1 tool list_roads returned no roads for " + file_path)
            probe_road_id = roads_result["roads"][0]["road_id"]
            tier1_results = {
                "summarize_map": _mcp_tool_call(mcp, 4, "summarize_map", {"file_path": file_path}),
                "list_roads": roads_result,
                "list_lanes": _mcp_tool_call(
                    mcp,
                    6,
                    "list_lanes",
                    {"file_path": file_path, "road_id": probe_road_id},
                ),
                "get_xyz": _mcp_tool_call(
                    mcp,
                    7,
                    "get_xyz",
                    {
                        "file_path": file_path,
                        "road_id": probe_road_id,
                        "s": 1.0,
                        "t": 0.0,
                        "h": 0.0,
                    },
                ),
                "validate_basic": _mcp_tool_call(
                    mcp,
                    8,
                    "validate_basic",
                    {"file_path": file_path},
                ),
            }
    finally:
        if mcp is not None:
            mcp.close()
        if ollama_process is not None:
            terminate_process(ollama_process)

    return {
        "ok": True,
        "ollama_host": host,
        "model": selected_model,
        "llm_tool_call": {"name": tool_call["name"], "arguments": tool_call["arguments"]},
        "mcp_initialize": initialize["result"],
        "mcp_tool_count": len(tools["result"]["tools"]),
        "probe_road_id": probe_road_id,
        "llm_mcp_result": llm_result,
        "tier1_results": tier1_results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a real Ollama/Qwen -> MCP acceptance test.")
    parser.add_argument("--host", default=os.environ.get("OLLAMA_HOST", DEFAULT_HOST))
    parser.add_argument("--model", default=os.environ.get("OLLAMA_MODEL"))
    parser.add_argument("--file-path", default="third_party/libOpenDRIVE/tests/test.xodr")
    parser.add_argument(
        "--prompt",
        help="Prompt for the local LLM. Use {file_path} as a placeholder for the selected file.",
    )
    parser.add_argument("--expect-tool", help="Require the local LLM to choose this tool name.")
    args = parser.parse_args()

    file_path = str(Path(args.file_path))
    try:
        result = run_acceptance(args.host.rstrip("/"), args.model, file_path, args.prompt, args.expect_tool)
    except (RuntimeError, urllib.error.URLError, FileNotFoundError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2), file=sys.stderr)
        raise SystemExit(1) from exc
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
