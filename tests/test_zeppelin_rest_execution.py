"""Tests for Phase 3 execution and polling behavior."""

from typing import Any

import pytest

from integrations.zeppelin_client import (
    FakeZeppelinTransport,
    ZeppelinRestClient,
)


def _client(responses: dict[tuple[str, str], dict[str, Any]]) -> tuple[ZeppelinRestClient, FakeZeppelinTransport]:
    transport = FakeZeppelinTransport(responses=responses)
    return ZeppelinRestClient(host="http://zeppelin:8080", transport=transport), transport


def test_run_paragraph_sync_returns_success_result():
    client, _ = _client({
        ("POST", "/api/notebook/NID/run/PID"): {
            "status_code": 200,
            "json": {"status": "OK", "body": {"code": "SUCCESS", "msg": [{"data": "ok"}]}},
        },
    })

    result = client.run_paragraph_sync(note_id="NID", paragraph_id="PID")

    assert result["status"] == "SUCCESS"
    assert result["run_mode"] == "sync"
    assert result["note_id"] == "NID"
    assert result["paragraph_id"] == "PID"
    assert "ok" in result["key_logs"]


def test_run_paragraph_sync_returns_error_status_when_missing_code():
    client, _ = _client({
        ("POST", "/api/notebook/NID/run/PID"): {
            "status_code": 200,
            "json": {"status": "OK", "body": {"msg": []}},
        },
    })

    result = client.run_paragraph_sync(note_id="NID", paragraph_id="PID")

    assert result["status"] == "ERROR"


def test_run_paragraph_async_submits_job_and_polls_to_success():
    poll_states = iter([
        {"status_code": 200, "json": {"status": "OK", "body": {"status": "RUNNING"}}},
        {"status_code": 200, "json": {"status": "OK", "body": {"status": "FINISHED", "results": {"code": "SUCCESS", "msg": [{"data": "done"}]}}}},
    ])

    def dynamic_get(method: str, path: str, **_: Any) -> dict[str, Any]:
        return next(poll_states)

    transport = FakeZeppelinTransport(responses={
        ("POST", "/api/notebook/job/NID/PID"): {"status_code": 200, "json": {"status": "OK"}},
    })

    real_request = transport.request

    def custom_request(method, path, **kwargs):
        transport.calls.append({"method": method, "path": path, **kwargs})
        if method == "POST" and path == "/api/notebook/job/NID/PID":
            return {"status_code": 200, "json": {"status": "OK"}}
        if method == "GET" and path == "/api/notebook/NID/paragraph/PID":
            return next(poll_states)
        raise AssertionError(f"unexpected {method} {path}")

    transport.request = custom_request  # type: ignore[assignment]
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    result = client.run_paragraph_async(
        note_id="NID",
        paragraph_id="PID",
        poll_interval_seconds=0,
        poll_timeout_seconds=5,
        sleep=lambda _: None,
    )

    assert result["status"] == "SUCCESS"
    assert result["run_mode"] == "async"
    assert "done" in result["key_logs"]


def test_run_paragraph_async_returns_error_on_failure():
    transport = FakeZeppelinTransport(responses={
        ("POST", "/api/notebook/job/NID/PID"): {"status_code": 200, "json": {"status": "OK"}},
        ("GET", "/api/notebook/NID/paragraph/PID"): {
            "status_code": 200,
            "json": {"status": "OK", "body": {"status": "ERROR", "results": {"code": "ERROR", "msg": [{"data": "boom"}]}}},
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    result = client.run_paragraph_async(
        note_id="NID",
        paragraph_id="PID",
        poll_interval_seconds=0,
        poll_timeout_seconds=5,
        sleep=lambda _: None,
    )

    assert result["status"] == "ERROR"
    assert "boom" in result["key_logs"]


def test_run_paragraph_async_returns_timeout_when_polling_exceeds_limit():
    transport = FakeZeppelinTransport(responses={
        ("POST", "/api/notebook/job/NID/PID"): {"status_code": 200, "json": {"status": "OK"}},
        ("GET", "/api/notebook/NID/paragraph/PID"): {
            "status_code": 200,
            "json": {"status": "OK", "body": {"status": "RUNNING"}},
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    now_state = {"now": 0.0}

    def fake_now() -> float:
        now_state["now"] += 5
        return now_state["now"]

    result = client.run_paragraph_async(
        note_id="NID",
        paragraph_id="PID",
        poll_interval_seconds=0,
        poll_timeout_seconds=2,
        sleep=lambda _: None,
        now=fake_now,
    )

    assert result["status"] == "TIMEOUT"


def test_run_paragraph_async_fails_when_submit_rejected():
    transport = FakeZeppelinTransport(responses={
        ("POST", "/api/notebook/job/NID/PID"): {"status_code": 200, "json": {"status": "FORBIDDEN"}},
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    result = client.run_paragraph_async(
        note_id="NID",
        paragraph_id="PID",
        poll_interval_seconds=0,
        poll_timeout_seconds=2,
        sleep=lambda _: None,
    )

    assert result["status"] == "ERROR"
    assert result["run_submitted"] is False


def test_run_result_excludes_credentials():
    client, _ = _client({
        ("POST", "/api/notebook/NID/run/PID"): {
            "status_code": 200,
            "json": {"status": "OK", "body": {"code": "SUCCESS"}},
        },
    })
    client.login_credentials = ("user", "pw")  # type: ignore[attr-defined]

    result = client.run_paragraph_sync("NID", "PID")

    assert "username" not in result
    assert "password" not in result
    flattened = repr(result)
    assert "pw" not in flattened
