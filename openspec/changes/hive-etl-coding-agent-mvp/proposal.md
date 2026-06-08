## Why

Data engineers need to turn frequent new reporting and app-behavior data requirements into reliable Hive ETL jobs faster, while avoiding common failures such as missing partition filters, unclear metric semantics, and unvalidated SQL. The MVP should focus on a small team using existing Zeppelin and DolphinScheduler infrastructure, not on a broad multi-engine data platform.

## What Changes

- Introduce a Hive-first ETL coding agent workflow for data engineers.
- Add a lightweight semantic registry for table cards, metric definitions, join guidance, and examples.
- Generate auditable run artifacts for each development task, including intent, context, ETL plan, SQL files, validation reports, scheduler drafts, and semantic patches.
- Validate generated Hive SQL with hard safety gates and soft quality warnings before execution.
- Execute development and validation SQL through Zeppelin, with repair guidance based on errors and validation output.
- Generate DolphinScheduler task drafts for engineer review without automatically publishing or modifying production schedules.
- Defer Iceberg, Paimon, Doris/ClickHouse schema mapping, full data middle platform features, and automatic production deployment.

## Capabilities

### New Capabilities
- `semantic-registry`: File-backed semantic context for Hive tables, fields, metrics, joins, warnings, and examples.
- `hive-etl-workflow`: Requirement-to-Hive-ETL workflow that creates run artifacts, ETL plans, SQL drafts, validations, and final delivery files.
- `sql-safety-validation`: Static Hive SQL validation with hard gates for dangerous or unreliable patterns and soft warnings for quality risks.
- `zeppelin-validation`: Zeppelin-backed SQL execution for probing, validating, and debugging generated Hive SQL.
- `scheduler-draft`: DolphinScheduler task draft generation for engineer review.

### Modified Capabilities

## Impact

- Affects project structure by adding agent rules, skills, semantic registry files, run artifact conventions, validation components, and integration stubs.
- Integrates with Hive metadata, Zeppelin, and DolphinScheduler in MVP scope.
- Does not require a data middle platform, cross-engine schema mapping, or automatic production write/publish permissions.
