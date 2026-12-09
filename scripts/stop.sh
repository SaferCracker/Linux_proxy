#!/bin/bash
# 停止 mihomo 代理服务

# 自动检测项目目录
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PID_FILE="$PROJECT_DIR/mihomo.pid"
UI_PROXY_PID_FILE="$PROJECT_DIR/ui-proxy.pid"

if [ -f "$UI_PROXY_PID_FILE" ]; then
    UI_PID=$(cat "$UI_PROXY_PID_FILE")
    if kill -0 "$UI_PID" 2>/dev/null; then
        kill "$UI_PID"
        echo "ui-proxy 已停止 (PID: $UI_PID)"
    fi
    rm -f "$UI_PROXY_PID_FILE"
fi

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if kill -0 "$PID" 2>/dev/null; then
        kill "$PID"
        echo "mihomo 已停止 (PID: $PID)"
    else
        echo "进程不存在"
    fi
    rm -f "$PID_FILE"
else
    echo "mihomo 未运行"
fi
