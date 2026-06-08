---
name: zeppelin-validation
description: Use to execute development-time Hive SQL probes and validation queries through Zeppelin after static safety checks pass.
---

# Zeppelin Validation Workflow

- Submit only SQL that passed hard safety gates.
- Capture status, row counts, sample rows, paragraph references, and errors.
- Persist all outputs under the run validation directory.
- Stop automatic repair when the configured attempt limit is exceeded.
