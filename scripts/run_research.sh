#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

# 激活虚拟环境
if [ -d ".venv" ]; then
    source .venv/bin/activate
fi

TOPIC="${1:-AI note-taking}"
KEYWORDS="${2:-}"
DEMO_FLAG=""

# 如果第三个参数是 --demo，则启用 demo 模式
if [ "${3:-}" = "--demo" ]; then
    DEMO_FLAG="--demo"
fi

if [ -n "$KEYWORDS" ]; then
    python src/main.py --topic "$TOPIC" --keywords "$KEYWORDS" $DEMO_FLAG
else
    python src/main.py --topic "$TOPIC" $DEMO_FLAG
fi
