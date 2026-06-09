#!/usr/bin/env bash
set -euo pipefail

# Backward-compatible wrapper that forwards SQL smoke tests to the Python CLI.

usage() {
  cat <<'EOF'
Usage:
  run_sql.sh --host URL --user USER --password PASS --sql "SQL" [options]

Options:
  --note-path PATH        Notebook path, default: liji/codex_<timestamp>
  --default-group GROUP   Notebook default interpreter group, default: spark
EOF
}

HOST=""
USER_NAME=""
PASSWORD=""
SQL_TEXT=""
NOTE_PATH=""
DEFAULT_GROUP="spark"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --host) HOST="${2:-}"; shift 2 ;;
    --user) USER_NAME="${2:-}"; shift 2 ;;
    --password) PASSWORD="${2:-}"; shift 2 ;;
    --sql) SQL_TEXT="${2:-}"; shift 2 ;;
    --note-path) NOTE_PATH="${2:-}"; shift 2 ;;
    --default-group) DEFAULT_GROUP="${2:-}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage; exit 2 ;;
  esac
done

if [[ -z "$HOST" || -z "$USER_NAME" || -z "$PASSWORD" || -z "$SQL_TEXT" ]]; then
  echo "Missing required arguments." >&2
  usage
  exit 2
fi

if [[ -z "$NOTE_PATH" ]]; then
  NOTE_PATH="liji/codex_$(date +%Y%m%d_%H%M%S)"
fi

ROOT_DIR="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$ROOT_DIR"

exec uv run python -m tools.zeppelin_cli create-and-run \
  --host "$HOST" \
  --user "$USER_NAME" \
  --password "$PASSWORD" \
  --note-path "$NOTE_PATH" \
  --default-group "$DEFAULT_GROUP" \
  --lang sql \
  --title "sql_smoke_test" \
  --code "$SQL_TEXT"
