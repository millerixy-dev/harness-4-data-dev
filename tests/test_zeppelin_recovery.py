"""Tests for Phase 4 runtime recovery behavior."""

from typing import Any

import pytest

from integrations.zeppelin_client import (
    FakeZeppelinTransport,
    ZeppelinRestClient,
    extract_interpreter_setting_name,
    is_recoverable_runtime_failure,
)


def test_is_recoverable_runtime_failure_matches_known_messages():
    cases = [
        "Cannot call methods on a stopped SparkContext",
        "Cancelled job group group_123",
        "Job cancelled because SparkContext was shut down",
        "Spark Job Abort triggered",
    ]
    for message in cases:
        assert is_recoverable_runtime_failure({"key_logs": message, "status": "ERROR"}) is True


def test_is_recoverable_runtime_failure_skips_non_spark_errors():
    assert is_recoverable_runtime_failure({"key_logs": "SyntaxError", "status": "ERROR"}) is False
    assert is_recoverable_runtime_failure({"key_logs": "stopped SparkContext", "status": "SUCCESS"}) is False


def test_extract_interpreter_setting_name_from_paragraph_text():
    assert extract_interpreter_setting_name({"text": "%spark.sql\nSELECT 1"}) == "spark"
    assert extract_interpreter_setting_name({"text": "%spark.pyspark\nprint('x')"}) == "spark"
    assert extract_interpreter_setting_name({"text": "%sh\necho hi"}) == "sh"
    assert extract_interpreter_setting_name({"text": "%spark_qysjrh.sql\nSELECT 1"}) == "spark_qysjrh"
    assert extract_interpreter_setting_name({"text": "SELECT 1"}) is None


def test_stop_paragraph_job_calls_delete_only_target_endpoint():
    transport = FakeZeppelinTransport(responses={
        ("DELETE", "/api/notebook/job/NID/PID"): {"status_code": 200, "json": {"status": "OK"}},
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    client.stop_paragraph_job("NID", "PID")

    assert transport.calls[-1]["method"] == "DELETE"
    assert transport.calls[-1]["path"] == "/api/notebook/job/NID/PID"


def test_restart_bound_interpreter_resolves_setting_id_and_restarts():
    transport = FakeZeppelinTransport(responses={
        ("GET", "/api/interpreter/setting"): {
            "status_code": 200,
            "json": {
                "status": "OK",
                "body": [
                    {"id": "iset_other", "name": "sh", "group": "sh"},
                    {"id": "iset_spark", "name": "spark", "group": "spark"},
                ],
            },
        },
        ("PUT", "/api/interpreter/setting/restart/iset_spark"): {
            "status_code": 200,
            "json": {"status": "OK"},
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    detail = client.restart_bound_interpreter(note_id="NID", paragraph_text="%spark.sql\nSELECT 1")

    assert detail.startswith("RESTARTED_INTERPRETER_spark_iset_spark")
    put_call = next(c for c in transport.calls if c["method"] == "PUT")
    assert put_call["json"] == {"noteId": "NID"}


def test_restart_bound_interpreter_returns_skipped_when_no_magic():
    transport = FakeZeppelinTransport(responses={})
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    detail = client.restart_bound_interpreter(note_id="NID", paragraph_text="SELECT 1")

    assert detail == "SKIPPED_NO_INTERPRETER_MAGIC"


def test_restart_bound_interpreter_returns_failure_when_setting_missing():
    transport = FakeZeppelinTransport(responses={
        ("GET", "/api/interpreter/setting"): {
            "status_code": 200,
            "json": {"status": "OK", "body": [{"id": "iset_sh", "name": "sh", "group": "sh"}]},
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    detail = client.restart_bound_interpreter(note_id="NID", paragraph_text="%spark.sql\nSELECT 1")

    assert detail == "FAILED_INTERPRETER_SETTING_NOT_FOUND_spark"


def test_run_paragraph_with_recovery_recovers_and_retries_to_success():
    poll_iter = iter([
        {
            "status": "ERROR",
            "text": "%spark.sql\nSELECT 1",
            "results": {"code": "ERROR", "msg": [{"data": "stopped SparkContext"}]},
        },
        {
            "status": "FINISHED",
            "text": "%spark.sql\nSELECT 1",
            "results": {"code": "SUCCESS", "msg": [{"data": "ok"}]},
        },
    ])

    transport = FakeZeppelinTransport(responses={})
    real_request_calls: list[dict[str, Any]] = []

    def request(method, path, **kwargs):
        real_request_calls.append({"method": method, "path": path, **kwargs})
        if method == "POST" and path == "/api/notebook/job/NID/PID":
            return {"status_code": 200, "json": {"status": "OK"}}
        if method == "GET" and path == "/api/notebook/NID/paragraph/PID":
            return {"status_code": 200, "json": {"status": "OK", "body": next(poll_iter)}}
        if method == "DELETE" and path == "/api/notebook/job/NID/PID":
            return {"status_code": 200, "json": {"status": "OK"}}
        if method == "GET" and path == "/api/interpreter/setting":
            return {"status_code": 200, "json": {"status": "OK", "body": [{"id": "spk", "name": "spark", "group": "spark"}]}}
        if method == "PUT" and path == "/api/interpreter/setting/restart/spk":
            return {"status_code": 200, "json": {"status": "OK"}}
        raise AssertionError(f"unexpected {method} {path}")

    transport.request = request  # type: ignore[assignment]
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    result = client.run_paragraph_with_recovery(
        note_id="NID",
        paragraph_id="PID",
        max_retries=2,
        poll_interval_seconds=0,
        poll_timeout_seconds=2,
        sleep=lambda _: None,
    )

    assert result["status"] == "SUCCESS"
    assert result["recovery_retry_count"] == 1
    assert result["recovery_detail"].startswith("RESTARTED_INTERPRETER_spark")


def test_run_paragraph_with_recovery_stops_on_non_recoverable_failure():
    transport = FakeZeppelinTransport(responses={
        ("POST", "/api/notebook/job/NID/PID"): {"status_code": 200, "json": {"status": "OK"}},
        ("GET", "/api/notebook/NID/paragraph/PID"): {
            "status_code": 200,
            "json": {"status": "OK", "body": {"status": "ERROR", "results": {"code": "ERROR", "msg": [{"data": "SyntaxError"}]}}},
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    result = client.run_paragraph_with_recovery(
        note_id="NID",
        paragraph_id="PID",
        max_retries=2,
        poll_interval_seconds=0,
        poll_timeout_seconds=2,
        sleep=lambda _: None,
    )

    assert result["status"] == "ERROR"
    assert result["recovery_retry_count"] == 0
    assert result["recovery_detail"] == "NONE"


def test_run_paragraph_with_recovery_stops_when_retry_limit_exceeded():
    poll_response = {
        "status_code": 200,
        "json": {
            "status": "OK",
            "body": {
                "status": "ERROR",
                "text": "%spark.sql\nSELECT 1",
                "results": {"code": "ERROR", "msg": [{"data": "stopped SparkContext"}]},
            },
        },
    }
    transport = FakeZeppelinTransport(responses={})

    def request(method, path, **kwargs):
        transport.calls.append({"method": method, "path": path, **kwargs})
        if method == "POST" and path == "/api/notebook/job/NID/PID":
            return {"status_code": 200, "json": {"status": "OK"}}
        if method == "GET" and path == "/api/notebook/NID/paragraph/PID":
            return poll_response
        if method == "DELETE" and path == "/api/notebook/job/NID/PID":
            return {"status_code": 200, "json": {"status": "OK"}}
        if method == "GET" and path == "/api/interpreter/setting":
            return {"status_code": 200, "json": {"status": "OK", "body": [{"id": "spk", "name": "spark", "group": "spark"}]}}
        if method == "PUT" and path == "/api/interpreter/setting/restart/spk":
            return {"status_code": 200, "json": {"status": "OK"}}
        raise AssertionError(f"unexpected {method} {path}")

    transport.request = request  # type: ignore[assignment]
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    result = client.run_paragraph_with_recovery(
        note_id="NID",
        paragraph_id="PID",
        max_retries=1,
        poll_interval_seconds=0,
        poll_timeout_seconds=2,
        sleep=lambda _: None,
    )

    assert result["status"] == "ERROR"
    assert result["recovery_retry_count"] == 1
