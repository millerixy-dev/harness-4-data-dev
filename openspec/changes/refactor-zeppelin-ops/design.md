## Context

The project already has a stub `integrations/zeppelin_client.py` and a detailed Codex-generated Zeppelin shell skill under `skills/zeppelin-notebook-sparksql/`. The shell implementation includes useful operational behavior but mixes API calls, safety checks, polling, auto-fix, recovery, and output formatting in one large script.

The Hive ETL workflow needs Zeppelin validation outputs as structured run artifacts. Python is a better home for the reusable client behavior because it can be unit tested and called directly by other workflow components.

## Goals / Non-Goals

**Goals:**

- Implement Zeppelin REST operations in Python.
- Preserve existing shell command compatibility through thin wrappers.
- Keep local `mode="stub"` support for fast tests and offline development.
- Preserve safety gate semantics for high-risk SQL.
- Return structured execution results suitable for run artifacts.
- Support create notebook, find notebook, create paragraph, run paragraph, run existing paragraph, async polling, and basic diagnose-rerun behavior.

**Non-Goals:**

- Remove the shell script entrypoints.
- Automatically execute production write SQL.
- Implement every edge case from the legacy shell script in one step.
- Store Zeppelin credentials in repository files.
- Replace the project SQL static validator.

## Decisions

### Decision 1: Python client is the source of truth

`integrations/zeppelin_client.py` will own Zeppelin REST calls, safety checks, paragraph text construction, result parsing, and structured outputs. Shell scripts will call `uv run python -m tools.zeppelin_cli`.

Alternative considered: keep shell as source of truth and add more tests around it. This keeps high complexity in shell and prevents direct Python reuse.

### Decision 2: Preserve shell compatibility with thin wrappers

Existing commands such as `run-paragraph`, `run-existing-paragraph`, `diagnose-rerun`, and `create-and-run` should remain available through `zeppelin_ops.sh`, but parsing and behavior should be delegated to Python.

Alternative considered: delete shell scripts. That would break existing operator habits and the imported Codex skill paths.

### Decision 3: Keep safety gates in both workflow and client layers

The static SQL validator remains the workflow-level gate. The Zeppelin client also scans paragraph text for destructive or overwrite patterns before execution, returning a review-required result rather than submitting high-risk SQL.

Alternative considered: rely only on the static validator. That misses direct CLI use and existing paragraph execution.

### Decision 4: Implement full bounded execution, recovery, and diagnose flows

The refactor should cover the execution and polling state machine, runtime recovery, and diagnose-rerun behavior from the shell script, but keep all retry counts bounded and observable in structured results.

Alternative considered: stop at core execution and leave runtime recovery in shell. That would keep the most fragile behavior in the least testable layer.

### Phase 0 compatibility contract

Before replacing shell internals, freeze user-visible behavior with golden tests:

- command names and supported options
- compatibility output fields
- blocked high-risk SQL patterns
- deterministic diagnose auto-fix rules
- `run_sql.sh` mapping to create-and-run SQL execution

This phase prevents an implementation that is technically cleaner but behaviorally incompatible.

### Execution state machine

```text
submit paragraph job
  -> poll job + paragraph
  -> SUCCESS: return success
  -> ERROR/ABORT: return failure or attempt recovery if recoverable
  -> RUNNING/PENDING: keep polling until timeout
  -> TIMEOUT: return timeout failure
```

Terminal statuses are `SUCCESS`, `ERROR`, `ABORT`, `FINISHED`, and `TIMEOUT`. Polling must use a bounded timeout and configurable interval.

### Runtime recovery flow

```text
run paragraph
  -> failure?
  -> recoverable message?
       - stopped SparkContext
       - cancelled job group
       - job cancelled
       - spark job abort
  -> stop target paragraph job
  -> resolve bound interpreter from paragraph magic
  -> restart interpreter setting for note
  -> retry paragraph
  -> stop when retry limit reached
```

Recovery results must include `recovery_retry_count` and `recovery_detail`.

### Diagnose-rerun flow

```text
create paragraph
  -> run with recovery
  -> success: return result
  -> failure: fetch paragraph + run logs
  -> auto_fix_code(lang, code, failure_log)
       - duplicate magic prefix
       - SQL text accidentally submitted as pyspark
       - spark.sql(...) accidentally submitted as SQL paragraph
  -> apply fixed paragraph text
  -> rerun with recovery once
  -> return first run logs, diagnosis, fix reason, rerun status
```

Auto-fix must be deterministic. If no rule matches, stop and return logs.

## Risks / Trade-offs

- Behavior drift from shell script → Preserve command names and add tests for expected wrapper invocation.
- Missing advanced recovery cases → Keep diagnose-rerun bounded and explicit; add recovery behavior incrementally.
- Real Zeppelin API variability → Isolate request/response parsing and keep stub mode for deterministic tests.
- Credential leakage → Client and CLI must not print passwords; structured results exclude credential fields.

### Phase 7 deep defense

The CLI safety gate is necessary but not sufficient: callers that import `ZeppelinRestClient` directly can still submit destructive paragraphs, and `--lang pyspark` paragraphs may embed `spark.sql("INSERT OVERWRITE …")`.

Mitigations:

- Sink `detect_high_risk_sql` into `run_paragraph_sync` and `run_paragraph_async` so any caller (CLI, run-package runner, future workflow code) is gated at the lowest layer.
- Extend the CLI to extract `spark.sql("…")` bodies (handling single, double, and triple-quoted strings) for `--lang pyspark` paragraphs and feed them into the same safety scan.
- Add bypass regression tests in `tests/test_zeppelin_client_safety.py` proving that direct client calls cannot ship destructive SQL.

Trade-off: the in-client gate adds one regex scan per submitted paragraph. Acceptable cost compared to silently submitting destructive DML.
