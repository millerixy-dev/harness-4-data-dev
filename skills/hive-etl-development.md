---
name: hive-etl-development
description: Use for Hive ETL development tasks that turn requirements into run artifacts, SQL drafts, validation outputs, scheduler drafts, and semantic patches.
---

# Hive ETL Development Workflow

1. Create a run directory.
2. Save the request.
3. Infer and save intent.
4. Build semantic context from registry and Hive metadata.
5. Write an ETL plan before final SQL.
6. Generate purpose-specific SQL artifacts.
7. Run static SQL safety validation.
8. Execute only safe probe and validation SQL through Zeppelin.
9. Produce final delivery files for engineer review.
10. Generate scheduler and semantic patch drafts only; do not publish or mutate production systems.
