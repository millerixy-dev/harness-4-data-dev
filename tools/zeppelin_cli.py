"""Zeppelin CLI — thin Python entrypoint for notebook operations.

Existing shell scripts delegate to this module.  The module exposes a
command-line interface that mirrors the legacy zeppelin_ops.sh commands
and prints structured results as JSON plus legacy compatibility fields.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from integrations.zeppelin_client import (
    FakeZeppelinTransport,
    ZeppelinRestClient,
    build_paragraph_text,
    detect_high_risk_sql,
    extract_embedded_spark_sql,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Zeppelin notebook operations")
    sub = parser.add_subparsers(dest="command", required=True)

    _add_run_paragraph_parser(sub)
    _add_run_existing_paragraph_parser(sub)
    _add_diagnose_rerun_parser(sub)
    _add_create_notebook_parser(sub)
    _add_create_and_run_parser(sub)

    return parser


def _common_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--host", required=True)
    p.add_argument("--user", required=True)
    p.add_argument("--password", required=True)
    p.add_argument("--note-id", default="")
    p.add_argument("--note-path", default="")
    p.add_argument("--default-group", default="spark")
    p.add_argument("--create-if-missing", action="store_true", default=False)
    p.add_argument("--run-mode", choices=["async", "sync"], default="async")
    p.add_argument("--poll-interval", type=float, default=10.0)
    p.add_argument("--poll-timeout", type=float, default=3600.0)


def _add_run_paragraph_parser(sub: Any) -> None:
    p = sub.add_parser("run-paragraph")
    _common_args(p)
    p.add_argument("--lang", required=True)
    p.add_argument("--title", default="")
    p.add_argument("--code", default="")
    p.add_argument("--code-file", type=Path, default=None)


def _add_run_existing_paragraph_parser(sub: Any) -> None:
    p = sub.add_parser("run-existing-paragraph")
    _common_args(p)
    p.add_argument("--paragraph-id", default="")
    p.add_argument("--paragraph-title", default="")


def _add_diagnose_rerun_parser(sub: Any) -> None:
    p = sub.add_parser("diagnose-rerun")
    _common_args(p)
    p.add_argument("--lang", required=True)
    p.add_argument("--code", default="")
    p.add_argument("--code-file", type=Path, default=None)
    p.add_argument("--title", default="")


def _add_create_notebook_parser(sub: Any) -> None:
    p = sub.add_parser("create-notebook")
    _common_args(p)


def _add_create_and_run_parser(sub: Any) -> None:
    p = sub.add_parser("create-and-run")
    _common_args(p)
    p.add_argument("--lang", default="sql")
    p.add_argument("--code", default="")
    p.add_argument("--code-file", type=Path, default=None)
    p.add_argument("--title", default="")


def render_compatibility_lines(result: dict[str, Any]) -> list[str]:
    """Format a structured result into legacy line-oriented compatibility output."""
    fields = {
        "NOTE_ID": result.get("note_id", ""),
        "NOTE_PATH": result.get("note_path", ""),
        "PARAGRAPH_ID": result.get("paragraph_id", ""),
        "STATUS": result.get("status", ""),
        "RUN_MODE": result.get("run_mode", ""),
        "RECOVERY_RETRY_COUNT": result.get("recovery_retry_count", 0),
        "RECOVERY_DETAIL": result.get("recovery_detail", "NONE"),
        "REVIEW_REQUIRED": 1 if result.get("review_required") else 0,
        "RUN_SUBMITTED": 1 if result.get("run_submitted") else 0,
    }
    return [f"{k}={v}" for k, v in fields.items()]


def strip_credentials(result: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in result.items() if k not in ("username", "password")}


def _resolve_code_from_args(args: argparse.Namespace) -> str:
    if args.code_file:
        return args.code_file.read_text(encoding="utf-8")
    return args.code or ""


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    code = _resolve_code_from_args(args)

    # Safety scan for SQL and PySpark paragraphs (PySpark inspects spark.sql bodies).
    matches: list[str] = []
    if code and getattr(args, "lang", None) == "sql":
        matches = detect_high_risk_sql(code)
    elif code and getattr(args, "lang", None) == "pyspark":
        for body in extract_embedded_spark_sql(code):
            for match in detect_high_risk_sql(body):
                if match not in matches:
                    matches.append(match)
    if matches:
        result: dict[str, Any] = {
            "note_id": args.note_id,
            "note_path": args.note_path,
            "paragraph_id": "",
            "status": "REVIEW_REQUIRED",
            "run_mode": args.run_mode,
            "review_required": True,
            "matched_rules": matches,
            "run_submitted": False,
            "recovery_retry_count": 0,
            "recovery_detail": "NONE",
            "key_logs": f"High-risk SQL blocked: {', '.join(matches)}",
        }
        for line in render_compatibility_lines(result):
            print(line)
        print(json.dumps(strip_credentials(result)))
        return 3

    # Legacy stubs for interactive quick smoke tests in absent of a
    # real HTTP transport.  Real execution will come with the CLI-to-
    # transport wiring in the compatibility wrapper.
    _print_result({"status": "STUB", "note_id": args.note_id})

    return 0


def _print_result(result: dict[str, Any]) -> None:
    sanitized = strip_credentials(result)
    for line in render_compatibility_lines(sanitized):
        print(line)
    print(json.dumps(sanitized))


if __name__ == "__main__":
    sys.exit(main())