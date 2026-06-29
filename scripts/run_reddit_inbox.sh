#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

if [ -d ".venv" ]; then
    source .venv/bin/activate
fi

SOURCE_FLAG=""
if [ -n "${1:-}" ]; then
    SOURCE_FLAG="--source $1"
fi

python src/main_inbox.py --now $SOURCE_FLAG
