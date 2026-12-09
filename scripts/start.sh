#!/bin/bash
# 启动 mihomo 代理服务

# 自动检测项目目录
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BIN_DIR="$PROJECT_DIR/bin"
CONFIG_DIR="$PROJECT_DIR/config"
CONFIG_FILE="$CONFIG_DIR/config.yaml"
PID_FILE="$PROJECT_DIR/mihomo.pid"
LOG_FILE="$PROJECT_DIR/mihomo.log"
UI_PROXY_PID_FILE="$PROJECT_DIR/ui-proxy.pid"
UI_PROXY_LOG_FILE="$PROJECT_DIR/ui-proxy.log"

# 检查配置文件
if [ ! -f "$CONFIG_FILE" ]; then
    echo "错误: 配置文件不存在"
    echo "请先运行: ./scripts/update-subscription.sh <订阅链接>"
    exit 1
fi

# 停止已运行的实例
if [ -f "$PID_FILE" ]; then
    OLD_PID=$(cat "$PID_FILE")
    if kill -0 "$OLD_PID" 2>/dev/null; then
        echo "停止旧进程 (PID: $OLD_PID)..."
        kill "$OLD_PID"
        sleep 1
    fi
    rm -f "$PID_FILE"
fi

# 停止已运行的 UI 反代实例
if [ -f "$UI_PROXY_PID_FILE" ]; then
    OLD_UI_PID=$(cat "$UI_PROXY_PID_FILE")
    if kill -0 "$OLD_UI_PID" 2>/dev/null; then
        kill "$OLD_UI_PID"
        sleep 1
    fi
    rm -f "$UI_PROXY_PID_FILE"
fi

# 启动 mihomo
echo "启动 mihomo..."
cd "$CONFIG_DIR"
nohup "$BIN_DIR/mihomo" -d "$CONFIG_DIR" > "$LOG_FILE" 2>&1 &
echo $! > "$PID_FILE"

# 启动 9090 UI 反向代理与订阅更新服务
if [ -f "$PROJECT_DIR/scripts/ui-proxy.py" ]; then
    nohup python3 "$PROJECT_DIR/scripts/ui-proxy.py" > "$UI_PROXY_LOG_FILE" 2>&1 &
    echo $! > "$UI_PROXY_PID_FILE"
fi

sleep 2

if kill -0 $(cat "$PID_FILE") 2>/dev/null; then
    echo "mihomo 已启动 (PID: $(cat $PID_FILE))"
    echo "日志文件: $LOG_FILE"
    echo ""
    echo "代理地址:"
    echo "  HTTP:  http://127.0.0.1:7890"
    echo "  SOCKS: socks5://127.0.0.1:7891"
    echo ""
    echo "设置环境变量:"
    echo "  export http_proxy=http://127.0.0.1:7890"
    echo "  export https_proxy=http://127.0.0.1:7890"
    echo "  export all_proxy=socks5://127.0.0.1:7891"
else
    echo "启动失败，请检查日志: $LOG_FILE"
    exit 1
fi
