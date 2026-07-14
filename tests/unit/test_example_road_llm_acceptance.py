from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path

import pytest

from scripts import ollama_mcp_acceptance as ollama_acceptance
from opendrive_mcp.server import TOOL_SCHEMAS


def _load_corpus_module():
    module_path = Path("scripts/example_road_llm_acceptance.py")
    assert module_path.exists(), "full-corpus LLM acceptance runner is missing"
    spec = importlib.util.spec_from_file_location("example_road_llm_acceptance", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_mcp_tool_error_retains_structured_result():
    class FailedMcp:
        def request(self, payload):
            return {
                "result": {
                    "content": [
                        {
                            "text": (
                                '{"ok": false, "backend": {"name": "libOpenDRIVE"}, "error": '
                                '{"code": "UNSUPPORTED_GEOMETRY", "message": "spiral"}}'
                            )
                        }
                    ]
                }
            }

    with pytest.raises(ollama_acceptance.McpToolCallError) as raised:
        ollama_acceptance._mcp_tool_call(FailedMcp(), 1, "geometry_tool", {})

    assert raised.value.tool_name == "geometry_tool"
    assert raised.value.result["error"] == {
        "code": "UNSUPPORTED_GEOMETRY",
        "message": "spiral",
    }
    assert raised.value.arguments == {}


def test_mcp_unsupported_result_requires_real_backend():
    class MockMcp:
        def request(self, payload):
            return {
                "result": {
                    "content": [
                        {
                            "text": (
                                '{"ok": false, "backend": {"name": "mock"}, "error": '
                                '{"code": "UNSUPPORTED_GEOMETRY", "message": "unsupported"}}'
                            )
                        }
                    ]
                }
            }

    with pytest.raises(RuntimeError, match="did not use libOpenDRIVE"):
        ollama_acceptance._mcp_tool_call(MockMcp(), 1, "geometry_tool", {})


def test_mcp_jsonrpc_error_keeps_tool_arguments_in_diagnostic():
    class InvalidArgumentsMcp:
        def request(self, payload):
            return {
                "jsonrpc": "2.0",
                "id": 1,
                "error": {
                    "code": -32602,
                    "message": "junction_id must not be empty.",
                },
            }

    with pytest.raises(RuntimeError, match="junction_id must not be empty") as raised:
        ollama_acceptance._mcp_tool_call(
            InvalidArgumentsMcp(),
            1,
            "get_junction_summary",
            {"file_path": "road.xodr", "junction_id": ""},
        )

    assert '"junction_id": ""' in str(raised.value)


def test_default_llm_tool_choice_excludes_non_tier1_tools(monkeypatch):
    captured_payload = {}

    def fake_post_json(url, payload, timeout=120.0):
        captured_payload.update(payload)
        return {
            "message": {
                "tool_calls": [
                    {
                        "function": {
                            "name": "summarize_map",
                            "arguments": {"file_path": "road.xodr"},
                        }
                    }
                ]
            }
        }

    monkeypatch.setattr(ollama_acceptance, "_post_json", fake_post_json)

    ollama_acceptance.ask_llm_for_tool_call(
        "http://127.0.0.1:11434",
        "qwen-test",
        "road.xodr",
    )

    offered_tools = {tool["function"]["name"] for tool in captured_payload["tools"]}
    assert "get_road_geometry_summary" not in offered_tools
    assert offered_tools <= ollama_acceptance.TIER1_TOOLS
    system_prompt = captured_payload["messages"][0]["content"]
    assert "Copy the file_path argument exactly" in system_prompt
    assert "Do not provide optional identifier arguments" in system_prompt
    user_prompt = captured_payload["messages"][1]["content"]
    assert 'Use this exact file_path argument: "road.xodr"' in user_prompt
    assert "Omit optional identifier arguments" in user_prompt


@pytest.mark.parametrize(
    "tool_name",
    [
        "get_road_links",
        "get_junction_summary",
        "get_lane_summary",
        "get_lane_connectivity",
        "find_driving_lanes",
    ],
)
def test_phase_b_tool_schema_can_be_offered_to_llm(monkeypatch, tool_name):
    captured_payload = {}

    def fake_post_json(url, payload, timeout=120.0):
        captured_payload.update(payload)
        return {
            "message": {
                "tool_calls": [
                    {
                        "function": {
                            "name": tool_name,
                            "arguments": {"file_path": "road.xodr"},
                        }
                    }
                ]
            }
        }

    monkeypatch.setattr(ollama_acceptance, "_post_json", fake_post_json)

    ollama_acceptance.ask_llm_for_tool_call(
        "http://127.0.0.1:11434",
        "qwen-test",
        "road.xodr",
        allowed_tool_names={tool_name},
    )

    offered_tools = {tool["function"]["name"] for tool in captured_payload["tools"]}
    assert offered_tools == {tool_name}
    function_schema = captured_payload["tools"][0]["function"]["parameters"]
    optional_id = "junction_id" if tool_name == "get_junction_summary" else "road_id"
    assert function_schema["properties"][optional_id]["minLength"] == 1
    assert "Omit" in function_schema["properties"][optional_id]["description"]
    mcp_schema = next(schema for schema in TOOL_SCHEMAS if schema["name"] == tool_name)
    assert function_schema == mcp_schema["inputSchema"]


def test_run_acceptance_rejects_wrong_file_before_mcp_and_stops_ollama(monkeypatch, tmp_path):
    expected_path = tmp_path / "expected.xodr"
    wrong_path = tmp_path / "wrong.xodr"
    expected_path.write_text("<OpenDRIVE />", encoding="utf-8")
    wrong_path.write_text("<OpenDRIVE />", encoding="utf-8")

    class StartedOllama:
        def __init__(self):
            self.terminated = False
            self.waited = False

        def poll(self):
            return None

        def terminate(self):
            self.terminated = True

        def wait(self, timeout=None):
            self.waited = True
            return 0

    ollama_process = StartedOllama()
    monkeypatch.setattr(ollama_acceptance, "ensure_ollama", lambda host: ollama_process)
    monkeypatch.setattr(ollama_acceptance, "choose_qwen_model", lambda host, model: "qwen-test")
    monkeypatch.setattr(
        ollama_acceptance,
        "ask_llm_for_tool_call",
        lambda host, model, file_path, prompt, allowed_tool_names: {
            "name": "summarize_map",
            "arguments": {"file_path": str(wrong_path)},
        },
    )
    monkeypatch.setattr(
        ollama_acceptance,
        "McpProcess",
        lambda: pytest.fail("MCP must not execute an LLM call for the wrong corpus file"),
    )

    with pytest.raises(ollama_acceptance.LlmToolCallValidationError) as raised:
        ollama_acceptance.run_acceptance(
            "http://127.0.0.1:11434",
            "qwen-test",
            str(expected_path),
            expect_tool="summarize_map",
            run_tool_probes=False,
        )

    assert raised.value.code == "UNEXPECTED_FILE_PATH"
    assert raised.value.arguments["file_path"] == str(wrong_path)
    assert ollama_process.terminated is True
    assert ollama_process.waited is True


def test_mcp_request_timeout_kills_hung_server(monkeypatch):
    class Process:
        def __init__(self):
            self.stdin = io.StringIO()
            self.stdout = io.StringIO()
            self.stderr = io.StringIO()
            self.killed = False

        def poll(self):
            return None

        def terminate(self):
            self.killed = True

        def wait(self, timeout=None):
            return 0

    mcp = object.__new__(ollama_acceptance.McpProcess)
    mcp.process = Process()
    mcp.request_timeout = 0.01
    monkeypatch.setattr(ollama_acceptance.select, "select", lambda *args: ([], [], []))

    with pytest.raises(TimeoutError, match="MCP request timed out"):
        mcp.request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})

    assert mcp.process.killed is True


def test_default_single_file_acceptance_requires_only_tier1_tools(monkeypatch, tmp_path):
    file_path = tmp_path / "road.xodr"
    file_path.write_text("<OpenDRIVE />", encoding="utf-8")

    class Tier1Mcp:
        def request(self, payload):
            method = payload["method"]
            if method == "initialize":
                return {"result": {"serverInfo": {"name": "test"}}}
            if method == "tools/list":
                names = ["summarize_map", "list_roads", "list_lanes", "get_xyz", "validate_basic"]
                return {"result": {"tools": [{"name": name} for name in names]}}

            tool_name = payload["params"]["name"]
            result = {"ok": True, "backend": {"name": "libOpenDRIVE"}}
            if tool_name == "list_roads":
                result["roads"] = [{"road_id": "0"}]
            return {"result": {"content": [{"text": json.dumps(result)}]}}

        def close(self):
            return None

    monkeypatch.setattr(ollama_acceptance, "ensure_ollama", lambda host: None)
    monkeypatch.setattr(ollama_acceptance, "choose_qwen_model", lambda host, model: "qwen-test")
    monkeypatch.setattr(
        ollama_acceptance,
        "ask_llm_for_tool_call",
        lambda host, model, requested_path, prompt, allowed_tool_names: {
            "name": "summarize_map",
            "arguments": {"file_path": requested_path},
        },
    )
    monkeypatch.setattr(ollama_acceptance, "McpProcess", Tier1Mcp)

    result = ollama_acceptance.run_acceptance(
        "http://127.0.0.1:11434",
        "qwen-test",
        str(file_path),
    )

    assert result["ok"] is True
    assert set(result["tier1_results"]) == {
        "summarize_map",
        "list_roads",
        "list_lanes",
        "get_xyz",
        "validate_basic",
    }


def test_run_corpus_acceptance_records_every_file_and_classifies_results(tmp_path):
    corpus = _load_corpus_module()
    road_root = tmp_path / "example_road"
    road_dir = road_root / "NCAP"
    road_dir.mkdir(parents=True)
    files = [road_dir / "a.xodr", road_dir / "b.xodr", road_dir / "c.xodr"]
    for file_path in files:
        file_path.write_text("<OpenDRIVE />", encoding="utf-8")

    observed_paths = []

    def fake_runner(host, model, file_path, prompt, expect_tool, run_tool_probes):
        observed_paths.append(file_path)
        assert run_tool_probes is False
        if file_path.endswith("b.xodr"):
            raise ollama_acceptance.McpToolCallError(
                expect_tool,
                {
                    "ok": False,
                    "error": {
                        "code": "UNSUPPORTED_GEOMETRY",
                        "message": "File contains an unsupported geometry type.",
                    },
                },
                {"file_path": file_path},
            )
        if file_path.endswith("c.xodr"):
            raise RuntimeError("MCP transport stopped")
        return {
            "ok": True,
            "model": model,
            "llm_tool_call": {"name": expect_tool, "arguments": {"file_path": file_path}},
            "llm_mcp_result": {"backend": {"name": "libOpenDRIVE"}},
        }

    results = corpus.run_corpus_acceptance(
        files=corpus.discover_xodr_files(road_root),
        host="http://127.0.0.1:11434",
        model="qwen-test",
        prompt="Inspect {file_path}",
        expect_tool="get_road_geometry_summary",
        unsupported_error_codes={"UNSUPPORTED_GEOMETRY"},
        runner=fake_runner,
    )

    assert observed_paths == [str(path) for path in files]
    assert [result["status"] for result in results] == ["passed", "unsupported", "failed"]
    assert results[1]["error_code"] == "UNSUPPORTED_GEOMETRY"
    assert results[1]["reason"] == "File contains an unsupported geometry type."
    assert results[1]["actual_file_path"].endswith("b.xodr")
    assert results[2]["error_code"] == "RuntimeError"
    assert results[2]["reason"] == "MCP transport stopped"


def test_wrong_llm_file_is_failed_even_when_runner_returns_success(tmp_path):
    corpus = _load_corpus_module()
    expected_path = tmp_path / "expected.xodr"
    wrong_path = tmp_path / "wrong.xodr"

    def fake_runner(host, model, file_path, prompt, expect_tool, run_tool_probes):
        return {
            "ok": True,
            "model": model,
            "llm_tool_call": {
                "name": expect_tool,
                "arguments": {"file_path": str(wrong_path)},
            },
            "llm_mcp_result": {"backend": {"name": "libOpenDRIVE"}},
        }

    results = corpus.run_corpus_acceptance(
        files=[expected_path],
        host="http://127.0.0.1:11434",
        model="qwen-test",
        prompt="Inspect {file_path}",
        expect_tool="get_road_geometry_summary",
        unsupported_error_codes=set(),
        runner=fake_runner,
    )

    assert results[0]["status"] == "failed"
    assert results[0]["error_code"] == "UNEXPECTED_FILE_PATH"
    assert results[0]["actual_file_path"] == str(wrong_path)


def test_wrong_tool_error_cannot_be_classified_as_unsupported():
    corpus = _load_corpus_module()

    result = corpus.classify_error(
        "example_road/NCAP/a.xodr",
        "qwen-test",
        "get_road_geometry_summary",
        ollama_acceptance.McpToolCallError(
            "wrong_tool",
            {
                "ok": False,
                "error": {"code": "UNSUPPORTED_GEOMETRY", "message": "unsupported"},
            },
            {"file_path": "example_road/NCAP/a.xodr"},
        ),
        {"UNSUPPORTED_GEOMETRY"},
    )

    assert result["status"] == "failed"
    assert result["error_code"] == "UNEXPECTED_TOOL"


def test_unsupported_without_reason_is_failed():
    corpus = _load_corpus_module()

    result = corpus.classify_error(
        "example_road/NCAP/a.xodr",
        "qwen-test",
        "get_road_geometry_summary",
        ollama_acceptance.McpToolCallError(
            "get_road_geometry_summary",
            {"ok": False, "error": {"code": "UNSUPPORTED_GEOMETRY", "message": ""}},
            {"file_path": "example_road/NCAP/a.xodr"},
        ),
        {"UNSUPPORTED_GEOMETRY"},
    )

    assert result["status"] == "failed"
    assert result["error_code"] == "UNSUPPORTED_GEOMETRY"
    assert result["reason"] == "Unsupported result did not include an explicit reason."


def test_write_reports_places_markdown_beside_each_road_collection(tmp_path):
    corpus = _load_corpus_module()
    road_root = tmp_path / "example_road"
    ncap_dir = road_root / "NCAP"
    demo_dir = road_root / "demo"
    ncap_dir.mkdir(parents=True)
    demo_dir.mkdir(parents=True)
    results = [
        {
            "file_path": str(ncap_dir / "a.xodr"),
            "status": "passed",
            "model": "qwen-test",
            "expected_tool": "get_road_geometry_summary",
            "actual_tool": "get_road_geometry_summary",
            "actual_file_path": str(ncap_dir / "a.xodr"),
            "backend": "libOpenDRIVE",
            "error_code": None,
            "reason": None,
        },
        {
            "file_path": str(demo_dir / "b.xodr"),
            "status": "unsupported",
            "model": "qwen-test",
            "expected_tool": "get_road_geometry_summary",
            "actual_tool": "get_road_geometry_summary",
            "actual_file_path": str(demo_dir / "b.xodr"),
            "backend": "libOpenDRIVE",
            "error_code": "UNSUPPORTED_GEOMETRY",
            "reason": "paramPoly3 is outside this tool's scope",
        },
    ]

    report_paths = corpus.write_reports(
        results,
        model="qwen-test",
        expected_tool="get_road_geometry_summary",
        prompt="Inspect {file_path}",
        unsupported_error_codes={"UNSUPPORTED_GEOMETRY"},
        generated_at="2026-07-14T12:00:00Z",
    )

    report_name = "LLM_ACCEPTANCE.get_road_geometry_summary.md"
    assert report_paths == [demo_dir / report_name, ncap_dir / report_name]
    ncap_report = (ncap_dir / report_name).read_text(encoding="utf-8")
    demo_report = (demo_dir / report_name).read_text(encoding="utf-8")
    assert "Generated: `2026-07-14T12:00:00Z`" in ncap_report
    assert "Model: `qwen-test`" in ncap_report
    assert "Expected tool: `get_road_geometry_summary`" in ncap_report
    assert "Passed: **1**" in ncap_report
    assert "a.xodr | `passed`" in ncap_report
    assert str(ncap_dir / "a.xodr") in ncap_report
    assert "libOpenDRIVE" in ncap_report
    assert "Unsupported: **1**" in demo_report
    assert "UNSUPPORTED_GEOMETRY" in demo_report
    assert "paramPoly3 is outside this tool's scope" in demo_report


def test_global_setup_failure_produces_failed_result_for_every_file(tmp_path):
    corpus = _load_corpus_module()
    files = [tmp_path / "a.xodr", tmp_path / "b.xodr"]

    results = corpus.failure_results_for_files(
        files,
        model="qwen-test",
        expected_tool="summarize_map",
        error=RuntimeError("Ollama is unavailable"),
    )

    assert [result["file_path"] for result in results] == [str(path) for path in files]
    assert [result["status"] for result in results] == ["failed", "failed"]
    assert all(result["reason"] == "Ollama is unavailable" for result in results)
