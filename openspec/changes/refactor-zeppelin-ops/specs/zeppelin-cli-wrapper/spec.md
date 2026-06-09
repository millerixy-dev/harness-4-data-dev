## ADDED Requirements

### Requirement: Python CLI entrypoint
The system SHALL provide a Python CLI that delegates to the Zeppelin client.

#### Scenario: Run paragraph command
- **WHEN** a user invokes `uv run python -m tools.zeppelin_cli run-paragraph` with host, user, password, note path, lang, code, title, and run mode options
- **THEN** the CLI calls the Zeppelin client and prints the structured result to stdout

### Requirement: Shell compatibility wrappers
The system SHALL preserve existing `zeppelin_ops.sh` and `run_sql.sh` commands as thin wrappers around the Python CLI.

#### Scenario: Wrapper delegates to Python
- **WHEN** a user invokes `bash zeppelin_ops.sh run-paragraph` with the same options as before
- **THEN** the script executes `uv run python -m tools.zeppelin_cli run-paragraph` with the corresponding arguments and no additional authentication logic

### Requirement: No credentials in output
The system SHALL exclude username and password from structured results and displayed output.

#### Scenario: Result printed
- **WHEN** the CLI prints execution results
- **THEN** username and password fields from the request are not present in the output

### Requirement: Compatibility contract freeze
The system SHALL preserve the user-visible command and output contract of the legacy shell scripts.

#### Scenario: Legacy command names remain available
- **WHEN** a user invokes create-notebook, run-paragraph, run-existing-paragraph, diagnose-rerun, or create-and-run through `zeppelin_ops.sh`
- **THEN** the wrapper forwards the command to the Python CLI without changing the command name

#### Scenario: Legacy run_sql wrapper remains available
- **WHEN** a user invokes `run_sql.sh --sql ...`
- **THEN** the wrapper forwards the request to the Python CLI create-and-run command with SQL language semantics

#### Scenario: Compatibility output fields remain available
- **WHEN** a command finishes, blocks for review, or fails
- **THEN** compatibility output includes NOTE_ID, NOTE_PATH, PARAGRAPH_ID, STATUS, RUN_MODE, RECOVERY_RETRY_COUNT, RECOVERY_DETAIL, REVIEW_REQUIRED, and RUN_SUBMITTED when applicable

### Requirement: Compatibility golden tests
The system SHALL include golden tests that lock legacy shell safety and diagnose behavior before implementation replacement.

#### Scenario: Safety patterns copied from shell behavior
- **WHEN** Python safety scanning is tested
- **THEN** the blocked pattern list matches the legacy shell behavior for DROP TABLE, DROP DATABASE, DROP SCHEMA, TRUNCATE TABLE, INSERT OVERWRITE, INSERT OVERWRITE DIRECTORY, DELETE FROM, UPDATE, MERGE INTO, and ALTER TABLE DROP PARTITION

#### Scenario: Diagnose auto-fix rules copied from shell behavior
- **WHEN** Python diagnose auto-fix rules are tested
- **THEN** they cover duplicate interpreter magic removal, SQL text sent to PySpark, and spark.sql(...) sent to SQL mode

### Requirement: PySpark safety gate in CLI
The system SHALL apply the high-risk SQL safety scan to PySpark commands as well, not only to `--lang sql` commands.

#### Scenario: PySpark code embedding INSERT OVERWRITE
- **WHEN** a user invokes the CLI with `--lang pyspark` and a code body containing `spark.sql("INSERT OVERWRITE ...")` or similar high-risk SQL inside `spark.sql(...)`
- **THEN** the CLI reports `STATUS=REVIEW_REQUIRED`, `RUN_SUBMITTED=0`, exits non-zero, and does not submit the paragraph

#### Scenario: PySpark code without embedded SQL
- **WHEN** the PySpark body has no `spark.sql(...)` call
- **THEN** the CLI does not block on SQL grounds and only the regular execution path applies