"""Tests for ZeppelinRestClient notebook and paragraph operations.

The Zeppelin REST client receives an injectable HTTP transport so we can drive
deterministic API responses without a live server. The transport interface is
the minimum needed to cover the legacy shell behavior.
"""

from typing import Any

import pytest

from integrations.zeppelin_client import (
    FakeZeppelinTransport,
    ZeppelinRestClient,
)


def _make_transport(responses: dict[tuple[str, str], dict[str, Any]] | None = None) -> FakeZeppelinTransport:
    return FakeZeppelinTransport(responses=responses or {})


def test_login_posts_credentials_and_stores_cookie():
    transport = _make_transport({
        ("POST", "/api/login"): {"status_code": 200, "json": {"status": "OK", "body": {}}, "cookies": {"JSESSIONID": "abc"}},
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    client.login(username="liji", password="pw")

    request = transport.calls[0]
    assert request["method"] == "POST"
    assert request["path"] == "/api/login"
    assert request["data"] == {"userName": "liji", "password": "pw"}
    assert client.cookies == {"JSESSIONID": "abc"}


def test_login_raises_on_non_ok_status():
    transport = _make_transport({
        ("POST", "/api/login"): {"status_code": 200, "json": {"status": "FORBIDDEN"}},
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)
    with pytest.raises(RuntimeError, match="Login failed"):
        client.login("liji", "pw")


def test_create_notebook_returns_note_id():
    transport = _make_transport({
        ("POST", "/api/notebook"): {"status_code": 200, "json": {"status": "OK", "body": "2MPTRN89V"}},
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    note_id = client.create_notebook("liji/example", default_group="spark")

    assert note_id == "2MPTRN89V"
    sent = transport.calls[0]
    assert sent["method"] == "POST"
    assert sent["path"] == "/api/notebook"
    assert sent["json"] == {"name": "liji/example", "defaultInterpreterGroup": "spark"}


def test_find_note_id_by_path_matches_leading_slash():
    transport = _make_transport({
        ("GET", "/api/notebook"): {
            "status_code": 200,
            "json": {
                "status": "OK",
                "body": [
                    {"id": "AAA", "path": "/liji/other"},
                    {"id": "BBB", "path": "/liji/example"},
                ],
            },
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    assert client.find_note_id_by_path("liji/example") == "BBB"
    assert client.find_note_id_by_path("liji/missing") is None


def test_create_paragraph_returns_paragraph_id():
    transport = _make_transport({
        ("POST", "/api/notebook/NID/paragraph"): {
            "status_code": 200,
            "json": {"status": "OK", "body": "paragraph_1"},
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    paragraph_id = client.create_paragraph(
        note_id="NID",
        title="01_probe_source",
        text="%spark.sql\nSELECT 1",
    )

    assert paragraph_id == "paragraph_1"
    sent = transport.calls[0]
    assert sent["path"] == "/api/notebook/NID/paragraph"
    assert sent["json"] == {"title": "01_probe_source", "text": "%spark.sql\nSELECT 1"}


def test_get_paragraph_returns_body():
    transport = _make_transport({
        ("GET", "/api/notebook/NID/paragraph/PID"): {
            "status_code": 200,
            "json": {"status": "OK", "body": {"id": "PID", "text": "%spark.sql\nSELECT 1"}},
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    body = client.get_paragraph("NID", "PID")

    assert body["id"] == "PID"
    assert body["text"] == "%spark.sql\nSELECT 1"


def test_update_paragraph_text_sends_put_with_payload():
    transport = _make_transport({
        ("PUT", "/api/notebook/NID/paragraph/PID"): {
            "status_code": 200,
            "json": {"status": "OK"},
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    client.update_paragraph_text("NID", "PID", title="auto", text="%spark.sql\nSELECT 2")

    sent = transport.calls[0]
    assert sent["method"] == "PUT"
    assert sent["path"] == "/api/notebook/NID/paragraph/PID"
    assert sent["json"] == {"title": "auto", "text": "%spark.sql\nSELECT 2"}


def test_find_paragraph_id_by_title_returns_latest_match():
    transport = _make_transport({
        ("GET", "/api/notebook/NID"): {
            "status_code": 200,
            "json": {
                "status": "OK",
                "body": {
                    "paragraphs": [
                        {"id": "p1", "title": "qa_check"},
                        {"id": "p2", "title": "qa_check"},
                        {"id": "p3", "title": "other"},
                    ]
                },
            },
        },
    })
    client = ZeppelinRestClient(host="http://zeppelin:8080", transport=transport)

    assert client.find_paragraph_id_by_title("NID", "qa_check") == "p2"
    assert client.find_paragraph_id_by_title("NID", "missing") is None
