from __future__ import annotations

import argparse
import json
import os
import re
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from example_road_tier1_probe import discover_xodr_files
    from ollama_mcp_acceptance import (
        DEFAULT_HOST,
        LlmToolCallValidationError,
        McpToolCallError,
        choose_qwen_model,
        ensure_ollama,
        run_acceptance,
        terminate_process,
        validate_llm_tool_call,
    )
except ModuleNotFoundError:
    from scripts.example_road_tier1_probe import discover_xodr_files
    from scripts.ollama_mcp_acceptance import (
        DEFAULT_HOST,
        LlmToolCallValidationError,
        McpToolCallError,
        choose_qwen_model,
        ensure_ollama,
        run_acceptance,
        terminate_process,
        validate_llm_tool_call,
    )


AcceptanceRunner = Callable[
    [str, str | None, str, str | None, str | None, bool],
    dict[str, Any],
]


def _result_base(file_path: str, model: str, expected_tool: str) -> dict[str, Any]:
    return {
        "file_path": file_path,
        "model": model,
        "expected_tool": expected_tool,
        "actual_tool": None,
        "actual_file_path": None,
        "backend": None,
    }


def classify_error(
    file_path: str,
    model: str,
    expected_tool: str,
    error: Exception,
    unsupported_error_codes: set[str],
) -> dict[str, Any]:
    result = _result_base(file_path, model, expected_tool)
    if isinstance(error, LlmToolCallValidationError):
        result.update(
            {
                "status": "failed",
                "actual_tool": error.actual_tool,
                "actual_file_path": error.arguments.get("file_path"),
                "error_code": error.code,
                "reason": str(error),
            }
        )
        return result

    if isinstance(error, McpToolCallError):
        tool_error = error.result.get("error") or {}
        error_code = str(tool_error.get("code") or "MCP_TOOL_FAILED")
        reason = str(tool_error.get("message") or "").strip()
        actual_file_path = error.arguments.get("file_path")
        expected_path = Path(file_path).expanduser().resolve()
        actual_path = (
            Path(actual_file_path).expanduser().resolve()
            if isinstance(actual_file_path, str) and actual_file_path
            else None
        )
        if error.tool_name != expected_tool:
            status = "failed"
            error_code = "UNEXPECTED_TOOL"
            reason = f"Expected MCP tool {expected_tool}, got {error.tool_name}."
        elif actual_path != expected_path:
            status = "failed"
            error_code = "UNEXPECTED_FILE_PATH"
            reason = f"Expected MCP file_path {file_path}, got {actual_file_path}."
        elif error_code in unsupported_error_codes and reason:
            status = "unsupported"
        else:
            status = "failed"
            if error_code in unsupported_error_codes and not reason:
                reason = "Unsupported result did not include an explicit reason."
            elif not reason:
                reason = str(error)
        result.update(
            {
                "status": status,
                "actual_tool": error.tool_name,
                "actual_file_path": actual_file_path,
                "backend": (error.result.get("backend") or {}).get("name"),
                "error_code": error_code,
                "reason": reason,
            }
        )
        return result

    result.update(
        {
            "status": "failed",
            "actual_tool": None,
            "error_code": type(error).__name__,
            "reason": str(error) or "Acceptance failed without an error message.",
        }
    )
    return result


def run_corpus_acceptance(
    files: list[Path],
    host: str,
    model: str,
    prompt: str,
    expect_tool: str,
    unsupported_error_codes: set[str],
    runner: AcceptanceRunner = run_acceptance,
) -> list[dict[str, Any]]:
    results = []
    for file_path in files:
        path_text = str(file_path)
        try:
            acceptance = runner(host, model, path_text, prompt, expect_tool, False)
            tool_call = acceptance.get("llm_tool_call") or {}
            validate_llm_tool_call(tool_call, expect_tool, path_text)
            actual_tool = tool_call["name"]
            actual_file_path = tool_call["arguments"]["file_path"]
            result = _result_base(path_text, acceptance.get("model") or model, expect_tool)
            result.update(
                {
                    "status": "passed",
                    "actual_tool": actual_tool,
                    "actual_file_path": actual_file_path,
                    "backend": (acceptance.get("llm_mcp_result", {}).get("backend") or {}).get(
                        "name"
                    ),
                    "error_code": None,
                    "reason": None,
                }
            )
        except Exception as error:
            result = classify_error(
                path_text,
                model,
                expect_tool,
                error,
                unsupported_error_codes,
            )
        results.append(result)
    return results


def failure_results_for_files(
    files: list[Path],
    model: str,
    expected_tool: str,
    error: Exception,
) -> list[dict[str, Any]]:
    return [
        classify_error(str(file_path), model, expected_tool, error, set())
        for file_path in files
    ]


def _markdown_cell(value: Any) -> str:
    if value is None or value == "":
        return "-"
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_report(
    results: list[dict[str, Any]],
    model: str,
    expected_tool: str,
    prompt: str,
    unsupported_error_codes: set[str],
    generated_at: str,
) -> str:
    counts = {
        status: sum(result["status"] == status for result in results)
        for status in ("passed", "unsupported", "failed")
    }
    lines = [
        "# Local LLM Acceptance",
        "",
        f"Generated: `{generated_at}`",
        f"Model: `{model}`",
        f"Expected tool: `{expected_tool}`",
        f"Prompt: `{_markdown_cell(prompt)}`",
        "Accepted unsupported codes: "
        + (
            ", ".join(f"`{code}`" for code in sorted(unsupported_error_codes))
            if unsupported_error_codes
            else "none"
        ),
        "",
        f"Total: **{len(results)}**",
        f"Passed: **{counts['passed']}**",
        f"Unsupported: **{counts['unsupported']}**",
        f"Failed: **{counts['failed']}**",
        "",
        "| Road file | Status | Actual file_path | Actual tool | Backend | Error code | Reason |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for result in sorted(results, key=lambda item: item["file_path"]):
        lines.append(
            "| "
            + " | ".join(
                [
                    _markdown_cell(Path(result["file_path"]).name),
                    f"`{_markdown_cell(result['status'])}`",
                    _markdown_cell(result.get("actual_file_path")),
                    _markdown_cell(result.get("actual_tool")),
                    _markdown_cell(result.get("backend")),
                    _markdown_cell(result.get("error_code")),
                    _markdown_cell(result.get("reason")),
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "`unsupported` records a documented capability boundary. `failed` requires investigation.",
            "",
        ]
    )
    return "\n".join(lines)


def write_reports(
    results: list[dict[str, Any]],
    model: str,
    expected_tool: str,
    prompt: str,
    unsupported_error_codes: set[str],
    generated_at: str | None = None,
) -> list[Path]:
    timestamp = generated_at or (
        datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    )
    by_parent: dict[Path, list[dict[str, Any]]] = defaultdict(list)
    for result in results:
        by_parent[Path(result["file_path"]).parent].append(result)

    report_tool = re.sub(r"[^A-Za-z0-9_.-]+", "_", expected_tool).strip("._") or "tool"
    report_paths = []
    for parent in sorted(by_parent, key=lambda path: str(path).lower()):
        report_path = parent / f"LLM_ACCEPTANCE.{report_tool}.md"
        report_path.write_text(
            render_report(
                by_parent[parent],
                model,
                expected_tool,
                prompt,
                unsupported_error_codes,
                timestamp,
            ),
            encoding="utf-8",
        )
        report_paths.append(report_path)
    return report_paths


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run a local LLM-to-MCP acceptance case against every example-road file."
    )
    parser.add_argument(
        "road_root",
        nargs="?",
        default="example_road",
        help="Root directory containing example .xodr files.",
    )
    parser.add_argument("--host", default=os.environ.get("OLLAMA_HOST", DEFAULT_HOST))
    parser.add_argument("--model", default=os.environ.get("OLLAMA_MODEL"))
    parser.add_argument(
        "--prompt",
        default="Summarize {file_path} with the summarize_map tool.",
        help="Tool-specific prompt; must contain {file_path}.",
    )
    parser.add_argument("--expect-tool", default="summarize_map")
    parser.add_argument(
        "--unsupported-code",
        action="append",
        default=[],
        help="Documented unsupported error code accepted for this tool; may be repeated.",
    )
    args = parser.parse_args()

    if "{file_path}" not in args.prompt:
        raise SystemExit("--prompt must contain the {file_path} placeholder.")

    road_root = Path(args.road_root)
    files = discover_xodr_files(road_root)
    if not files:
        raise SystemExit(f"No .xodr files found under {road_root}")

    host = args.host.rstrip("/")
    unsupported_error_codes = set(args.unsupported_code)
    ollama_process = None
    model = args.model or "unavailable"
    try:
        ollama_process = ensure_ollama(host)
        model = choose_qwen_model(host, args.model)
        results = run_corpus_acceptance(
            files=files,
            host=host,
            model=model,
            prompt=args.prompt,
            expect_tool=args.expect_tool,
            unsupported_error_codes=unsupported_error_codes,
        )
    except Exception as error:
        results = failure_results_for_files(files, model, args.expect_tool, error)
    finally:
        if ollama_process is not None:
            terminate_process(ollama_process)

    report_paths = write_reports(
        results,
        model,
        args.expect_tool,
        args.prompt,
        unsupported_error_codes,
    )
    print(
        json.dumps(
            {
                "results": results,
                "reports": [str(path) for path in report_paths],
            },
            indent=2,
        )
    )
    failed = [result["file_path"] for result in results if result["status"] == "failed"]
    if failed:
        raise SystemExit("LLM acceptance failed for: " + ", ".join(failed))


if __name__ == "__main__":
    main()
