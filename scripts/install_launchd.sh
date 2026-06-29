#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PLIST_NAME="com.user.reddit-obsidian-inbox.plist"
PLIST_PATH="$HOME/Library/LaunchAgents/$PLIST_NAME"

DRY_RUN=false
SCHEDULE_TIME=""

for arg in "$@"; do
    case "$arg" in
        --dry-run)
            DRY_RUN=true
            ;;
        *)
            if [ -z "$SCHEDULE_TIME" ]; then
                SCHEDULE_TIME="$arg"
            fi
            ;;
    esac
done

if [ -z "$SCHEDULE_TIME" ]; then
    SCHEDULE_TIME=$("$PROJECT_DIR/.venv/bin/python" -c "import yaml; print(yaml.safe_load(open('$PROJECT_DIR/config.yaml')).get('schedule', {}).get('time', '09:00'))" 2>/dev/null || echo '09:00')
fi

if [[ ! "$SCHEDULE_TIME" =~ ^([0-9]{2}):([0-9]{2})$ ]]; then
    echo "Error: invalid schedule time '$SCHEDULE_TIME'. Expected HH:MM (24-hour format)." >&2
    exit 1
fi

HOUR="${BASH_REMATCH[1]}"
MIN="${BASH_REMATCH[2]}"

if [ "$HOUR" -gt 23 ] || [ "$MIN" -gt 59 ]; then
    echo "Error: invalid schedule time '$SCHEDULE_TIME'. Hour must be 00-23 and minute must be 00-59." >&2
    exit 1
fi

mkdir -p "$PROJECT_DIR/logs"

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

if [ "$DRY_RUN" = true ]; then
    echo "🔍 干运行模式：已生成 plist，但未加载定时任务"
else
    launchctl unload "$PLIST_PATH" 2>/dev/null || true
    launchctl load -w "$PLIST_PATH"
    echo "✅ 定时任务已安装：$PLIST_PATH"
fi
echo "   运行时间：每天 $SCHEDULE_TIME"
