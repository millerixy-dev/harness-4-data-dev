## MODIFIED Requirements

### Requirement: Zeppelin-backed validation execution
The system SHALL execute development-time probe and validation SQL through the Python Zeppelin client or its CLI wrapper when SQL passes hard safety gates.

#### Scenario: Probe SQL execution
- **WHEN** probe SQL passes hard safety validation
- **THEN** the system submits it through the Python Zeppelin client or CLI wrapper and captures status, output sample, row count when available, errors, note id, note path, and paragraph reference

#### Scenario: Execution error captured
- **WHEN** Zeppelin returns a SQL or runtime error
- **THEN** the system persists the structured error output in the run directory for repair and review

### Requirement: Bounded repair loop
The system SHALL limit SQL repair attempts after validation or Zeppelin execution failures.

#### Scenario: Repeated execution failure
- **WHEN** the same stage fails repeatedly beyond the configured repair limit
- **THEN** the system stops automatic repair and marks the run as requiring engineer intervention

### Requirement: Notebook traceability
The system SHALL associate Zeppelin execution artifacts with the run identifier.

#### Scenario: SQL submitted to Zeppelin
- **WHEN** the system submits SQL for execution
- **THEN** the captured output includes the run identifier and a notebook or paragraph reference when available
