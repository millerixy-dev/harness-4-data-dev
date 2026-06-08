## Context

The MVP targets a team of five data engineers with frequent new reporting and app-behavior data development needs. Hive is the initial storage layer, Zeppelin already exists for development-time SQL execution, and DolphinScheduler already exists for workflow scheduling. There is no data middle platform, and task failures affect business reports rather than online transactions.

The system should therefore behave like a Hive ETL coding agent, not a generic NL2SQL answer bot. It should help engineers turn requirements into auditable Hive ETL drafts, validate them through existing tools, and capture semantic knowledge as a byproduct of development.

## Goals / Non-Goals

**Goals:**

- Provide a repeatable requirement-to-Hive-ETL workflow for data engineers.
- Keep every run auditable through filesystem artifacts.
- Use a lightweight file-backed semantic registry as the source of reusable table, field, metric, join, warning, and example context.
- Validate Hive SQL with deterministic hard gates before execution.
- Surface soft quality warnings without blocking development unnecessarily.
- Execute probe and validation SQL through Zeppelin.
- Generate DolphinScheduler task drafts for human review.
- Produce semantic patch drafts when a run discovers reusable table or metric knowledge.

**Non-Goals:**

- Support Iceberg or Paimon in the MVP.
- Map Hive schemas to Doris or ClickHouse schemas in the MVP.
- Build a full data middle platform, lineage platform, or metric governance system.
- Automatically publish DolphinScheduler workflows.
- Automatically execute production writes without engineer review.
- Guarantee business correctness solely through LLM judgment.

## Decisions

### Decision 1: Model the product as a Hive ETL coding agent, not single-shot NL2SQL

The workflow will start from a development requirement and produce an ETL run package: intent, context pack, ETL plan, SQL drafts, validation outputs, scheduler draft, semantic patch draft, and final delivery files.

Alternative considered: natural language question to a single SQL query and result. That is useful for analysts, but it does not match the daily work of data engineers who deliver pipelines, reports, validation SQL, and scheduler configuration.

### Decision 2: Use filesystem run artifacts as the agent's external work memory

Each task creates a run directory with stable artifacts, for example:

```text
runs/<run_id>/
  request.md
  intent.yaml
  context_pack.yaml
  etl_plan.md
  sql/
    01_probe_source.sql
    02_create_target_table.sql
    03_insert_target_partition.sql
    04_validate_result.sql
    05_reconcile.sql
  validation/
    static_validation.json
    zeppelin_probe_output.json
    dqc_report.json
  scheduler/
    dolphinscheduler_task.yaml
  semantic_patch/
  final/
```

Alternative considered: keep state only in chat context. That makes runs hard to replay, compare, review, or learn from.

### Decision 3: Keep the semantic registry lightweight and file-backed

The MVP registry will use YAML files for domains, table cards, metrics, joins, and examples. Physical metadata can be pulled from Hive where available, while business semantics remain explicit and reviewable in files.

Alternative considered: build a database-backed semantic service first. That adds operational and schema complexity before the team has validated which semantic fields are actually useful.

### Decision 4: Separate hard gates from soft warnings

Hard gates block execution or delivery when the SQL is dangerous or structurally unreliable. They include parse failure, dangerous write operations, missing partition filters on configured large tables, unconditional production `SELECT *`, and joins without conditions.

Soft warnings flag incomplete semantics or quality risks, including missing metric definitions, unknown join guidance, large scan ranges, possible skew, high null rates, or unusual row-count changes.

Alternative considered: make every semantic issue blocking. That would stall adoption during registry cold start and prevent engineers from using the agent to improve the registry incrementally.

### Decision 5: Treat Zeppelin and DolphinScheduler as controlled integrations

Zeppelin is used for development-time probe and validation execution. DolphinScheduler output is a draft artifact for engineer review, not an automatically published workflow.

Alternative considered: agent directly deploys or modifies production schedules. That is too risky for an MVP whose failures affect business reporting.

### Decision 6: Semantic correctness is captured through registry constraints plus validation artifacts

The agent should not invent business truth. It should use semantic registry entries when available, warn when definitions are missing, and produce semantic patch drafts for review when new definitions emerge. LLM-based semantic checks may be useful as annotations, but MVP blocking behavior should rely on deterministic validation and human review.

Alternative considered: use an LLM judge as the semantic validation gate. That creates an agent-reviewing-agent loop and overstates the determinism of the system.

## Risks / Trade-offs

- Registry cold start limits answer quality → Seed the MVP with table cards and metrics for the first 3 representative use cases, then let semantic patches grow coverage.
- Too many hard gates slow engineers down → Keep hard gates focused on dangerous or high-confidence failures; use warnings for incomplete semantics.
- Zeppelin execution can be slow or flaky → Treat Zeppelin output as validation evidence and preserve errors in run artifacts for repair, without hiding failures.
- Agent may loop while repairing SQL → Limit repair attempts per stage and require escalation when the same issue repeats.
- Generated DolphinScheduler drafts may be incomplete → Mark them as drafts and require engineer review before publishing.
- File-backed registry may become hard to query later → Keep schema simple and deterministic so it can migrate to a service if adoption grows.

## Migration Plan

1. Initialize project structure for agent rules, skills, semantic registry, runs, validation, and integration stubs.
2. Seed semantic registry with minimal Hive table cards and metrics for app behavior log cleaning and daily metric aggregation examples.
3. Implement local/static validation before any Zeppelin integration.
4. Add Zeppelin execution for probe and validation SQL.
5. Add DolphinScheduler draft generation after SQL artifacts are stable.
6. Run the MVP against 3 representative tasks: behavior log cleaning, daily metric aggregation, and scheduler draft generation.

Rollback is straightforward during MVP because the system only creates local artifacts and drafts; it should not publish schedules or execute production writes automatically.

## Open Questions

- Which Hive tables and app behavior metrics should seed the first semantic registry examples?
- Which partition field names should be recognized by default beyond `dt`?
- What Zeppelin authentication and notebook lifecycle rules are required?
- What minimal DolphinScheduler draft format is most useful to the team: YAML, JSON, or human-readable markdown?
