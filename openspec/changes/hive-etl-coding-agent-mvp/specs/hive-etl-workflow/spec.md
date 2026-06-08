## ADDED Requirements

### Requirement: Requirement-to-ETL workflow
The system SHALL transform a data engineering requirement into an auditable Hive ETL run package containing intent, semantic context, ETL plan, SQL drafts, validation artifacts, scheduler draft, semantic patch drafts, and final delivery files.

#### Scenario: Create run package
- **WHEN** an engineer starts a new Hive ETL development task
- **THEN** the system creates a unique run directory with the required artifact structure

#### Scenario: Generate ETL plan before final SQL
- **WHEN** the system has assembled semantic and Hive context
- **THEN** it creates an ETL plan before producing final delivery SQL

### Requirement: Multi-file SQL drafts
The system SHALL organize generated SQL into purpose-specific files for probing, target table creation, partition insertion, result validation, and reconciliation when applicable.

#### Scenario: Daily metric task
- **WHEN** the requirement describes a daily metric aggregation
- **THEN** the system produces separate SQL drafts for source probing, target DDL, partition insert, validation, and reconciliation

### Requirement: Human-reviewed delivery
The system SHALL produce final artifacts for engineer review and SHALL NOT automatically execute production writes or publish schedules.

#### Scenario: Final package ready
- **WHEN** validation artifacts are available and final SQL has been generated
- **THEN** the system marks the run package as ready for engineer review rather than deploying it automatically
