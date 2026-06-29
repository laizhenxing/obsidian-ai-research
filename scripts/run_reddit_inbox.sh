#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

PYTHON_BIN="python3"
if [ -x ".venv/bin/python" ]; then
    PYTHON_BIN=".venv/bin/python"
fi

SOURCE_FLAG=""
if [ -n "${1:-}" ]; then
    SOURCE_FLAG="--source $1"
fi

$PYTHON_BIN src/main_inbox.py --now $SOURCE_FLAG
