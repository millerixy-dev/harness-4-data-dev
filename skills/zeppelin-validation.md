---
name: zeppelin-validation
description: Use when validating development-time Hive or Spark SQL in Zeppelin after local safety checks pass.
---

# Zeppelin Validation Workflow

Use this for probe, validation, and reconciliation SQL from a run package. It is not for automatic production writes.

## Required Environment Variables

Store these in shell env or local `.env` if the runner supports it:

| Variable | Meaning |
| --- | --- |
| `ZEPPELIN_HOST` | Zeppelin base URL, e.g. `http://zeppelin-host:8080` |
| `ZEPPELIN_USER` | Zeppelin username |
| `ZEPPELIN_PASSWORD` | Zeppelin password |

Do not print credentials in logs, final answers, run artifacts, or command summaries.

## Safety Gate

Before Zeppelin execution, run local static safety validation. Refuse to submit SQL with hard errors.

Also preserve the notebook-script safety behavior from `skills/zeppelin-notebook-sparksql/scripts/zeppelin_ops.sh`: high-risk SQL creates or reports a review-only paragraph and must not be executed. Treat `REVIEW_REQUIRED=1` and `RUN_SUBMITTED=0` as blocking validation outcomes.

High-risk patterns include:

- `DROP TABLE`
- `DROP DATABASE` / `DROP SCHEMA`
- `TRUNCATE TABLE`
- `INSERT OVERWRITE` / `INSERT OVERWRITE DIRECTORY`
- `DELETE FROM`
- `UPDATE ... SET`
- `MERGE INTO`
- `ALTER TABLE ... DROP PARTITION`

## Recommended Script Interface

The Python CLI is the primary implementation; shell scripts are thin wrappers around it. Prefer the Python entry point for new automation and use the shell wrappers only for legacy entry compatibility.

Python entry point:

```bash
uv run python -m tools.zeppelin_cli run-paragraph \
  --host "$ZEPPELIN_HOST" \
  --user "$ZEPPELIN_USER" \
  --password "$ZEPPELIN_PASSWORD" \
  --note-path "harness/<run_id>" \
  --create-if-missing \
  --lang sql \
  --title "01_probe_source" \
  --code-file "runs/<run_id>/sql/01_probe_source.sql"
```

Legacy shell wrapper (forwards to the Python CLI above):

```bash
bash skills/zeppelin-notebook-sparksql/scripts/zeppelin_ops.sh run-paragraph \
  --host "$ZEPPELIN_HOST" \
  --user "$ZEPPELIN_USER" \
  --password "$ZEPPELIN_PASSWORD" \
  --note-path "harness/<run_id>" \
  --create-if-missing \
  --lang sql \
  --title "01_probe_source" \
  --code-file "runs/<run_id>/sql/01_probe_source.sql"
```

Use `run-existing-paragraph` when the paragraph already exists and you need the UI-triangle equivalent:

```bash
bash skills/zeppelin-notebook-sparksql/scripts/zeppelin_ops.sh run-existing-paragraph \
  --host "$ZEPPELIN_HOST" \
  --user "$ZEPPELIN_USER" \
  --password "$ZEPPELIN_PASSWORD" \
  --note-id "<note_id>" \
  --paragraph-id "<paragraph_id>"
```

Use `diagnose-rerun` only for development-time failures where one deterministic fix attempt is acceptable:

```bash
bash skills/zeppelin-notebook-sparksql/scripts/zeppelin_ops.sh diagnose-rerun \
  --host "$ZEPPELIN_HOST" \
  --user "$ZEPPELIN_USER" \
  --password "$ZEPPELIN_PASSWORD" \
  --note-path "harness/<run_id>" \
  --create-if-missing \
  --lang sql \
  --code-file "runs/<run_id>/sql/04_validate_result.sql"
```

## Execution Rules

- Use `%spark.sql` for SQL paragraphs, `%spark.pyspark` for PySpark, and `%sh` for shell.
- Prefer `async` run mode and poll until final status; do not assume submission means success.
- Persist result evidence under `runs/<run_id>/validation/`.
- Capture and report `NOTE_ID`, `NOTE_PATH`, `PARAGRAPH_ID`, status, `RECOVERY_RETRY_COUNT`, and key failure logs.
- Stop if no deterministic auto-fix matches; do not fabricate fixes.
- Runtime recovery may retry stopped SparkContext or cancelled job group failures after interpreter restart, but keep retry counts bounded.

## Artifact Expectations

For each Zeppelin validation step, save a structured artifact containing:

```yaml
note_id: ""
note_path: ""
paragraph_id: ""
status: ""
recovery_retry_count: 0
review_required: false
run_submitted: true
key_logs: ""
```

Use these artifacts as validation evidence before marking a run package ready for engineer review.
