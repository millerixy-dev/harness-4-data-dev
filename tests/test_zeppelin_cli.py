"""Tests for tools.zeppelin_cli command parsing and credential hygiene."""

import json

from tools import zeppelin_cli


def test_parser_supports_legacy_subcommands():
    parser = zeppelin_cli.build_parser()
    args = parser.parse_args([
        "run-paragraph",
        "--host", "http://zep:8080",
        "--user", "liji",
        "--password", "pw",
        "--note-id", "NID",
        "--lang", "sql",
        "--code", "SELECT 1",
    ])
    assert args.command == "run-paragraph"
    assert args.host == "http://zep:8080"
    assert args.user == "liji"
    assert args.password == "pw"


def test_render_compatibility_lines_includes_required_fields():
    result = {
        "note_id": "NID",
        "note_path": "/harness/run",
        "paragraph_id": "PID",
        "status": "SUCCESS",
        "run_mode": "async",
        "recovery_retry_count": 1,
        "recovery_detail": "RESTARTED_INTERPRETER_spark_iset_spark",
        "review_required": False,
        "run_submitted": True,
    }
    lines = zeppelin_cli.render_compatibility_lines(result)
    for required in [
        "NOTE_ID=NID",
        "NOTE_PATH=/harness/run",
        "PARAGRAPH_ID=PID",
        "STATUS=SUCCESS",
        "RUN_MODE=async",
        "RECOVERY_RETRY_COUNT=1",
        "RECOVERY_DETAIL=RESTARTED_INTERPRETER_spark_iset_spark",
        "REVIEW_REQUIRED=0",
        "RUN_SUBMITTED=1",
    ]:
        assert required in lines


def test_strip_credentials_removes_user_and_password():
    result = {"username": "liji", "password": "pw", "status": "SUCCESS"}
    sanitized = zeppelin_cli.strip_credentials(result)
    assert "username" not in sanitized
    assert "password" not in sanitized
    assert sanitized["status"] == "SUCCESS"
    flattened = json.dumps(sanitized)
    assert "pw" not in flattened


def test_pyspark_command_blocks_embedded_high_risk_sql(capsys):
    exit_code = zeppelin_cli.main([
        "run-paragraph",
        "--host", "http://zep:8080",
        "--user", "liji",
        "--password", "pw",
        "--note-id", "NID",
        "--lang", "pyspark",
        "--code", 'spark.sql("INSERT OVERWRITE TABLE foo SELECT 1").show()',
    ])

    assert exit_code == 3
    captured = capsys.readouterr().out
    assert "STATUS=REVIEW_REQUIRED" in captured
    assert "RUN_SUBMITTED=0" in captured
    assert "INSERT OVERWRITE" in captured


def test_pyspark_command_without_embedded_sql_is_not_blocked(capsys):
    # No spark.sql(...) → not gated for SQL reasons.
    exit_code = zeppelin_cli.main([
        "run-paragraph",
        "--host", "http://zep:8080",
        "--user", "liji",
        "--password", "pw",
        "--note-id", "NID",
        "--lang", "pyspark",
        "--code", "print('hi')",
    ])

    assert exit_code != 3
    captured = capsys.readouterr().out
    assert "STATUS=REVIEW_REQUIRED" not in captured
