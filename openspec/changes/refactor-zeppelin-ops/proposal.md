## Why

Zeppelin notebook operations are currently implemented primarily in shell scripts, which makes safety scanning, REST behavior, polling, runtime recovery, and run-artifact output hard to unit test and reuse from Python workflows. Moving the client behavior into Python keeps shell scripts as compatibility wrappers while making Zeppelin validation safer, testable, and easier for the agent workflow to call.

## What Changes

- Move core Zeppelin notebook operations from shell into `integrations/zeppelin_client.py`.
- Add a Python CLI entrypoint for create/run/diagnose operations.
- Keep existing shell scripts as thin wrappers around the Python CLI.
- Preserve existing safety gate behavior for high-risk SQL and review-only outcomes.
- Preserve async paragraph execution, polling, status reporting, and bounded recovery metadata.
- Keep stub mode for local tests and run-package workflows.

## Capabilities

### New Capabilities
- `zeppelin-client-python`: Python Zeppelin REST client for notebook creation, paragraph management, execution, polling, safety scanning, and structured result output.
- `zeppelin-cli-wrapper`: Python CLI plus shell compatibility wrappers for existing Zeppelin notebook operation commands.

### Modified Capabilities
- `zeppelin-validation`: Validation workflow uses the Python client/CLI as the primary implementation while preserving safety and evidence requirements.

## Impact

- Affects `integrations/zeppelin_client.py`, Zeppelin shell scripts, validation skill docs, and tests.
- Adds testable Python behavior for safety scanning, paragraph text building, REST request handling, polling, and CLI output.
- Does not remove Zeppelin shell entrypoints; they become high-level wrappers for compatibility.
