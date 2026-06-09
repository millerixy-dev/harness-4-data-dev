"""Zeppelin REST client for development-time SparkSQL/PySpark/Shell paragraph execution.

This module owns Zeppelin operations originally implemented in
`skills/zeppelin-notebook-sparksql/scripts/zeppelin_ops.sh`. Higher-level
workflow code calls this client, and shell scripts become thin wrappers.

Safety, paragraph construction, and language normalization helpers live here
as pure functions so they can be unit tested without a live Zeppelin instance.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol


_LANG_ALIASES: dict[str, str] = {
    "sql": "sql",
    "spark.sql": "sql",
    "pyspark": "pyspark",
    "spark.pyspark": "pyspark",
    "python": "pyspark",
    "sh": "sh",
    "shell": "sh",
    "bash": "sh",
}

_MAGIC_BY_LANG: dict[str, str] = {
    "sql": "%spark.sql",
    "pyspark": "%spark.pyspark",
    "sh": "%sh",
}


_HIGH_RISK_PATTERNS: list[tuple[str, str]] = [
    ("DROP TABLE", r"(^|[^a-z0-9_])drop\s+table([^a-z0-9_]|$)"),
    ("DROP DATABASE/SCHEMA", r"(^|[^a-z0-9_])drop\s+(database|schema)([^a-z0-9_]|$)"),
    ("TRUNCATE TABLE", r"(^|[^a-z0-9_])truncate\s+table([^a-z0-9_]|$)"),
    (
        "INSERT OVERWRITE DIRECTORY",
        r"(^|[^a-z0-9_])insert\s+overwrite\s+directory([^a-z0-9_]|$)",
    ),
    ("INSERT OVERWRITE", r"(^|[^a-z0-9_])insert\s+overwrite([^a-z0-9_]|$)"),
    ("DELETE FROM", r"(^|[^a-z0-9_])delete\s+from([^a-z0-9_]|$)"),
    (
        "UPDATE ... SET",
        r"(^|[^a-z0-9_])update\s+[a-z0-9_./`]+\s+set([^a-z0-9_]|$)",
    ),
    ("MERGE INTO", r"(^|[^a-z0-9_])merge\s+into([^a-z0-9_]|$)"),
    (
        "ALTER TABLE ... DROP PARTITION",
        r"(^|[^a-z0-9_])alter\s+table\s+[^;]+\s+drop\s+partition([^a-z0-9_]|$)",
    ),
]


def normalize_lang(lang: str) -> str:
    """Map legacy shell language aliases to canonical Zeppelin lang names."""
    key = lang.strip().lower()
    if key not in _LANG_ALIASES:
        raise ValueError(f"Unsupported lang: {lang} (expected sql|pyspark|sh)")
    return _LANG_ALIASES[key]


def build_paragraph_text(lang: str, code: str) -> str:
    """Build a Zeppelin paragraph body with the correct interpreter magic prefix."""
    canonical = normalize_lang(lang)
    return f"{_MAGIC_BY_LANG[canonical]}\n{code}"


def strip_magic_prefix(text: str) -> str:
    """Remove the first-line interpreter magic if present."""
    if not text:
        return text
    lines = text.splitlines()
    first = lines[0].strip()
    if first in _MAGIC_BY_LANG.values():
        return "\n".join(lines[1:])
    return text


def _strip_for_safety_scan(text: str) -> str:
    """Strip leading magic, comments, and collapse whitespace for safety scanning."""
    body = strip_magic_prefix(text)
    # Remove block comments first.
    body = re.sub(r"/\*.*?\*/", " ", body, flags=re.DOTALL)
    # Remove line comments (-- ...).
    body = re.sub(r"--[^\n]*", " ", body)
    body = body.lower()
    body = re.sub(r"[\r\n\t]+", " ", body)
    body = re.sub(r"\s+", " ", body)
    return body.strip()


def detect_high_risk_sql(text: str) -> list[str]:
    """Return matched high-risk SQL pattern labels for the given paragraph text.

    An empty list indicates that the text is safe to submit.
    """
    normalized = _strip_for_safety_scan(text)
    if not normalized:
        return []
    matches: list[str] = []
    for label, pattern in _HIGH_RISK_PATTERNS:
        if re.search(pattern, normalized):
            if label not in matches:
                matches.append(label)
    return matches


_SPARK_SQL_CALL = re.compile(
    r"""spark\.sql\(\s*(?P<quote>'''|\"\"\"|'|")(?P<body>.*?)(?P=quote)\s*\)""",
    re.DOTALL,
)


def extract_embedded_spark_sql(code: str) -> list[str]:
    """Return SQL bodies extracted from PySpark `spark.sql(...)` calls.

    Handles single quotes, double quotes, and triple-quoted strings. Returns
    an empty list when no `spark.sql(...)` call is found, so safety scanning
    can degrade to a no-op for non-SQL PySpark paragraphs.
    """
    if not code:
        return []
    return [match.group("body") for match in _SPARK_SQL_CALL.finditer(code)]


class ZeppelinClient:
    """Stub-mode Zeppelin client used by run-package workflows.

    Real REST mode will be implemented in subsequent phases. Stub mode keeps
    deterministic behavior for local tests and the end-to-end MVP runner.
    """

    def __init__(self, mode: str = "stub"):
        if mode != "stub":
            raise ValueError("Only stub mode is implemented in the MVP")
        self.mode = mode

    def execute_sql(self, sql: str, run_id: str, output_path: Path | str) -> dict[str, Any]:
        status = "error" if "FAIL_FROM_STUB" in sql else "success"
        result = {
            "status": status,
            "run_id": run_id,
            "paragraph_ref": f"stub://zeppelin/{run_id}",
            "row_count": 0 if status == "success" else None,
            "sample_rows": [] if status == "success" else None,
            "error": (
                f"Stub execution failed for SQL containing FAIL_FROM_STUB: {sql}"
                if status == "error"
                else None
            ),
        }
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result


class ZeppelinTransport(Protocol):
    """Minimal HTTP transport surface used by the REST client.

    Returning a dict keeps the contract dependency-free; production use can
    plug in a `requests`-backed transport that implements the same shape.
    """

    def request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        data: dict[str, str] | None = None,
        cookies: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        ...


class FakeZeppelinTransport:
    """In-memory transport for tests, mapping (method, path) -> response.

    Each response is a dict with keys: status_code, json, cookies (optional).
    Calls made through the transport are recorded for assertion.
    """

    def __init__(self, responses: dict[tuple[str, str], dict[str, Any]]):
        self.responses = responses
        self.calls: list[dict[str, Any]] = []

    def request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        data: dict[str, str] | None = None,
        cookies: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        self.calls.append({
            "method": method,
            "path": path,
            "json": json,
            "data": data,
            "cookies": cookies,
        })
        key = (method.upper(), path)
        if key not in self.responses:
            raise AssertionError(f"FakeZeppelinTransport: unexpected request {key}")
        return self.responses[key]


class ZeppelinRestClient:
    """REST client for Zeppelin notebook and paragraph operations.

    Uses an injected transport so the same code can be exercised against a
    fake in tests and against a real HTTP backend in production.
    """

    def __init__(self, host: str, transport: ZeppelinTransport):
        if not host:
            raise ValueError("host is required")
        self.host = host.rstrip("/")
        self.transport = transport
        self.cookies: dict[str, str] = {}

    # --- Authentication -------------------------------------------------

    def login(self, username: str, password: str) -> None:
        response = self.transport.request(
            "POST",
            "/api/login",
            data={"userName": username, "password": password},
        )
        self._require_ok(response, "Login failed")
        self.cookies = dict(response.get("cookies") or {})

    # --- Notebook operations -------------------------------------------

    def create_notebook(self, path: str, default_group: str = "spark") -> str:
        response = self._post(
            "/api/notebook",
            json={"name": path, "defaultInterpreterGroup": default_group},
        )
        self._require_ok(response, "Create notebook failed")
        body = self._body(response)
        if not body or not isinstance(body, str):
            raise RuntimeError(f"Create notebook returned empty id: {response}")
        return body

    def find_note_id_by_path(self, path: str) -> str | None:
        response = self._get("/api/notebook")
        self._require_ok(response, "List notebooks failed")
        target = f"/{path}"
        for note in self._body(response) or []:
            if note.get("path") == target:
                return note.get("id")
        return None

    # --- Paragraph operations ------------------------------------------

    def create_paragraph(self, note_id: str, title: str, text: str) -> str:
        response = self._post(
            f"/api/notebook/{note_id}/paragraph",
            json={"title": title, "text": text},
        )
        self._require_ok(response, "Create paragraph failed")
        body = self._body(response)
        if not body or not isinstance(body, str):
            raise RuntimeError(f"Create paragraph returned empty id: {response}")
        return body

    def get_paragraph(self, note_id: str, paragraph_id: str) -> dict[str, Any]:
        response = self._get(f"/api/notebook/{note_id}/paragraph/{paragraph_id}")
        self._require_ok(response, "Get paragraph failed")
        return self._body(response) or {}

    def update_paragraph_text(self, note_id: str, paragraph_id: str, title: str, text: str) -> None:
        response = self._put(
            f"/api/notebook/{note_id}/paragraph/{paragraph_id}",
            json={"title": title, "text": text},
        )
        self._require_ok(response, "Update paragraph failed")

    def find_paragraph_id_by_title(self, note_id: str, title: str) -> str | None:
        response = self._get(f"/api/notebook/{note_id}")
        self._require_ok(response, "Get notebook failed")
        paragraphs = (self._body(response) or {}).get("paragraphs") or []
        matches = [p for p in paragraphs if p.get("title") == title]
        if not matches:
            return None
        return matches[-1].get("id")

    # --- HTTP helpers ---------------------------------------------------

    def _get(self, path: str) -> dict[str, Any]:
        return self.transport.request("GET", path, cookies=self.cookies)

    def _post(self, path: str, json: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.transport.request("POST", path, json=json, cookies=self.cookies)

    def _put(self, path: str, json: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.transport.request("PUT", path, json=json, cookies=self.cookies)

    def _delete(self, path: str) -> dict[str, Any]:
        return self.transport.request("DELETE", path, cookies=self.cookies)

    @staticmethod
    def _require_ok(response: dict[str, Any], message: str) -> None:
        status = (response.get("json") or {}).get("status")
        if status != "OK":
            raise RuntimeError(f"{message}: {response}")

    @staticmethod
    def _body(response: dict[str, Any]) -> Any:
        return (response.get("json") or {}).get("body")

    # --- Execution ------------------------------------------------------

    def _pre_submit_safety_check(
        self,
        *,
        note_id: str,
        paragraph_id: str,
        paragraph_text: str | None,
        run_mode: str,
    ) -> dict[str, Any] | None:
        """Return a REVIEW_REQUIRED result if paragraph text trips the safety gate.

        Returns None when safe to submit. The gate runs only when caller
        supplies paragraph text — otherwise we degrade to the legacy
        submit-then-poll behavior so existing tests and callers keep working.
        """
        if not paragraph_text:
            return None
        matches = detect_high_risk_sql(paragraph_text)
        embedded = extract_embedded_spark_sql(paragraph_text)
        for body in embedded:
            for match in detect_high_risk_sql(body):
                if match not in matches:
                    matches.append(match)
        if not matches:
            return None
        return self._build_result(
            note_id=note_id,
            paragraph_id=paragraph_id,
            run_mode=run_mode,
            status="REVIEW_REQUIRED",
            run_submitted=False,
            key_logs=f"Blocked by client safety gate: {', '.join(matches)}",
            raw_response={},
            review_required=True,
            matched_rules=matches,
        )

    def run_paragraph_sync(
        self,
        note_id: str,
        paragraph_id: str,
        paragraph_text: str | None = None,
    ) -> dict[str, Any]:
        blocked = self._pre_submit_safety_check(
            note_id=note_id,
            paragraph_id=paragraph_id,
            paragraph_text=paragraph_text,
            run_mode="sync",
        )
        if blocked is not None:
            return blocked
        response = self._post(f"/api/notebook/{note_id}/run/{paragraph_id}")
        body = self._body(response) or {}
        code = body.get("code")
        status = self._normalize_terminal_status(code)
        return self._build_result(
            note_id=note_id,
            paragraph_id=paragraph_id,
            run_mode="sync",
            status=status,
            run_submitted=True,
            key_logs=_extract_msg_lines(body),
            raw_response=response,
        )

    def run_paragraph_async(
        self,
        note_id: str,
        paragraph_id: str,
        poll_interval_seconds: float = 10.0,
        poll_timeout_seconds: float = 3600.0,
        sleep: Callable[[float], None] | None = None,
        now: Callable[[], float] | None = None,
        paragraph_text: str | None = None,
    ) -> dict[str, Any]:
        blocked = self._pre_submit_safety_check(
            note_id=note_id,
            paragraph_id=paragraph_id,
            paragraph_text=paragraph_text,
            run_mode="async",
        )
        if blocked is not None:
            return blocked
        sleep_fn = sleep if sleep is not None else time.sleep
        now_fn = now if now is not None else time.monotonic

        submit = self._post(f"/api/notebook/job/{note_id}/{paragraph_id}")
        if (submit.get("json") or {}).get("status") != "OK":
            return self._build_result(
                note_id=note_id,
                paragraph_id=paragraph_id,
                run_mode="async",
                status="ERROR",
                run_submitted=False,
                key_logs="Submit rejected by Zeppelin",
                raw_response=submit,
            )

        deadline = now_fn() + poll_timeout_seconds
        last_response: dict[str, Any] = submit
        while True:
            poll = self.get_paragraph(note_id, paragraph_id)
            last_response = {"status_code": 200, "json": {"status": "OK", "body": poll}}
            paragraph_status = poll.get("status")
            results = poll.get("results") or {}
            code = results.get("code")
            if code == "SUCCESS":
                return self._build_result(
                    note_id=note_id,
                    paragraph_id=paragraph_id,
                    run_mode="async",
                    status="SUCCESS",
                    run_submitted=True,
                    key_logs=_extract_msg_lines({"msg": results.get("msg")}),
                    raw_response=last_response,
                )
            if code in {"ERROR", "ABORT"} or paragraph_status in {"ERROR", "ABORT"}:
                return self._build_result(
                    note_id=note_id,
                    paragraph_id=paragraph_id,
                    run_mode="async",
                    status=code or paragraph_status or "ERROR",
                    run_submitted=True,
                    key_logs=_extract_msg_lines({"msg": results.get("msg")}),
                    raw_response=last_response,
                )
            if paragraph_status == "FINISHED" and not code:
                return self._build_result(
                    note_id=note_id,
                    paragraph_id=paragraph_id,
                    run_mode="async",
                    status="FINISHED",
                    run_submitted=True,
                    key_logs=_extract_msg_lines({"msg": results.get("msg")}),
                    raw_response=last_response,
                )
            if now_fn() >= deadline:
                return self._build_result(
                    note_id=note_id,
                    paragraph_id=paragraph_id,
                    run_mode="async",
                    status="TIMEOUT",
                    run_submitted=True,
                    key_logs="Polling timeout exceeded",
                    raw_response=last_response,
                )
            sleep_fn(poll_interval_seconds)

    # --- Internal helpers ---------------------------------------------

    @staticmethod
    def _normalize_terminal_status(code: str | None) -> str:
        if code in {"SUCCESS", "ERROR", "ABORT", "FINISHED", "TIMEOUT"}:
            return code
        return "ERROR"

    @staticmethod
    def _build_result(
        *,
        note_id: str,
        paragraph_id: str,
        run_mode: str,
        status: str,
        run_submitted: bool,
        key_logs: str,
        raw_response: dict[str, Any],
        note_path: str = "",
        review_required: bool = False,
        matched_rules: list[str] | None = None,
        recovery_retry_count: int = 0,
        recovery_detail: str = "NONE",
    ) -> dict[str, Any]:
        return {
            "note_id": note_id,
            "note_path": note_path,
            "paragraph_id": paragraph_id,
            "run_mode": run_mode,
            "status": status,
            "review_required": review_required,
            "matched_rules": matched_rules or [],
            "run_submitted": run_submitted,
            "recovery_retry_count": recovery_retry_count,
            "recovery_detail": recovery_detail,
            "key_logs": key_logs,
            "raw_response": raw_response,
        }


    # --- Recovery ------------------------------------------------------

    def stop_paragraph_job(self, note_id: str, paragraph_id: str) -> None:
        response = self._delete(f"/api/notebook/job/{note_id}/{paragraph_id}")
        self._require_ok(response, "Stop paragraph job failed")

    def restart_bound_interpreter(self, note_id: str, paragraph_text: str) -> str:
        setting_name = extract_interpreter_setting_name({"text": paragraph_text})
        if not setting_name:
            return "SKIPPED_NO_INTERPRETER_MAGIC"
        response = self._get("/api/interpreter/setting")
        if (response.get("json") or {}).get("status") != "OK":
            return f"FAILED_LIST_INTERPRETER_SETTINGS_{response}"
        settings = self._body(response) or []
        match = next(
            (s for s in settings if s.get("name") == setting_name or s.get("group") == setting_name),
            None,
        )
        if not match:
            return f"FAILED_INTERPRETER_SETTING_NOT_FOUND_{setting_name}"
        setting_id = match["id"]
        restart_response = self._put(
            f"/api/interpreter/setting/restart/{setting_id}",
            json={"noteId": note_id},
        )
        if (restart_response.get("json") or {}).get("status") != "OK":
            return f"FAILED_RESTART_INTERPRETER_{setting_name}_{setting_id}"
        return f"RESTARTED_INTERPRETER_{setting_name}_{setting_id}"

    def run_paragraph_with_recovery(
        self,
        note_id: str,
        paragraph_id: str,
        max_retries: int = 2,
        poll_interval_seconds: float = 0.0,
        poll_timeout_seconds: float = 60.0,
        sleep: Callable[[float], None] | None = None,
        now: Callable[[], float] | None = None,
    ) -> dict[str, Any]:
        attempt = 0
        last_result = self.run_paragraph_async(
            note_id=note_id,
            paragraph_id=paragraph_id,
            poll_interval_seconds=poll_interval_seconds,
            poll_timeout_seconds=poll_timeout_seconds,
            sleep=sleep,
            now=now,
        )
        recovery_detail = "NONE"
        while True:
            if last_result["status"] == "SUCCESS":
                last_result["recovery_retry_count"] = attempt
                last_result["recovery_detail"] = recovery_detail
                return last_result
            if not is_recoverable_runtime_failure(last_result):
                last_result["recovery_retry_count"] = attempt
                last_result["recovery_detail"] = recovery_detail
                return last_result
            if attempt >= max_retries:
                last_result["recovery_retry_count"] = attempt
                last_result["recovery_detail"] = recovery_detail
                return last_result
            attempt += 1
            try:
                self.stop_paragraph_job(note_id, paragraph_id)
            except RuntimeError:
                pass
            paragraph_text = ((last_result.get("raw_response") or {}).get("json") or {}).get("body", {}).get("text", "")
            recovery_detail = self.restart_bound_interpreter(
                note_id=note_id,
                paragraph_text=paragraph_text,
            )
            if recovery_detail.startswith("SKIPPED") or recovery_detail.startswith("FAILED"):
                last_result["recovery_retry_count"] = attempt
                last_result["recovery_detail"] = recovery_detail
                return last_result
            last_result = self.run_paragraph_async(
                note_id=note_id,
                paragraph_id=paragraph_id,
                poll_interval_seconds=poll_interval_seconds,
                poll_timeout_seconds=poll_timeout_seconds,
                sleep=sleep,
                now=now,
            )


    # --- Diagnose ------------------------------------------------------

    def diagnose_and_rerun(
        self,
        note_id: str,
        paragraph_id: str,
        lang: str,
        code: str,
        max_retries: int = 0,
        poll_interval_seconds: float = 0.0,
        poll_timeout_seconds: float = 60.0,
        sleep: Callable[[float], None] | None = None,
        now: Callable[[], float] | None = None,
    ) -> dict[str, Any]:
        first = self.run_paragraph_with_recovery(
            note_id=note_id,
            paragraph_id=paragraph_id,
            max_retries=max_retries,
            poll_interval_seconds=poll_interval_seconds,
            poll_timeout_seconds=poll_timeout_seconds,
            sleep=sleep,
            now=now,
        )
        diagnosis = "No failure detected" if first["status"] == "SUCCESS" else ""
        if first["status"] == "SUCCESS":
            return {
                "first_run_status": "SUCCESS",
                "first_run_key_logs": first["key_logs"],
                "first_run_recovery_retry_count": first["recovery_retry_count"],
                "first_run_recovery_detail": first["recovery_detail"],
                "diagnosis": diagnosis,
                "fix_apply_mode": "none",
                "fix_reason": "",
                "fix_diff": {},
                "rerun_paragraph_id": None,
                "rerun_status": None,
                "rerun_key_logs": "",
                "rerun_recovery_retry_count": 0,
                "rerun_recovery_detail": "NONE",
            }

        failure_log = first["key_logs"]
        fix = auto_fix_code(lang=lang, code=code, failure_log=failure_log)
        if fix is None:
            return {
                "first_run_status": first["status"],
                "first_run_key_logs": first["key_logs"],
                "first_run_recovery_retry_count": first["recovery_retry_count"],
                "first_run_recovery_detail": first["recovery_detail"],
                "diagnosis": "No deterministic auto-fix matched",
                "fix_apply_mode": "none",
                "fix_reason": "",
                "fix_diff": {},
                "rerun_paragraph_id": None,
                "rerun_status": None,
                "rerun_key_logs": "",
                "rerun_recovery_retry_count": 0,
                "rerun_recovery_detail": "NONE",
            }

        new_text = build_paragraph_text(lang, fix["fixed_code"])
        try:
            self.update_paragraph_text(note_id, paragraph_id, title="auto-fixed", text=new_text)
            fix_apply_mode = "updated_existing_paragraph"
            target_paragraph_id = paragraph_id
        except RuntimeError:
            target_paragraph_id = self.create_paragraph(note_id, title="auto-fixed", text=new_text)
            fix_apply_mode = "created_new_paragraph"

        rerun = self.run_paragraph_with_recovery(
            note_id=note_id,
            paragraph_id=target_paragraph_id,
            max_retries=max_retries,
            poll_interval_seconds=poll_interval_seconds,
            poll_timeout_seconds=poll_timeout_seconds,
            sleep=sleep,
            now=now,
        )

        return {
            "first_run_status": first["status"],
            "first_run_key_logs": first["key_logs"],
            "first_run_recovery_retry_count": first["recovery_retry_count"],
            "first_run_recovery_detail": first["recovery_detail"],
            "diagnosis": fix["reason"],
            "fix_apply_mode": fix_apply_mode,
            "fix_reason": fix["reason"],
            "fix_diff": {"old_code": code, "new_code": fix["fixed_code"]},
            "rerun_paragraph_id": target_paragraph_id,
            "rerun_status": rerun["status"],
            "rerun_key_logs": rerun["key_logs"],
            "rerun_recovery_retry_count": rerun["recovery_retry_count"],
            "rerun_recovery_detail": rerun["recovery_detail"],
        }


def _extract_msg_lines(body: Any) -> str:
    """Flatten Zeppelin msg payloads (list/dict/string) into a single string."""
    if not isinstance(body, dict):
        return ""
    msg = body.get("msg") or body.get("results", {}).get("msg")
    if msg is None:
        return ""
    if isinstance(msg, list):
        parts: list[str] = []
        for entry in msg:
            if isinstance(entry, dict):
                parts.append(str(entry.get("data") or entry.get("msg") or entry))
            else:
                parts.append(str(entry))
        return "\n".join(parts)
    if isinstance(msg, dict):
        return str(msg.get("data") or msg.get("msg") or msg)
    return str(msg)


_RECOVERABLE_KEYWORDS = (
    "cannot call methods on a stopped sparkcontext",
    "stopped sparkcontext",
    "cancelled job group",
    "job cancelled",
    "spark job abort",
)


def is_recoverable_runtime_failure(result: dict[str, Any]) -> bool:
    if result.get("status") not in {"ERROR", "ABORT"}:
        return False
    logs = (result.get("key_logs") or "").lower()
    return any(keyword in logs for keyword in _RECOVERABLE_KEYWORDS)


def extract_interpreter_setting_name(paragraph: dict[str, Any]) -> str | None:
    text = (paragraph or {}).get("text") or ""
    first_line = text.splitlines()[0] if text else ""
    if not first_line.startswith("%"):
        return None
    magic = first_line[1:]
    if "." in magic:
        magic = magic.split(".", 1)[0]
    magic = magic.strip()
    return magic or None


def _looks_like_sql(text: str) -> bool:
    head = (text or "").strip().splitlines()[0:1]
    if not head:
        return False
    first = head[0].lower().lstrip()
    return first.startswith(
        ("select", "show", "with", "insert", "update", "delete", "create", "drop", "alter", "desc", "describe", "explain", "use")
    )


def auto_fix_code(lang: str, code: str, failure_log: str) -> dict[str, str] | None:
    """Apply deterministic auto-fix rules; return {fixed_code, reason} or None."""
    canonical = normalize_lang(lang)
    stripped = strip_magic_prefix(code)
    if stripped != code:
        return {"fixed_code": stripped, "reason": "Removed duplicate interpreter magic prefix from code body."}

    lower_log = (failure_log or "").lower()

    if canonical == "pyspark" and _looks_like_sql(code) and (
        "syntaxerror" in lower_log or "invalid syntax" in lower_log
    ):
        sql_body = code.rstrip().rstrip(";").rstrip()
        wrapped = f"spark.sql(\"\"\"{sql_body}\"\"\").show(200, truncate=False)"
        return {"fixed_code": wrapped, "reason": "Detected SQL text under pyspark; wrapped query with spark.sql(...).show(...)."}

    if canonical == "sql" and "mismatched input" in lower_log and "spark.sql(" in code:
        # Extract content between the first spark.sql( and matching closing parenthesis.
        start = code.find("spark.sql(") + len("spark.sql(")
        end = code.rfind(")")
        if start > 0 and end > start:
            body = code[start:end].strip()
            if body.startswith(('"""', "'''")):
                body = body[3:]
            if body.endswith(('"""', "'''")):
                body = body[:-3]
            body = body.strip('"\' ')
            return {"fixed_code": body, "reason": "Detected pyspark-style spark.sql call in SQL paragraph; extracted SQL body."}

    return None


@dataclass
class RepairTracker:
    """Track bounded SQL repair attempts per stage."""

    max_attempts: int
    attempts: dict[str, int] = field(default_factory=dict)

    def record_failure(self, stage: str) -> bool:
        self.attempts[stage] = self.attempts.get(stage, 0) + 1
        return self.attempts[stage] <= self.max_attempts
