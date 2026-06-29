#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PLIST_NAME="com.user.reddit-obsidian-inbox.plist"
PLIST_PATH="$HOME/Library/LaunchAgents/$PLIST_NAME"

# 默认 09:00，可从 config.yaml 读取
SCHEDULE_TIME="${1:-09:00}"
HOUR="${SCHEDULE_TIME%%:*}"
MIN="${SCHEDULE_TIME##*:}"

cat > "$PLIST_PATH" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.user.reddit-obsidian-inbox</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/bash</string>
        <string>$PROJECT_DIR/scripts/run_reddit_inbox.sh</string>
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>$HOUR</integer>
        <key>Minute</key>
        <integer>$MIN</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>$PROJECT_DIR/logs/reddit_inbox.log</string>
    <key>StandardErrorPath</key>
    <string>$PROJECT_DIR/logs/reddit_inbox_error.log</string>
</dict>
</plist>
EOF

mkdir -p "$PROJECT_DIR/logs"

launchctl unload "$PLIST_PATH" 2>/dev/null || true
launchctl load -w "$PLIST_PATH"

echo "✅ 定时任务已安装：$PLIST_PATH"
echo "   运行时间：每天 $SCHEDULE_TIME"
