#!/bin/bash
# 检查 mihomo 状态

# 自动检测项目目录
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PID_FILE="$PROJECT_DIR/mihomo.pid"

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if kill -0 "$PID" 2>/dev/null; then
        echo "mihomo 运行中 (PID: $PID)"

        # 检查代理端口
        if nc -z 127.0.0.1 7890 2>/dev/null; then
            echo "HTTP 代理端口 7890: 正常"
        else
            echo "HTTP 代理端口 7890: 未监听"
        fi

        if nc -z 127.0.0.1 7891 2>/dev/null; then
            echo "SOCKS 代理端口 7891: 正常"
        else
            echo "SOCKS 代理端口 7891: 未监听"
        fi

        # 测试代理连接
        if curl -x http://127.0.0.1:7890 -s --connect-timeout 5 https://www.google.com > /dev/null 2>&1; then
            echo "代理连接测试: 成功"
        else
            echo "代理连接测试: 失败"
        fi
    else
        echo "mihomo 未运行 (进程不存在)"
    fi
else
    echo "mihomo 未运行"
fi
