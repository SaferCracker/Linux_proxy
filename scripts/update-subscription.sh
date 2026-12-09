#!/bin/bash
# 订阅更新脚本 - 支持 v2ray 链接格式转换
# 用法: ./update-subscription.sh <订阅链接>

# 自动检测项目目录
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
CONFIG_DIR="$PROJECT_DIR/config"
SUBSCRIPTION_FILE="$CONFIG_DIR/subscription.txt"
CONFIG_FILE="$CONFIG_DIR/config.yaml"
RAW_FILE="$CONFIG_DIR/subscription_raw.txt"

if [ -z "$1" ]; then
    if [ -f "$SUBSCRIPTION_FILE" ]; then
        SUBSCRIPTION_URL=$(cat "$SUBSCRIPTION_FILE")
    else
        echo "错误: 请提供订阅链接"
        echo "用法: $0 <订阅链接>"
        exit 1
    fi
else
    SUBSCRIPTION_URL="$1"
    echo "$SUBSCRIPTION_URL" > "$SUBSCRIPTION_FILE"
fi

echo "正在更新订阅..."

# 下载订阅配置
if curl -fsSL -A "v2rayN/6.31" "$SUBSCRIPTION_URL" -o "$RAW_FILE"; then
    echo "订阅下载成功，正在转换配置..."

    # 调用 Python 转换脚本
    if "$PROJECT_DIR/scripts/convert-subscription.py" "$RAW_FILE" "$CONFIG_FILE"; then
        echo "订阅更新成功: $CONFIG_FILE"
        echo "更新时间: $(date)"
        exit 0
    else
        echo "错误: 配置转换失败"
        exit 1
    fi
else
    echo "错误: 无法下载订阅"
    exit 1
fi
