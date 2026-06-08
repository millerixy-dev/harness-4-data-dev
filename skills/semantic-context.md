---
name: semantic-context
description: Use to assemble semantic context packs from file-backed registry entries and Hive physical metadata.
---

# Semantic Context Workflow

- Load table cards, metrics, joins, and examples from `semantic-registry/`.
- Enrich context with Hive metadata when available.
- Warn when semantics are missing instead of inventing definitions.
- Create semantic patch drafts for review when reusable definitions emerge.
