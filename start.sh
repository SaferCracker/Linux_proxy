#!/bin/bash
#
# Mihomo 代理快速启动脚本
# 用法: ./start.sh [订阅URL]
#

set -e

# 自动检测项目目录（脚本所在目录即为项目根目录）
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
CONFIG_DIR="$PROJECT_DIR/config"
SUBSCRIPTION_FILE="$CONFIG_DIR/subscription.txt"
CONFIG_FILE="$CONFIG_DIR/config.yaml"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo ""
echo "======================================"
echo "   Mihomo 代理快速启动"
echo "======================================"
echo ""

# 检查 mihomo 是否存在
if [ ! -f "$PROJECT_DIR/bin/mihomo" ]; then
    echo -e "${RED}[错误]${NC} mihomo 不存在，请先运行 update.sh 安装"
    exit 1
fi

# 检查订阅链接
if [ -n "$1" ]; then
    echo -e "${GREEN}[INFO]${NC} 保存订阅链接..."
    echo "$1" > "$SUBSCRIPTION_FILE"
fi

if [ ! -s "$SUBSCRIPTION_FILE" ]; then
    echo -e "${YELLOW}请输入订阅链接:${NC} "
    read -r SUB_URL
    if [ -z "$SUB_URL" ]; then
        echo -e "${RED}[错误]${NC} 订阅链接不能为空"
        exit 1
    fi
    echo "$SUB_URL" > "$SUBSCRIPTION_FILE"
fi

# 获取订阅并生成配置
echo -e "${GREEN}[INFO]${NC} 获取订阅信息..."
SUBSCRIPTION_URL=$(head -n 1 "$SUBSCRIPTION_FILE")

# 尝试使用代理获取（如果代理已运行）
if curl -s -x http://127.0.0.1:7890 --connect-timeout 3 -I "http://www.gstatic.com/generate_204" > /dev/null 2>&1; then
    curl -s -x http://127.0.0.1:7890 -o "$CONFIG_DIR/subscription_raw.txt" "$SUBSCRIPTION_URL"
else
    curl -s -o "$CONFIG_DIR/subscription_raw.txt" "$SUBSCRIPTION_URL"
fi

if [ ! -s "$CONFIG_DIR/subscription_raw.txt" ]; then
    echo -e "${RED}[错误]${NC} 订阅获取失败"
    exit 1
fi

# 转换订阅为配置
echo -e "${GREEN}[INFO]${NC} 生成配置文件..."
python3 "$PROJECT_DIR/scripts/convert-subscription.py" "$CONFIG_DIR/subscription_raw.txt" "$CONFIG_FILE"

# 添加面板配置
sed -i '/^external-controller:/a external-ui: ui\nsecret: "proxy123"' "$CONFIG_FILE" 2>/dev/null || true

# 确保 external-controller 允许外部访问
sed -i 's/external-controller: 127.0.0.1:9090/external-controller: 0.0.0.0:9090/' "$CONFIG_FILE"

# 检查 GeoIP 数据库
if [ ! -f "$CONFIG_DIR/Country.mmdb" ]; then
    echo -e "${YELLOW}[WARN]${NC} GeoIP 数据库不存在，正在下载..."
    curl -L -o "$CONFIG_DIR/Country.mmdb" \
        "https://gh-proxy.com/https://github.com/MetaCubeX/meta-rules-dat/releases/download/latest/geoip.metadb"
fi

# 安装 systemd 服务
if [ ! -f /etc/systemd/system/mihomo.service ]; then
    echo -e "${GREEN}[INFO]${NC} 安装 systemd 服务..."
    cat > /etc/systemd/system/mihomo.service << EOF
[Unit]
Description=Mihomo Proxy Service
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=$PROJECT_DIR/config
ExecStart=$PROJECT_DIR/bin/mihomo -d $PROJECT_DIR/config
ExecReload=/bin/kill -HUP \$MAINPID
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload
    systemctl enable mihomo
fi

# 启动服务
echo -e "${GREEN}[INFO]${NC} 启动代理服务..."
systemctl restart mihomo
sleep 2

# 检查服务状态
if systemctl is-active --quiet mihomo; then
    echo ""
    echo -e "${GREEN}======================================"
    echo "   代理服务已启动"
    echo "======================================${NC}"
    echo ""
    echo "HTTP 代理:  http://127.0.0.1:7890"
    echo "SOCKS 代理: socks5://127.0.0.1:7891"
    echo "管理面板:  http://服务器IP:9090/ui"
    echo "面板密钥:  proxy123"
    echo ""
    echo "管理命令:"
    echo "  python3 $PROJECT_DIR/proxy-cli.py switch   # 交互式切换节点"
    echo "  python3 $PROJECT_DIR/proxy-cli.py status   # 查看状态"
    echo "  python3 $PROJECT_DIR/proxy-cli.py list     # 列出节点"
    echo ""
else
    echo -e "${RED}[错误]${NC} 服务启动失败"
    journalctl -u mihomo -n 20 --no-pager
    exit 1
fi
