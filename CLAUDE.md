# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Common Commands

Run the full test suite:

```bash
uv run pytest
```

Run a single test file:

```bash
uv run pytest tests/test_sql_validator.py
```

Run a single test case:

```bash
uv run pytest tests/test_sql_validator.py::test_blocks_dangerous_operations
```

Check OpenSpec change status:

```bash
openspec status --change hive-etl-coding-agent-mvp
```

## Project Purpose

This repository is a Hive-first ETL coding agent MVP for data engineers. It helps turn frequent big-data development requirements into auditable Hive ETL drafts, validation artifacts, and DolphinScheduler drafts.

The MVP assumes:

- Hive is the storage layer.
- Zeppelin is used only for development-time probe and validation execution.
- DolphinScheduler output is a local review draft only.
- Runtime artifacts are generated under `runs/` and ignored except `runs/.gitkeep`.

Out of scope for the MVP:

- Iceberg and Paimon support.
- Doris or ClickHouse schema mapping.
- Full data middle platform features.
- Automatic production writes.
- Automatic DolphinScheduler publishing.
- LLM-only semantic correctness gates.

## Architecture Overview

The main workflow is:

```text
Data engineering request
  -> intent artifact
  -> semantic context pack
  -> ETL plan
  -> purpose-specific Hive SQL drafts
  -> static SQL safety validation
  -> Zeppelin probe / validation execution
  -> DolphinScheduler draft
  -> semantic patch draft
  -> final review package
```

Important directories:

- `semantic-registry/`: file-backed semantic context for domains, Hive table cards, metrics, joins, and examples.
- `tools/`: core workflow utilities for registry loading, context pack assembly, semantic patch writing, run artifacts, ETL workflow rendering, scheduler drafts, and the end-to-end MVP runner.
- `validation/`: static Hive SQL safety validation.
- `integrations/`: external integration clients; Zeppelin currently uses a safe local stub.
- `skills/`: agent workflow skill documents.
- `templates/run-artifacts/`: templates for generated run artifacts.
- `openspec/`: change proposal, design, specs, and implementation task checklist.

## Core Modules

- `tools/registry_loader.py`: loads YAML registry entries for tables, metrics, joins, and examples.
- `tools/context_pack.py`: builds context packs from registry entries and optional Hive physical metadata.
- `tools/semantic_patch.py`: writes review-only semantic patch drafts.
- `tools/run_artifacts.py`: creates run directories and final review summaries.
- `tools/etl_workflow.py`: infers simple Hive ETL intent, renders ETL plans, and creates purpose-specific SQL artifacts.
- `tools/scheduler_draft.py`: writes review-only DolphinScheduler task drafts with `publish: false`.
- `tools/mvp_runner.py`: wires the MVP flow end-to-end for daily metric scenarios.
- `validation/sql_validator.py`: enforces hard SQL gates and soft warnings.
- `integrations/zeppelin_client.py`: provides stub Zeppelin execution and bounded repair tracking.

## Safety and Workflow Rules

Follow the rules in `AGENTS.md` when changing or extending agent behavior. In particular:

- Create `intent.yaml` before generating final SQL.
- Build and persist `context_pack.yaml` from semantic registry data.
- Create `etl_plan.md` before final SQL.
- Run static safety validation before any Zeppelin execution.
- Generate DolphinScheduler drafts only; do not publish or mutate production workflows.
- Generate semantic patch drafts when reusable semantics are missing; do not silently invent business definitions.

Hard SQL validation gates currently block:

- Dangerous operations such as `DROP`, `ALTER`, `DELETE`, and `UPDATE`.
- Reads from configured large partitioned Hive tables without required partition filters.
- Joins without explicit conditions.

Soft warnings flag issues that need review, such as unknown metrics, unknown joins, wide scans or skew risk, and missing semantic registry entries.

## Testing Map

Use the focused tests when modifying specific areas:

- Registry loading: `tests/test_registry_loader.py`
- Context pack assembly: `tests/test_context_pack.py`
- Semantic patch drafts: `tests/test_semantic_patch.py`
- Run artifact management: `tests/test_run_artifacts.py`
- ETL intent/plan/SQL rendering: `tests/test_etl_workflow.py`
- SQL safety validation: `tests/test_sql_validator.py`
- Zeppelin stub and repair tracking: `tests/test_zeppelin_client.py`
- Scheduler drafts: `tests/test_scheduler_draft.py`
- End-to-end MVP flow: `tests/test_e2e_mvp.py`

Run `uv run pytest` before claiming the repo is in a passing state.
