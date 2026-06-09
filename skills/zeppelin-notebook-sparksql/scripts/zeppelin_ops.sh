#!/usr/bin/env bash
set -euo pipefail

# Thin wrapper around the Python Zeppelin CLI.
# All command parsing, safety checks, REST calls, polling, runtime
# recovery, and diagnose-rerun logic live in tools/zeppelin_cli.py.

ROOT_DIR="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$ROOT_DIR"

exec uv run python -m tools.zeppelin_cli "$@"
