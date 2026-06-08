## ADDED Requirements

### Requirement: Hard SQL safety gates
The system SHALL block execution or delivery of Hive SQL that fails hard safety gates.

#### Scenario: Dangerous operation detected
- **WHEN** generated SQL contains dangerous operations such as DROP, ALTER, DELETE, UPDATE, or unreviewed production INSERT OVERWRITE
- **THEN** the system blocks execution and records a validation error

#### Scenario: Missing partition filter on large table
- **WHEN** generated SQL reads a configured large partitioned Hive table without an accepted partition filter
- **THEN** the system blocks execution and records a missing partition validation error

#### Scenario: Join without condition
- **WHEN** generated SQL contains a JOIN without an ON or USING condition
- **THEN** the system blocks execution and records a join validation error

### Requirement: Soft SQL quality warnings
The system SHALL record soft warnings for incomplete semantic coverage or quality risks without blocking execution by default.

#### Scenario: Unknown metric definition
- **WHEN** generated SQL uses a metric that is not defined in the semantic registry
- **THEN** the system records a warning that the metric requires engineer review

#### Scenario: Possible scan or skew risk
- **WHEN** generated SQL appears to scan a wide partition range or join on a potentially skewed key
- **THEN** the system records a warning with the suspected risk

### Requirement: Validation report artifact
The system SHALL persist static validation results as structured artifacts in the run directory.

#### Scenario: Validation completed
- **WHEN** static validation finishes
- **THEN** the system writes a validation report containing pass/fail status, hard errors, soft warnings, and suggested repair actions
