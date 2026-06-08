## ADDED Requirements

### Requirement: DolphinScheduler task draft
The system SHALL generate DolphinScheduler task draft artifacts for engineer review after Hive ETL SQL artifacts are prepared.

#### Scenario: Generate scheduler draft
- **WHEN** final Hive ETL SQL is available
- **THEN** the system creates a DolphinScheduler task draft containing task name, SQL entrypoint, bizdate parameter, expected upstream dependencies, retry policy, and owner placeholder

### Requirement: No automatic schedule publishing
The system SHALL NOT automatically publish or modify DolphinScheduler workflows in the MVP.

#### Scenario: Draft created
- **WHEN** a scheduler draft is generated
- **THEN** the system saves it as a local artifact and requires engineer review before any production scheduling action

### Requirement: Dependency suggestions
The system SHALL suggest upstream task dependencies from semantic context, Hive table usage, and ETL plan inputs when available.

#### Scenario: Upstream inputs identified
- **WHEN** the ETL plan lists source Hive tables with known upstream tasks
- **THEN** the scheduler draft includes those tasks as dependency suggestions
