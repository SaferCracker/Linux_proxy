#!/bin/bash
# 停止 mihomo 代理服务

# 自动检测项目目录
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PID_FILE="$PROJECT_DIR/mihomo.pid"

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
