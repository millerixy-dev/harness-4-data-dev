"""Tests for Phase 5 diagnose-rerun and auto-fix behavior."""

from typing import Any

from integrations.zeppelin_client import (
    FakeZeppelinTransport,
    ZeppelinRestClient,
    auto_fix_code,
)


def test_auto_fix_removes_duplicate_magic_prefix():
    code = "%spark.sql\nSELECT 1"
    fix = auto_fix_code(lang="sql", code=code, failure_log="")
    assert fix is not None
    assert fix["fixed_code"] == "SELECT 1"
    assert "duplicate" in fix["reason"].lower()


def test_auto_fix_wraps_sql_text_sent_to_pyspark():
    code = "SELECT 1;"
    fix = auto_fix_code(lang="pyspark", code=code, failure_log="SyntaxError: invalid syntax")
    assert fix is not None
    assert "spark.sql(" in fix["fixed_code"]
    assert "show(200" in fix["fixed_code"]


def test_auto_fix_extracts_sql_from_pyspark_call_in_sql_paragraph():
    code = "spark.sql(\"SELECT 1\").show()"
    fix = auto_fix_code(lang="sql", code=code, failure_log="mismatched input '('")
    assert fix is not None
    assert "SELECT 1" in fix["fixed_code"]


def test_auto_fix_returns_none_when_no_rule_matches():
    assert auto_fix_code(lang="sql", code="SELECT 1", failure_log="generic error") is None


def test_diagnose_and_rerun_returns_success_first_time():
    transport = FakeZeppelinTransport(responses={
        ("POST", "/api/notebook/job/NID/PID"): {"status_code": 200, "json": {"status": "OK"}},
        ("GET", "/api/notebook/NID/paragraph/PID"): {
            "status_code": 200,
            "json": {"status": "OK", "body": {"status": "FINISHED", "text": "%spark.sql\nSELECT 1", "results": {"code": "SUCCESS", "msg": []}}},
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    result = client.diagnose_and_rerun(
        note_id="NID",
        paragraph_id="PID",
        lang="sql",
        code="SELECT 1",
        max_retries=0,
        poll_interval_seconds=0,
        poll_timeout_seconds=2,
        sleep=lambda _: None,
    )

    assert result["first_run_status"] == "SUCCESS"
    assert result["fix_apply_mode"] == "none"
    assert result["rerun_status"] is None


def test_diagnose_and_rerun_returns_failure_when_no_auto_fix_matches():
    transport = FakeZeppelinTransport(responses={
        ("POST", "/api/notebook/job/NID/PID"): {"status_code": 200, "json": {"status": "OK"}},
        ("GET", "/api/notebook/NID/paragraph/PID"): {
            "status_code": 200,
            "json": {"status": "OK", "body": {"status": "ERROR", "text": "%spark.sql\nSELECT 1", "results": {"code": "ERROR", "msg": [{"data": "generic error"}]}}},
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    result = client.diagnose_and_rerun(
        note_id="NID",
        paragraph_id="PID",
        lang="sql",
        code="SELECT 1",
        max_retries=0,
        poll_interval_seconds=0,
        poll_timeout_seconds=2,
        sleep=lambda _: None,
    )

    assert result["first_run_status"] == "ERROR"
    assert result["diagnosis"] == "No deterministic auto-fix matched"
    assert result["fix_apply_mode"] == "none"
    assert result["rerun_status"] is None


def test_diagnose_and_rerun_applies_fix_updates_paragraph_and_reruns():
    poll_iter = iter([
        {
            "status": "ERROR",
            "text": "%spark.pyspark\nSELECT 1",
            "results": {"code": "ERROR", "msg": [{"data": "SyntaxError: invalid syntax"}]},
        },
        {
            "status": "FINISHED",
            "text": "%spark.pyspark\nspark.sql(\"\"\"SELECT 1\"\"\").show(200, truncate=False)",
            "results": {"code": "SUCCESS", "msg": [{"data": "ok"}]},
        },
    ])
    transport = FakeZeppelinTransport(responses={})

    def request(method, path, **kwargs):
        transport.calls.append({"method": method, "path": path, **kwargs})
        if method == "POST" and path == "/api/notebook/job/NID/PID":
            return {"status_code": 200, "json": {"status": "OK"}}
        if method == "GET" and path == "/api/notebook/NID/paragraph/PID":
            return {"status_code": 200, "json": {"status": "OK", "body": next(poll_iter)}}
        if method == "PUT" and path == "/api/notebook/NID/paragraph/PID":
            return {"status_code": 200, "json": {"status": "OK"}}
        raise AssertionError(f"unexpected {method} {path}")

    transport.request = request  # type: ignore[assignment]
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    result = client.diagnose_and_rerun(
        note_id="NID",
        paragraph_id="PID",
        lang="pyspark",
        code="SELECT 1",
        max_retries=0,
        poll_interval_seconds=0,
        poll_timeout_seconds=2,
        sleep=lambda _: None,
    )

    assert result["first_run_status"] == "ERROR"
    assert result["fix_apply_mode"] == "updated_existing_paragraph"
    assert "spark.sql(" in result["fix_reason"] or "spark.sql(" in result["fix_diff"]["new_code"]
    assert result["rerun_status"] == "SUCCESS"
