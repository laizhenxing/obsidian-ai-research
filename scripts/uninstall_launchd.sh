#!/usr/bin/env bash
set -euo pipefail

PLIST_NAME="com.user.reddit-obsidian-inbox.plist"
PLIST_PATH="$HOME/Library/LaunchAgents/$PLIST_NAME"

if [ -f "$PLIST_PATH" ]; then
    launchctl unload "$PLIST_PATH" 2>/dev/null || true
    rm "$PLIST_PATH"
    echo "✅ 定时任务已卸载"
else
    echo "ℹ️ 未找到定时任务"
fi
