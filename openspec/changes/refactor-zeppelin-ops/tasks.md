## 0. Phase 0: Compatibility Contract Freeze

- [x] 0.1 Add golden tests for existing `zeppelin_ops.sh` command names and supported options
- [x] 0.2 Add golden tests for required compatibility output fields: NOTE_ID, NOTE_PATH, PARAGRAPH_ID, STATUS, RUN_MODE, RECOVERY_RETRY_COUNT, RECOVERY_DETAIL, REVIEW_REQUIRED, and RUN_SUBMITTED
- [x] 0.3 Add golden tests for blocked SQL patterns copied from shell behavior
- [x] 0.4 Add golden tests for diagnose auto-fix rules copied from shell behavior
- [x] 0.5 Add golden tests for `run_sql.sh` mapping to create-and-run SQL execution

## 1. Python Client Core

- [x] 1.1 Add tests for Zeppelin safety scanning and paragraph text construction
- [x] 1.2 Move high-risk SQL detection and interpreter magic handling into `integrations/zeppelin_client.py`
- [x] 1.3 Add tests for REST notebook lookup, creation, paragraph creation, paragraph retrieval, and paragraph update using fake HTTP transport
- [x] 1.4 Implement Python REST client methods for notebook and paragraph operations

## 2. Phase 3: Execution and Polling

- [x] 2.1 Add tests for `run_paragraph_sync()` parsing SUCCESS, ERROR, and missing-result responses
- [x] 2.2 Implement `run_paragraph_sync()` with structured result output
- [x] 2.3 Add tests for `run_paragraph_async()` submitting paragraph jobs and handling submit failure
- [x] 2.4 Implement `run_paragraph_async()` using `POST /api/notebook/job/{noteId}/{paragraphId}`
- [x] 2.5 Add tests for `poll_until_finished()` covering SUCCESS, ERROR, ABORT, FINISHED, RUNNING, and TIMEOUT transitions
- [x] 2.6 Implement `poll_until_finished()` with bounded poll interval and timeout
- [x] 2.7 Add tests proving execution results include note id, note path, paragraph id, run mode, status, key logs, and raw response without credentials

## 3. Phase 4: Runtime Recovery

- [x] 3.1 Add tests for recoverable runtime failure detection from stopped SparkContext, cancelled job group, job cancelled, and spark job abort messages
- [x] 3.2 Implement recoverable failure detection
- [x] 3.3 Add tests for `stop_paragraph_job()` calling the target paragraph job delete endpoint only
- [x] 3.4 Implement `stop_paragraph_job()`
- [x] 3.5 Add tests for interpreter magic extraction and interpreter setting lookup from `GET /api/interpreter/setting`
- [x] 3.6 Implement interpreter setting resolution from `%spark.sql`, `%spark.pyspark`, `%sh`, and custom spark interpreter prefixes
- [x] 3.7 Add tests for `restart_bound_interpreter()` success and missing-setting failure
- [x] 3.8 Implement `restart_bound_interpreter()` using `PUT /api/interpreter/setting/restart/{id}` with note id payload
- [x] 3.9 Add tests for `run_paragraph_with_recovery()` retry success, retry exhaustion, and non-recoverable failure
- [x] 3.10 Implement `run_paragraph_with_recovery()` with bounded retry count and recovery detail fields

## 4. Phase 5: Diagnose-Rerun

- [x] 4.1 Add tests for `auto_fix_code()` duplicate magic removal
- [x] 4.2 Add tests for `auto_fix_code()` wrapping SQL text sent to PySpark when syntax failure appears
- [x] 4.3 Add tests for `auto_fix_code()` extracting SQL from `spark.sql(...)` sent to SQL mode
- [x] 4.4 Implement `auto_fix_code()` with deterministic fix reason output
- [x] 4.5 Add tests for `diagnose_and_rerun()` success-without-fix, failure-with-no-fix, and fixed-rerun paths
- [x] 4.6 Implement `diagnose_and_rerun()` with first-run status, failure logs, diagnosis, fix apply mode, rerun paragraph id, rerun status, and recovery counts

## 5. CLI and Shell Wrappers

- [x] 5.1 Add tests for `tools.zeppelin_cli` argument parsing and JSON output without credentials
- [x] 5.2 Implement `tools.zeppelin_cli` commands for create-notebook, run-paragraph, run-existing-paragraph, diagnose-rerun, and create-and-run
- [x] 5.3 Replace `zeppelin_ops.sh` implementation with a thin wrapper around `uv run python -m tools.zeppelin_cli`
- [x] 5.4 Replace `run_sql.sh` implementation with a thin wrapper around the Python CLI
- [x] 5.5 Add tests or script checks proving wrappers delegate to the Python CLI

## 6. Validation Workflow Integration

- [x] 6.1 Update `skills/zeppelin-validation.md` to name the Python client and CLI as the primary implementation
- [x] 6.2 Update existing Zeppelin validation tests to cover structured result fields from the Python client
- [x] 6.3 Preserve stub mode compatibility for local end-to-end MVP tests
- [x] 6.4 Run full `uv run pytest` verification

## 7. Phase 7: Deep Defense (defense-in-depth)

- [x] 7.1 Add regression test asserting `ZeppelinRestClient.run_paragraph_async` blocks INSERT OVERWRITE / DROP / DELETE / UPDATE / MERGE INTO / ALTER TABLE DROP PARTITION when called directly (no CLI in the loop)
- [x] 7.2 Add regression test asserting `ZeppelinRestClient.run_paragraph_sync` blocks the same high-risk patterns when called directly
- [x] 7.3 Add regression test asserting `run_paragraph_with_recovery` and `diagnose_and_rerun` inherit the same gate
- [x] 7.4 Sink `detect_high_risk_sql` into `ZeppelinRestClient.run_paragraph_sync` and `run_paragraph_async`, returning a `REVIEW_REQUIRED` structured result without HTTP submission
- [x] 7.5 Verify existing tests still pass and no double-prompt / double-output regression appears in CLI flow
- [x] 7.6 Add test asserting CLI `--lang pyspark` extracts and scans `spark.sql("...")` / `spark.sql('''...''')` bodies for high-risk SQL
- [x] 7.7 Implement PySpark embedded-SQL extraction in `tools/zeppelin_cli.py` (handles single quotes, double quotes, triple-quoted strings) and route through the same safety gate
- [x] 7.8 Update `tests/test_zeppelin_client_safety.py` with the new bypass-blocked regression coverage
- [x] 7.9 Run full `uv run pytest` verification
