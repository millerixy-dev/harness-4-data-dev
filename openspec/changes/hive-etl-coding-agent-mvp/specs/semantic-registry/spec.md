## ADDED Requirements

### Requirement: File-backed semantic registry
The system SHALL maintain reusable Hive semantic context in file-backed registry entries for domains, tables, metrics, joins, warnings, and examples.

#### Scenario: Load table card context
- **WHEN** a workflow references a Hive table with a matching table card
- **THEN** the system includes the table's grain, partition field, field meanings, time semantics, common filters, and warnings in the context pack

#### Scenario: Missing semantic entry
- **WHEN** a referenced Hive table, field, metric, or join has no matching registry entry
- **THEN** the system records a soft warning instead of inventing the missing business definition

### Requirement: Semantic patch drafts
The system SHALL produce semantic patch drafts when a run identifies reusable table, metric, join, or example knowledge that is absent from the registry.

#### Scenario: New metric discovered during ETL development
- **WHEN** a run produces a final metric definition not present in the registry
- **THEN** the system creates a reviewable metric patch artifact without automatically updating the registry

### Requirement: Hive metadata enrichment
The system SHALL enrich semantic context with available Hive physical metadata such as columns, types, partition fields, and table location when accessible.

#### Scenario: Hive metadata is available
- **WHEN** Hive metadata exists for a table used by the workflow
- **THEN** the system includes physical schema and partition metadata in the context pack alongside semantic registry data
