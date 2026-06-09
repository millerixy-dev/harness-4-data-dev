---
name: zeppelin-notebook-sparksql
description: "Operate Zeppelin notebooks through REST API: create notebooks, add and run paragraphs on specified notebooks (spark.sql, spark.pyspark, sh), and handle failed runs by pulling logs, diagnosing likely root cause, auto-modifying paragraph content, then rerunning once."
---

# Zeppelin Notebook SparkSQL

Use this skill when the user wants notebook operations in Zeppelin automation instead of manual UI actions.

## Capabilities

1. Create notebook in a specific path.
2. Add new paragraph to an existing notebook and execute it.
3. Execute an existing paragraph by paragraph ID using Zeppelin's asynchronous paragraph job API, then poll the job/paragraph until the final result is known.
4. Support interpreters: `%spark.sql`, `%spark.pyspark`, `%sh`.
5. On runtime failures like `stopped SparkContext` or cancelled job groups, attempt interpreter-level recovery and retry execution.
6. On failure, fetch run output and paragraph details, infer common issues, apply an automatic fix, and rerun once.
7. Block high-risk Spark SQL DML/DDL before creating or running paragraphs and require manual review.

## Entry Script

Use [zeppelin_ops.sh](/Users/liji/.codex/skills/zeppelin-notebook-sparksql/scripts/zeppelin_ops.sh) as the primary interface.

## Command 1: Create Notebook

```bash
bash scripts/zeppelin_ops.sh create-notebook \
  --host "http://172.20.47.181:8089" \
  --user "liji" \
  --password "$ZEPPELIN_PASSWORD" \
  --note-path "liji/new_note_$(date +%Y%m%d_%H%M%S)"
```

## Command 2: Add Paragraph and Execute

SQL:

```bash
bash scripts/zeppelin_ops.sh run-paragraph \
  --host "http://172.20.47.181:8089" \
  --user "liji" \
  --password "$ZEPPELIN_PASSWORD" \
  --note-id "2MPTRN89V" \
  --lang sql \
  --code "show databases;"
```

PySpark:

```bash
bash scripts/zeppelin_ops.sh run-paragraph \
  --host "http://172.20.47.181:8089" \
  --user "liji" \
  --password "$ZEPPELIN_PASSWORD" \
  --note-path "liji/existing_note" \
  --lang pyspark \
  --code 'spark.sql("show databases").show(20, truncate=False)'
```

Shell:

```bash
bash scripts/zeppelin_ops.sh run-paragraph \
  --host "http://172.20.47.181:8089" \
  --user "liji" \
  --password "$ZEPPELIN_PASSWORD" \
  --note-id "2MPTRN89V" \
  --lang sh \
  --code "echo hello"
```

## Command 3: Diagnose Failure, Auto-Fix, Rerun

```bash
bash scripts/zeppelin_ops.sh diagnose-rerun \
  --host "http://172.20.47.181:8089" \
  --user "liji" \
  --password "$ZEPPELIN_PASSWORD" \
  --note-path "liji/auto_fix_demo" \
  --create-if-missing \
  --lang pyspark \
  --code "show databases;"
```

## Command 4: Run Existing Paragraph (UI Triangle Equivalent)

The default run mode is `async`: `POST /api/notebook/job/{noteId}/{paragraphId}` followed by polling. Use `--run-mode sync` only when the synchronous `POST /api/notebook/run/{noteId}/{paragraphId}` behavior is specifically needed.

By paragraph id:

```bash
bash scripts/zeppelin_ops.sh run-existing-paragraph \
  --host "http://172.20.47.181:8089" \
  --user "liji" \
  --password "$ZEPPELIN_PASSWORD" \
  --note-id "2MPTRN89V" \
  --paragraph-id "paragraph_1777021625746_1642556796" \
  --poll-interval 10 \
  --poll-timeout 3600
```

By paragraph title (picks the latest paragraph with exact same title):

```bash
bash scripts/zeppelin_ops.sh run-existing-paragraph \
  --host "http://172.20.47.181:8089" \
  --user "liji" \
  --password "$ZEPPELIN_PASSWORD" \
  --note-id "2MPTRN89V" \
  --paragraph-title "qa_all_xyods_field_consistency"
```

## Auto-Fix Rules

1. Remove duplicated interpreter magic inside code body (`%spark.sql`, `%spark.pyspark`, `%sh`).
2. For `pyspark`: if SQL text is sent directly and failure contains syntax errors, wrap as:
   `spark.sql("""...""").show(200, truncate=False)`.
3. For `sql`: if code is pyspark-style `spark.sql(...)` and parser mismatch is detected, extract SQL body.

## Safety Gate

Before creating or running a paragraph, the script scans the paragraph text after removing comments and interpreter magic. If high-risk SQL is detected while creating a new paragraph, it creates the paragraph with a review warning comment header, exits with code `3`, does not submit the job, and prints `REVIEW_REQUIRED=1` plus `RUN_SUBMITTED=0`.

For `run-existing-paragraph`, the script fetches the existing paragraph text and scans it before submitting the job. If high-risk SQL is detected, it exits with code `3` and does not execute the paragraph; the user must review and run manually in Zeppelin.

Blocked patterns:

1. `DROP TABLE`
2. `DROP DATABASE` / `DROP SCHEMA`
3. `TRUNCATE TABLE`
4. `INSERT OVERWRITE` and `INSERT OVERWRITE DIRECTORY`
5. `DELETE FROM`
6. `UPDATE ... SET`
7. `MERGE INTO`
8. `ALTER TABLE ... DROP PARTITION`

Review comment header added to newly created high-risk paragraphs:

```sql
-- REVIEW_REQUIRED=1
-- High-risk Spark SQL operation detected: ...
-- Risk: destructive or overwrite DML/DDL can delete data, overwrite tables/partitions, or mutate many rows.
-- This paragraph was created but not executed by the skill. Review the SQL manually before running in Zeppelin.
```

## Runtime Recovery Rules

1. If run result indicates `stopped SparkContext` or job cancellation, script retries automatically after recovery.
2. Recovery sequence is:
   - `DELETE /api/notebook/job/{noteId}/{paragraphId}` to stop only the target paragraph job.
   - Read the paragraph magic (`%spark.sql`, `%spark_qysjrh.sql`, `%sh`, etc.) and resolve the bound interpreter setting from `GET /api/interpreter/setting`.
   - `PUT /api/interpreter/setting/restart/{interpreterSettingId}` with `{"noteId":"..."}` to force interpreter/session rebinding when authorized.
3. `PUT /api/notebook/{noteId}/clear` is not used for runtime recovery; Zeppelin's notebook API defines it as clearing paragraph output, not restarting SparkContext.
4. Retry count is reported as `RECOVERY_RETRY_COUNT` (or `FIRST_RUN_RECOVERY_RETRY_COUNT` / `RERUN_RECOVERY_RETRY_COUNT` for diagnose flow). Recovery outcome is reported as `RECOVERY_DETAIL`.

## Operational Rules

1. Never print credentials in final user output.
2. Always report `NOTE_ID`, `NOTE_PATH`, `PARAGRAPH_ID`, execution status, retry count, and key logs.
3. If no deterministic auto-fix matches, return failure logs and stop (do not fabricate fixes).
4. Prefer this skill script over ad-hoc curl sequences for repeatable runs.

## Compatibility

[run_sql.sh](/Users/liji/.codex/skills/zeppelin-notebook-sparksql/scripts/run_sql.sh) is kept as a backward-compatible wrapper for quick SQL smoke tests.
