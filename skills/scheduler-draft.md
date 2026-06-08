---
name: scheduler-draft
description: Use to generate review-only DolphinScheduler task drafts from final Hive ETL SQL and semantic context.
---

# Scheduler Draft Workflow

- Generate a local DolphinScheduler draft with task name, SQL entrypoint, bizdate parameter, upstream dependency suggestions, retry policy, owner, and warnings.
- Always set `publish: false`.
- Never publish or modify DolphinScheduler workflows automatically in the MVP.
