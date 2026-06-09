## ADDED Requirements

### Requirement: Python Zeppelin REST client
The system SHALL provide a Python Zeppelin client that supports notebook lookup, notebook creation, paragraph creation, paragraph retrieval, paragraph update, paragraph execution, and async polling.

#### Scenario: Run new paragraph
- **WHEN** a caller requests execution of SQL against a note path with create-if-missing enabled
- **THEN** the client creates or finds the notebook, creates a paragraph with the correct interpreter magic, submits execution, polls until final status, and returns structured result metadata

#### Scenario: Run existing paragraph
- **WHEN** a caller provides a note id and paragraph id
- **THEN** the client fetches the paragraph, safety scans it, submits execution only if safe, polls until final status, and returns structured result metadata

### Requirement: Structured Zeppelin validation result
The system SHALL return structured Zeppelin execution results without credentials.

#### Scenario: Execution completes
- **WHEN** a paragraph run finishes or fails
- **THEN** the result contains note id, note path, paragraph id, status, run mode, review-required flag, run-submitted flag, recovery retry count, recovery detail, key logs, and raw response data without username or password fields

### Requirement: Zeppelin safety scan
The system SHALL scan paragraph text and refuse to submit high-risk Spark SQL operations.

#### Scenario: High-risk SQL detected
- **WHEN** paragraph text contains destructive or overwrite SQL such as INSERT OVERWRITE, DROP TABLE, TRUNCATE TABLE, DELETE FROM, UPDATE, MERGE INTO, or ALTER TABLE DROP PARTITION
- **THEN** the client returns a review-required result with run-submitted false and does not submit the job

### Requirement: Stub and REST modes
The system SHALL keep stub mode for local tests and provide REST mode for real Zeppelin operations.

#### Scenario: Stub execution
- **WHEN** a test uses stub mode
- **THEN** the client returns deterministic execution results without making network calls

### Requirement: Paragraph execution modes
The system SHALL support synchronous and asynchronous paragraph execution modes.

#### Scenario: Async paragraph execution
- **WHEN** the client executes a paragraph in async mode
- **THEN** it submits `POST /api/notebook/job/{noteId}/{paragraphId}` and polls until a terminal status or timeout

#### Scenario: Sync paragraph execution
- **WHEN** the client executes a paragraph in sync mode
- **THEN** it submits `POST /api/notebook/run/{noteId}/{paragraphId}` and parses the returned result status

### Requirement: Bounded polling
The system SHALL implement bounded polling for paragraph execution.

#### Scenario: Poll reaches success
- **WHEN** polling sees a paragraph result code of SUCCESS
- **THEN** the client returns a successful structured result

#### Scenario: Poll reaches failure
- **WHEN** polling sees ERROR or ABORT in job or paragraph state
- **THEN** the client returns a failed structured result with key logs

#### Scenario: Poll times out
- **WHEN** polling exceeds the configured timeout
- **THEN** the client returns a TIMEOUT structured result without continuing to poll

### Requirement: Runtime recovery
The system SHALL implement bounded runtime recovery for recoverable Spark failures.

#### Scenario: Recoverable Spark failure
- **WHEN** paragraph execution fails with stopped SparkContext, cancelled job group, job cancelled, or spark job abort text
- **THEN** the client stops the target paragraph job, restarts the bound interpreter when possible, retries within the configured limit, and records recovery detail

#### Scenario: Recovery limit exhausted
- **WHEN** recoverable failures continue after the retry limit
- **THEN** the client stops retrying and returns the latest failure with recovery retry count

### Requirement: Interpreter restart
The system SHALL resolve and restart the interpreter setting bound to the paragraph magic when recovery requires interpreter rebinding.

#### Scenario: Bound interpreter found
- **WHEN** paragraph text begins with interpreter magic such as `%spark.sql`, `%spark.pyspark`, or `%sh`
- **THEN** the client maps the magic to an interpreter setting and calls the interpreter restart API with the note id

#### Scenario: Bound interpreter missing
- **WHEN** the client cannot resolve an interpreter setting
- **THEN** recovery stops and the structured result records the missing setting in recovery detail

### Requirement: Diagnose rerun
The system SHALL implement deterministic diagnose-rerun behavior.

#### Scenario: Deterministic fix available
- **WHEN** an initial run fails and the failure log matches a supported auto-fix rule
- **THEN** the client updates or creates an auto-fixed paragraph, reruns once with recovery, and returns first-run status, diagnosis, fix reason, rerun paragraph id, and rerun status

#### Scenario: No deterministic fix available
- **WHEN** no auto-fix rule matches the failure log and paragraph code
- **THEN** the client stops without modifying the paragraph and returns failure logs for engineer review

### Requirement: Auto-fix rules
The system SHALL implement only deterministic Zeppelin paragraph auto-fix rules.

#### Scenario: Duplicate magic prefix
- **WHEN** code contains a duplicated interpreter magic prefix in the body
- **THEN** auto-fix removes the duplicate body prefix

#### Scenario: SQL sent to PySpark paragraph
- **WHEN** SQL text is sent as PySpark and the failure log indicates Python syntax failure
- **THEN** auto-fix wraps the SQL as `spark.sql(...).show(200, truncate=False)`

#### Scenario: PySpark call sent to SQL paragraph
- **WHEN** SQL mode receives `spark.sql(...)` and parser mismatch is detected
- **THEN** auto-fix extracts the SQL body

### Requirement: Safety gate in client run methods
The system SHALL enforce the high-risk SQL safety scan inside `ZeppelinRestClient.run_paragraph_sync` and `ZeppelinRestClient.run_paragraph_async` so that callers cannot bypass the gate by invoking the client directly.

#### Scenario: Direct client call with INSERT OVERWRITE is blocked
- **WHEN** a caller invokes `run_paragraph_sync` or `run_paragraph_async` on a paragraph whose text contains INSERT OVERWRITE, DROP TABLE, TRUNCATE TABLE, DELETE FROM, UPDATE, MERGE INTO, or ALTER TABLE DROP PARTITION
- **THEN** the client returns a structured result with `status="REVIEW_REQUIRED"`, `review_required=True`, `run_submitted=False`, and `matched_rules` listing the matched patterns, without submitting the paragraph

#### Scenario: Direct client call with safe SQL passes through
- **WHEN** a caller invokes `run_paragraph_sync` or `run_paragraph_async` on a paragraph whose text contains only safe SQL
- **THEN** the client submits the paragraph as usual and returns the normal execution result

### Requirement: PySpark safety scan for embedded SQL
The system SHALL extract SQL strings from PySpark paragraph bodies and apply the safety scan to them.

#### Scenario: PySpark paragraph wrapping INSERT OVERWRITE
- **WHEN** the client or CLI processes a PySpark paragraph containing `spark.sql("INSERT OVERWRITE ...")` or `spark.sql('''INSERT OVERWRITE ...''')`
- **THEN** the extracted SQL is run through the safety scan and the same review-required outcome applies when high-risk patterns are detected

