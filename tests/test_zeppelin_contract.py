"""Golden contract tests for the Zeppelin command surface.

After Phase 5, the canonical implementation lives in `tools/zeppelin_cli.py`
and `integrations/zeppelin_client.py`. Shell scripts (`zeppelin_ops.sh`,
`run_sql.sh`) are now thin wrappers. These tests freeze the user-visible
contract so refactors do not silently break compatibility.
"""

from pathlib import Path

from integrations import zeppelin_client
from tools import zeppelin_cli


ZEPPELIN_OPS_PATH = Path("skills/zeppelin-notebook-sparksql/scripts/zeppelin_ops.sh")
RUN_SQL_PATH = Path("skills/zeppelin-notebook-sparksql/scripts/run_sql.sh")


LEGACY_COMMANDS = [
    "create-notebook",
    "run-paragraph",
    "run-existing-paragraph",
    "diagnose-rerun",
    "create-and-run",
]

LEGACY_OPTIONS = [
    "--host",
    "--user",
    "--password",
    "--note-id",
    "--note-path",
    "--default-group",
    "--create-if-missing",
    "--lang",
    "--title",
    "--code",
    "--code-file",
    "--paragraph-id",
    "--paragraph-title",
    "--run-mode",
    "--poll-interval",
    "--poll-timeout",
]

COMPATIBILITY_OUTPUT_FIELDS = [
    "NOTE_ID",
    "NOTE_PATH",
    "PARAGRAPH_ID",
    "STATUS",
    "RUN_MODE",
    "RECOVERY_RETRY_COUNT",
    "RECOVERY_DETAIL",
    "REVIEW_REQUIRED",
    "RUN_SUBMITTED",
]

BLOCKED_SQL_PATTERN_LABELS = [
    "DROP TABLE",
    "DROP DATABASE/SCHEMA",
    "TRUNCATE TABLE",
    "INSERT OVERWRITE",
    "INSERT OVERWRITE DIRECTORY",
    "DELETE FROM",
    "UPDATE ... SET",
    "MERGE INTO",
    "ALTER TABLE ... DROP PARTITION",
]


def test_python_cli_exposes_legacy_commands():
    parser = zeppelin_cli.build_parser()
    actions = next(
        action for action in parser._actions if isinstance(action, type(parser._subparsers._group_actions[0]))  # type: ignore[attr-defined]
    )
    available = set(actions.choices.keys())
    for command in LEGACY_COMMANDS:
        assert command in available, f"missing CLI command: {command}"


def test_python_cli_supports_legacy_options():
    parser = zeppelin_cli.build_parser()
    run_paragraph_parser = parser._subparsers._group_actions[0].choices["run-paragraph"]  # type: ignore[attr-defined]
    available = {action.option_strings[0] for action in run_paragraph_parser._actions if action.option_strings}
    for option in LEGACY_OPTIONS:
        if option in {"--paragraph-id", "--paragraph-title"}:
            continue  # specific to run-existing-paragraph
        assert option in available, f"missing CLI option in run-paragraph: {option}"


def test_python_cli_renders_compatibility_output_fields():
    sample = {
        "note_id": "NID",
        "note_path": "/p",
        "paragraph_id": "PID",
        "status": "SUCCESS",
        "run_mode": "async",
        "recovery_retry_count": 0,
        "recovery_detail": "NONE",
        "review_required": False,
        "run_submitted": True,
    }
    lines = zeppelin_cli.render_compatibility_lines(sample)
    rendered = "\n".join(lines)
    for field in COMPATIBILITY_OUTPUT_FIELDS:
        assert field in rendered, f"missing compatibility field: {field}"


def test_blocked_sql_patterns_locked_in_client():
    pattern_labels = {label for label, _ in zeppelin_client._HIGH_RISK_PATTERNS}
    for required in BLOCKED_SQL_PATTERN_LABELS:
        assert required in pattern_labels, f"missing blocked SQL pattern: {required}"


def test_auto_fix_rules_covered_in_client():
    duplicate_fix = zeppelin_client.auto_fix_code("sql", "%spark.sql\nSELECT 1", "")
    assert duplicate_fix is not None

    pyspark_wrap = zeppelin_client.auto_fix_code("pyspark", "SELECT 1", "SyntaxError")
    assert pyspark_wrap is not None and "spark.sql(" in pyspark_wrap["fixed_code"]

    sql_extract = zeppelin_client.auto_fix_code(
        "sql", "spark.sql(\"SELECT 1\").show()", "mismatched input"
    )
    assert sql_extract is not None and "SELECT 1" in sql_extract["fixed_code"]


def test_shell_wrappers_delegate_to_python_cli():
    ops_source = ZEPPELIN_OPS_PATH.read_text(encoding="utf-8")
    assert "tools.zeppelin_cli" in ops_source
    assert "exec uv run python -m tools.zeppelin_cli" in ops_source

    sql_source = RUN_SQL_PATH.read_text(encoding="utf-8")
    assert "tools.zeppelin_cli" in sql_source
    assert "create-and-run" in sql_source
    assert "--lang sql" in sql_source
