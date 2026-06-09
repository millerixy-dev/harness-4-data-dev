"""Tests for Zeppelin client safety scanning and paragraph text construction."""

import pytest

from integrations.zeppelin_client import (
    build_paragraph_text,
    detect_high_risk_sql,
    normalize_lang,
    strip_magic_prefix,
)


def test_normalize_lang_supports_legacy_aliases():
    assert normalize_lang("sql") == "sql"
    assert normalize_lang("spark.sql") == "sql"
    assert normalize_lang("pyspark") == "pyspark"
    assert normalize_lang("spark.pyspark") == "pyspark"
    assert normalize_lang("python") == "pyspark"
    assert normalize_lang("sh") == "sh"
    assert normalize_lang("shell") == "sh"
    assert normalize_lang("bash") == "sh"


def test_normalize_lang_rejects_unknown():
    with pytest.raises(ValueError, match="Unsupported lang"):
        normalize_lang("scala")


def test_build_paragraph_text_prefixes_interpreter_magic():
    assert build_paragraph_text("sql", "SELECT 1") == "%spark.sql\nSELECT 1"
    assert build_paragraph_text("pyspark", "print('hi')") == "%spark.pyspark\nprint('hi')"
    assert build_paragraph_text("sh", "echo hi") == "%sh\necho hi"


def test_strip_magic_prefix_removes_only_first_line_magic():
    assert strip_magic_prefix("%spark.sql\nSELECT 1") == "SELECT 1"
    assert strip_magic_prefix("%spark.pyspark\nprint('hi')") == "print('hi')"
    assert strip_magic_prefix("%sh\necho hi") == "echo hi"
    assert strip_magic_prefix("SELECT 1") == "SELECT 1"


def test_detect_high_risk_sql_blocks_destructive_statements():
    blocked = [
        "DROP TABLE foo",
        "DROP DATABASE bar",
        "DROP SCHEMA baz",
        "TRUNCATE TABLE foo",
        "INSERT OVERWRITE TABLE foo SELECT * FROM bar",
        "INSERT OVERWRITE DIRECTORY '/tmp/x' SELECT 1",
        "DELETE FROM foo WHERE a = 1",
        "UPDATE foo SET a = 1 WHERE b = 2",
        "MERGE INTO foo USING bar ON foo.id = bar.id WHEN MATCHED THEN UPDATE SET a = 1",
        "ALTER TABLE foo DROP PARTITION (dt='20240101')",
    ]
    for sql in blocked:
        matches = detect_high_risk_sql(sql)
        assert matches, f"expected high-risk match for: {sql}"


def test_detect_high_risk_sql_allows_safe_select():
    assert detect_high_risk_sql("SELECT 1") == []
    assert detect_high_risk_sql("SHOW DATABASES") == []
    assert detect_high_risk_sql("DESCRIBE FORMATTED foo.bar") == []


def test_detect_high_risk_sql_ignores_inline_comments():
    sql_with_comment = "-- DROP TABLE foo\nSELECT 1"
    assert detect_high_risk_sql(sql_with_comment) == []


def test_detect_high_risk_sql_ignores_block_comments():
    sql_with_block = "/* DROP TABLE foo */ SELECT 1"
    assert detect_high_risk_sql(sql_with_block) == []


def test_detect_high_risk_sql_handles_paragraph_magic_prefix():
    paragraph = "%spark.sql\nDROP TABLE foo"
    matches = detect_high_risk_sql(paragraph)
    assert "DROP TABLE" in matches


# ---------------------------------------------------------------------------
# Phase 7: deep-defense regression tests
# ---------------------------------------------------------------------------

from typing import Any

from integrations.zeppelin_client import (
    FakeZeppelinTransport,
    ZeppelinRestClient,
    extract_embedded_spark_sql,
)


def _safe_client(responses: dict[tuple[str, str], dict[str, Any]] | None = None) -> tuple[ZeppelinRestClient, FakeZeppelinTransport]:
    transport = FakeZeppelinTransport(responses=responses or {})
    return ZeppelinRestClient(host="http://zep:8080", transport=transport), transport


HIGH_RISK_PARAGRAPHS = [
    ("DROP TABLE", "%spark.sql\nDROP TABLE foo"),
    ("INSERT OVERWRITE", "%spark.sql\nINSERT OVERWRITE TABLE foo SELECT 1"),
    ("INSERT OVERWRITE DIRECTORY", "%spark.sql\nINSERT OVERWRITE DIRECTORY '/tmp/x' SELECT 1"),
    ("DELETE FROM", "%spark.sql\nDELETE FROM foo WHERE a = 1"),
    ("UPDATE ... SET", "%spark.sql\nUPDATE foo SET a = 1 WHERE b = 2"),
    ("MERGE INTO", "%spark.sql\nMERGE INTO foo USING bar ON foo.id = bar.id WHEN MATCHED THEN UPDATE SET a = 1"),
    ("ALTER TABLE ... DROP PARTITION", "%spark.sql\nALTER TABLE foo DROP PARTITION (dt='20240101')"),
    ("TRUNCATE TABLE", "%spark.sql\nTRUNCATE TABLE foo"),
    ("DROP DATABASE/SCHEMA", "%spark.sql\nDROP DATABASE bar"),
]


def test_run_paragraph_async_blocks_high_risk_sql_without_http_call():
    client, transport = _safe_client()
    paragraph_text = "%spark.sql\nINSERT OVERWRITE TABLE foo SELECT 1"

    result = client.run_paragraph_async(
        note_id="NID",
        paragraph_id="PID",
        paragraph_text=paragraph_text,
        poll_interval_seconds=0,
        poll_timeout_seconds=2,
        sleep=lambda _: None,
    )

    assert result["status"] == "REVIEW_REQUIRED"
    assert result["review_required"] is True
    assert result["run_submitted"] is False
    assert "INSERT OVERWRITE" in result["matched_rules"]
    assert transport.calls == []


def test_run_paragraph_sync_blocks_high_risk_sql_without_http_call():
    client, transport = _safe_client()
    paragraph_text = "%spark.sql\nDROP TABLE foo"

    result = client.run_paragraph_sync(
        note_id="NID",
        paragraph_id="PID",
        paragraph_text=paragraph_text,
    )

    assert result["status"] == "REVIEW_REQUIRED"
    assert result["run_submitted"] is False
    assert "DROP TABLE" in result["matched_rules"]
    assert transport.calls == []


@pytest.mark.parametrize("label,paragraph_text", HIGH_RISK_PARAGRAPHS)
def test_direct_client_call_cannot_bypass_safety_gate(label: str, paragraph_text: str):
    client, transport = _safe_client()

    result = client.run_paragraph_async(
        note_id="NID",
        paragraph_id="PID",
        paragraph_text=paragraph_text,
        poll_interval_seconds=0,
        poll_timeout_seconds=2,
        sleep=lambda _: None,
    )

    assert result["status"] == "REVIEW_REQUIRED", f"{label} should be blocked"
    assert label in result["matched_rules"]
    assert transport.calls == []


def test_run_paragraph_async_without_text_still_calls_transport():
    transport = FakeZeppelinTransport(responses={
        ("POST", "/api/notebook/job/NID/PID"): {"status_code": 200, "json": {"status": "OK"}},
        ("GET", "/api/notebook/NID/paragraph/PID"): {
            "status_code": 200,
            "json": {"status": "OK", "body": {"status": "FINISHED", "results": {"code": "SUCCESS", "msg": []}}},
        },
    })
    client = ZeppelinRestClient(host="http://zep:8080", transport=transport)

    result = client.run_paragraph_async(
        note_id="NID",
        paragraph_id="PID",
        poll_interval_seconds=0,
        poll_timeout_seconds=2,
        sleep=lambda _: None,
    )

    assert result["status"] == "SUCCESS"
    # text not provided → no pre-check, transport was called normally
    methods = [call["method"] for call in transport.calls]
    assert "POST" in methods


def test_extract_embedded_spark_sql_handles_quote_styles():
    cases = [
        ('spark.sql("INSERT OVERWRITE TABLE foo SELECT 1")', "INSERT OVERWRITE TABLE foo SELECT 1"),
        ("spark.sql('DROP TABLE foo')", "DROP TABLE foo"),
        ('spark.sql("""DELETE FROM foo WHERE a = 1""")', "DELETE FROM foo WHERE a = 1"),
        ("spark.sql('''TRUNCATE TABLE foo''')", "TRUNCATE TABLE foo"),
    ]
    for code, expected in cases:
        extracted = extract_embedded_spark_sql(code)
        assert expected in extracted, f"failed to extract from: {code}"


def test_extract_embedded_spark_sql_returns_empty_when_no_call():
    assert extract_embedded_spark_sql("print('hi')") == []

