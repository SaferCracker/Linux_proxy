#!/bin/sh
set -e

CONFIG_DIR="/app/config"
CONFIG_FILE="$CONFIG_DIR/config.yaml"
SUBSCRIPTION_FILE="$CONFIG_DIR/subscription.txt"
RAW_FILE="$CONFIG_DIR/subscription_raw.txt"
GEOIP_FILE="$CONFIG_DIR/Country.mmdb"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo ""
echo "======================================"
echo "   Mihomo Proxy Docker"
echo "======================================"
echo ""

# 检查订阅链接
if [ -z "$SUBSCRIPTION_URL" ]; then
    echo -e "${RED}[错误]${NC} 请设置环境变量 SUBSCRIPTION_URL"
    echo ""
    echo "使用方法:"
    echo "  docker run -d \\"
    echo "    -e SUBSCRIPTION_URL='https://your-subscription-url' \\"
    echo "    -p 7890:7890 -p 9090:9090 \\"
    echo "    proxy_find"
    echo ""
    echo "或使用 docker-compose:"
    echo "  SUBSCRIPTION_URL='https://your-subscription-url' docker-compose up -d"
    exit 1
fi

# 保存订阅链接
echo "$SUBSCRIPTION_URL" > "$SUBSCRIPTION_FILE"

# 检查 GeoIP 数据库（离线部署时已包含）
if [ ! -f "$GEOIP_FILE" ] || [ ! -s "$GEOIP_FILE" ]; then
    echo -e "${YELLOW}[INFO]${NC} 下载 GeoIP 数据库..."
    curl -fsSL -o "$GEOIP_FILE" \
        "https://gh-proxy.com/https://github.com/MetaCubeX/meta-rules-dat/releases/download/latest/geoip.metadb" \
        || curl -fsSL -o "$GEOIP_FILE" \
        "https://github.com/MetaCubeX/meta-rules-dat/releases/download/latest/geoip.metadb" \
        || echo -e "${YELLOW}[WARN]${NC} GeoIP 下载失败，将使用空文件"
else
    echo -e "${GREEN}[INFO]${NC} GeoIP 数据库已存在，跳过下载"
fi

# 下载订阅
echo -e "${GREEN}[INFO]${NC} 获取订阅信息..."
if ! curl -fsSL -o "$RAW_FILE" "$SUBSCRIPTION_URL"; then
    echo -e "${RED}[错误]${NC} 订阅获取失败"
    exit 1
fi

if [ ! -s "$RAW_FILE" ]; then
    echo -e "${RED}[错误]${NC} 订阅内容为空"
    exit 1
fi

# 转换订阅为配置
echo -e "${GREEN}[INFO]${NC} 生成配置文件..."
python3 /app/scripts/convert-subscription.py "$RAW_FILE" "$CONFIG_FILE"

# 添加面板配置
sed -i '/^external-controller:/a external-ui: ui\nsecret: "'"$SECRET"'"' "$CONFIG_FILE" 2>/dev/null || true

# 确保 external-controller 允许外部访问
sed -i 's/external-controller: 127.0.0.1:9090/external-controller: 0.0.0.0:9090/' "$CONFIG_FILE"

# 启动 mihomo
echo -e "${GREEN}[INFO]${NC} 启动代理服务..."
cd "$CONFIG_DIR"

exec /app/bin/mihomo -d "$CONFIG_DIR"
