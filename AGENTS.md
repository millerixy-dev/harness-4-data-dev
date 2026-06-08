# Hive ETL Coding Agent

This project builds a Hive-first data engineering coding agent for a small team of data engineers.

## Scope

- Use Hive as the MVP storage layer.
- Use Zeppelin only for development-time probe and validation execution.
- Generate DolphinScheduler task drafts only; never publish or modify production schedules automatically.
- Do not implement Iceberg, Paimon, Doris, ClickHouse schema mapping, or full data middle platform features in the MVP.

## Required Workflow

For every Hive ETL development task:

1. Create a unique run directory under `runs/`.
2. Save the original request as `request.md`.
3. Create `intent.yaml` before generating SQL.
4. Load semantic context from `semantic-registry/` and available Hive metadata.
5. Save assembled context as `context_pack.yaml`.
6. Create `etl_plan.md` before final SQL.
7. Generate purpose-specific SQL files under `sql/`.
8. Run static safety validation before any Zeppelin execution.
9. Execute only development-time probe and validation SQL through Zeppelin.
10. Persist validation outputs under `validation/`.
11. Generate a DolphinScheduler draft under `scheduler/` when final SQL is available.
12. Generate semantic patch drafts under `semantic_patch/` when reusable semantics are missing.
13. Produce final delivery artifacts under `final/` for engineer review.

## Safety Boundaries

- Do not invent business definitions. If registry context is missing, warn and create a semantic patch draft.
- Block dangerous SQL operations before execution.
- Block large table reads that lack configured partition filters.
- Block joins without explicit join conditions.
- Never automatically execute production writes.
- Never automatically publish DolphinScheduler workflows.
- Treat LLM semantic judgment as advisory, not as a hard gate.

## Artifact Contract

A normal run directory should contain:

```text
runs/<run_id>/
  request.md
  intent.yaml
  context_pack.yaml
  etl_plan.md
  sql/
  validation/
  scheduler/
  semantic_patch/
  final/
```
