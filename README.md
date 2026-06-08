# Harness for Data Development

A Hive-first ETL coding agent MVP for data engineers. The project explores how a coding agent can help data engineers turn frequent big-data development requirements into auditable Hive ETL drafts, validation artifacts, and scheduler drafts.

## Why

Data engineers often need to build new report pipelines quickly while avoiding common production issues such as missing partition filters, unclear metric definitions, unsafe SQL, and unvalidated scheduler configuration. This MVP focuses on a small team using Hive, Zeppelin, and DolphinScheduler.

## MVP Scope

Included:

- Hive-first semantic registry
- Requirement-to-ETL workflow artifacts
- Static Hive SQL safety validation
- Zeppelin validation stub for local development
- DolphinScheduler draft generation
- Review-only semantic patch drafts
- End-to-end tests for app behavior log cleaning and daily metric aggregation

Out of scope for the MVP:

- Iceberg and Paimon support
- Doris or ClickHouse schema mapping
- Full data middle platform features
- Automatic production writes
- Automatic DolphinScheduler publishing
- LLM-only semantic correctness gates

## Project Structure

```text
.
├── AGENTS.md                         # Agent workflow and safety rules
├── integrations/                     # External integration clients and stubs
├── openspec/                         # OpenSpec change proposal, design, specs, tasks
├── runs/                             # Runtime artifacts, ignored except .gitkeep
├── semantic-registry/                # File-backed semantic context
│   ├── domains/
│   ├── examples/
│   ├── joins/
│   ├── metrics/
│   └── tables/
├── skills/                           # Agent workflow skills
├── templates/run-artifacts/          # Run artifact templates
├── tests/                            # Pytest suite
├── tools/                            # Core workflow utilities
└── validation/                       # SQL safety validation
```

## Core Workflow

```text
Data engineering request
  ↓
Intent artifact
  ↓
Semantic context pack
  ↓
ETL plan
  ↓
Purpose-specific Hive SQL drafts
  ↓
Static SQL safety validation
  ↓
Zeppelin probe / validation execution
  ↓
DolphinScheduler draft
  ↓
Semantic patch draft
  ↓
Final review package
```

## Safety Model

Hard gates block unsafe or unreliable SQL patterns:

- Dangerous operations such as `DROP`, `ALTER`, `DELETE`, `UPDATE`
- Missing partition filters on configured large Hive tables
- Joins without explicit conditions

Soft warnings flag review-needed issues:

- Unknown metrics
- Unknown joins
- Wide scans or possible skew
- Missing semantic registry entries

The MVP does not automatically publish schedules or execute production writes.

## Quick Start

Install test dependencies if needed:

```bash
python3 -m pip install pytest pyyaml
```

Run the test suite:

```bash
python3 -m pytest
```

Expected current result:

```text
22 passed
```

## Example Usage

The end-to-end MVP runner is available in `tools/mvp_runner.py`:

```python
from tools.mvp_runner import run_daily_metric_mvp

run = run_daily_metric_mvp(
    runs_root="runs",
    registry_root="semantic-registry",
    request="Build daily DAU from dwd_app_event_di into ads_app_dau_di for bizdate ${bizdate}",
    source_table="dwd_app_event_di",
    target_table="ads_app_dau_di",
    metric="dau",
    upstream_task_map={"dwd_app_event_di": "dwd_app_event_di_daily"},
)

print(run.path)
```

This creates a run package with intent, context, ETL plan, SQL artifacts, validation output, scheduler draft, semantic patch draft, and final review summary.

## Semantic Registry Example

Table cards live under `semantic-registry/tables/`:

```yaml
table: dwd_app_event_di
layer: dwd
storage: hive
grain: one row per cleaned app event
partition:
  field: dt
  format: yyyyMMdd
fields:
  user_id:
    meaning: app user id after cleaning
    nullable: true
warnings:
  - use COUNT(DISTINCT user_id) for logged-in user metrics
```

Metrics live under `semantic-registry/metrics/`:

```yaml
metric: dau
name: Daily Active Users
expression: COUNT(DISTINCT user_id)
grain: dt
source_table: dwd_app_event_di
```

## Development Status

This repository is an MVP scaffold. The Zeppelin integration currently uses a safe local stub, and DolphinScheduler output is a local draft artifact only.
