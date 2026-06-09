---
name: hive-metastore-table-card
description: Use when creating or updating semantic-registry Hive table cards from Hive Metastore metadata.
---

# Hive Metastore Table Card

Use this skill to convert Hive Metastore table metadata into `semantic-registry/tables/<table>.yaml` table-card format.

## Required Environment Variables

Users must configure these variables before the agent connects to Hive via PyHive:

| Variable | Required | Meaning |
| --- | --- | --- |
| `HIVE_HOST` | yes | HiveServer2 host |
| `HIVE_PORT` | no | HiveServer2 port, default `10000` |
| `HIVE_USER` | no | Hive username |
| `HIVE_PASSWORD` | no | Hive password |
| `HIVE_AUTH` | no | PyHive auth mode, default `NONE` |

Store these in a local `.env` file or export them in the shell. `.env` is ignored by git and is loaded automatically by `tools.hive_metastore_table_card`.

## Workflow

1. Read the environment variables above.
2. Connect to Hive via PyHive in read-only metadata mode.
3. Run `DESCRIBE FORMATTED <database>.<table>`.
4. Parse table name, columns, partition keys, comments, and table comment.
5. Write a YAML draft at `semantic-registry/tables/<table>.yaml`.
6. Mark unknown business semantics with review-oriented placeholders or warnings.

## Command

```bash
uv run python -m tools.hive_metastore_table_card \
  --database app \
  --table dwd_app_event_di \
  --output semantic-registry/tables/dwd_app_event_di.yaml
```

For local testing without a live Metastore:

```bash
uv run python -m tools.hive_metastore_table_card \
  --database app \
  --table dwd_app_event_di \
  --metadata-fixture /path/to/hms_table_metadata.json \
  --output semantic-registry/tables/dwd_app_event_di.yaml
```

Current implementation uses PyHive and passes `HIVE_AUTH` through to `pyhive.hive.connect`.

## YAML Contract

Match the existing table-card shape:

```yaml
database: app
table: dwd_app_event_di
fully_qualified_name: app.dwd_app_event_di
layer: dwd
storage: hive
grain: TODO: confirm table grain with data owner
partition:
  fields:
    - name: dt
      type: string
      comment: business partition date
      format: yyyyMMdd
  primary_field: dt
  format: yyyyMMdd
fields:
  user_id:
    type: string
    meaning: TODO: confirm business meaning
    comment: ""
    nullable: null
common_filters:
  - dt = '${bizdate}'
sample:
  enabled: false
  row_limit: 20
  sample_sql: |
    SELECT *
    FROM app.dwd_app_event_di
    LIMIT 20
quality:
  primary_key_candidates: []
  recommended_checks: []
warnings:
  - Do not invent business meanings; confirm TODO fields before relying on this table card
```

## Mapping Rules

| Table-card field | Source |
| --- | --- |
| `table` | Hive table name |
| `layer` | Infer from prefix such as `ods_`, `dwd_`, `dws_`, `ads_`; otherwise `unknown` |
| `storage` | Always `hive` for this MVP skill |
| `grain` | Use table comment only if explicit; otherwise TODO |
| `database` | Hive database name |
| `fully_qualified_name` | `<database>.<table>` |
| `partition.fields` | Hive partition keys with name, type, comment, and inferred format |
| `partition.primary_field` | First Hive partition key, commonly `dt`; `null` for unpartitioned tables |
| `partition.format` | `yyyyMMdd` for `dt`, `TODO` for other partition keys, `null` when unpartitioned |
| `fields.<name>.type` | Hive column type |
| `fields.<name>.meaning` | Column comment if present; otherwise TODO |
| `fields.<name>.comment` | Raw Hive column comment |
| `fields.<name>.nullable` | `null` until nullability is available from profiling or other metadata |
| `common_filters` | Add partition filter for the primary partition key |
| `sample.sample_sql` | Safe sample query; do not store real sample rows in public repos |
| `quality.recommended_checks` | Static review hints such as unpartitioned table scan warnings |
| `warnings` | Include missing-comments and semantic-review warnings |

## Rules

- Do not invent business meanings, metric definitions, join keys, or grain.
- Do not write secrets, connection strings, or auth material into YAML files.
- Do not overwrite an existing table card without showing the diff for review.
- Prefer preserving existing reviewed semantic fields when refreshing physical metadata.
- If Metastore has no comments, generate TODO meanings and a warning.
