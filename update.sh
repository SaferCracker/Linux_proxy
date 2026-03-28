#!/bin/bash
#
# Mihomo 代理更新脚本
# 用法: ./update.sh [mihomo|ui|geoip|all]
#

set -e

# 自动检测项目目录
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
CONFIG_DIR="$PROJECT_DIR/config"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# 获取系统架构
get_arch() {
    local arch=$(uname -m)
    case $arch in
        x86_64)  echo "amd64" ;;
        aarch64) echo "arm64" ;;
        armv7l)  echo "armv7" ;;
        *)       echo "$arch" ;;
    esac
}

# 获取最新版本号
get_latest_version() {
    curl -sL "https://api.github.com/repos/MetaCubeX/mihomo/releases/latest" | \
        grep -o '"tag_name": "[^"]*"' | sed 's/"tag_name": "\(.*\)"/\1/'
}

# 更新 mihomo
update_mihomo() {
    echo -e "${GREEN}[INFO]${NC} 检查 mihomo 更新..."

    local ARCH=$(get_arch)
    local LATEST_VERSION=$(get_latest_version)
    local CURRENT_VERSION=""

    if [ -f "$PROJECT_DIR/bin/mihomo" ]; then
        CURRENT_VERSION=$("$PROJECT_DIR/bin/mihomo" -v 2>/dev/null | grep -oP 'v[\d.]+' | head -1)
    fi

    echo "  当前版本: ${CURRENT_VERSION:-未安装}"
    echo "  最新版本: $LATEST_VERSION"

    if [ "$CURRENT_VERSION" = "$LATEST_VERSION" ]; then
        echo -e "${GREEN}[INFO]${NC} mihomo 已是最新版本"
        return 0
    fi

    echo -e "${YELLOW}[INFO]${NC} 正在下载 mihomo $LATEST_VERSION..."

    local URL="https://gh-proxy.com/https://github.com/MetaCubeX/mihomo/releases/download/${LATEST_VERSION}/mihomo-linux-${ARCH}-${LATEST_VERSION}.gz"

    # 停止服务
    systemctl stop mihomo 2>/dev/null || true

    # 备份旧版本
    [ -f "$PROJECT_DIR/bin/mihomo" ] && mv "$PROJECT_DIR/bin/mihomo" "$PROJECT_DIR/bin/mihomo.bak"

    # 下载新版本
    if curl -L -o /tmp/mihomo.gz "$URL" && [ -f /tmp/mihomo.gz ]; then
        gunzip -f /tmp/mihomo.gz
        chmod +x /tmp/mihomo
        mv /tmp/mihomo "$PROJECT_DIR/bin/mihomo"
        echo -e "${GREEN}[OK]${NC} mihomo 更新完成: $LATEST_VERSION"
    else
        echo -e "${RED}[错误]${NC} mihomo 下载失败"
        [ -f "$PROJECT_DIR/bin/mihomo.bak" ] && mv "$PROJECT_DIR/bin/mihomo.bak" "$PROJECT_DIR/bin/mihomo"
        return 1
    fi
}

# 更新 UI 面板
update_ui() {
    echo -e "${GREEN}[INFO]${NC} 检查管理面板更新..."

    local LATEST_VERSION=$(curl -sL "https://api.github.com/repos/MetaCubeX/metacubexd/releases/latest" | \
        grep -o '"tag_name": "[^"]*"' | sed 's/"tag_name": "\(.*\)"/\1/')

    echo "  最新版本: $LATEST_VERSION"

    local URL="https://gh-proxy.com/https://github.com/MetaCubeX/metacubexd/releases/download/${LATEST_VERSION}/compressed-dist.tgz"

    # 备份旧版本
    [ -d "$CONFIG_DIR/ui" ] && mv "$CONFIG_DIR/ui" "$CONFIG_DIR/ui.bak"

    # 下载新版本
    mkdir -p "$CONFIG_DIR/ui"
    if curl -L -o /tmp/ui.tgz "$URL" && [ -f /tmp/ui.tgz ]; then
        tar -xzf /tmp/ui.tgz -C "$CONFIG_DIR/ui"
        rm /tmp/ui.tgz
        echo -e "${GREEN}[OK]${NC} 管理面板更新完成: $LATEST_VERSION"
    else
        echo -e "${RED}[错误]${NC} 管理面板下载失败"
        [ -d "$CONFIG_DIR/ui.bak" ] && mv "$CONFIG_DIR/ui.bak" "$CONFIG_DIR/ui"
        return 1
    fi
}

# 更新 GeoIP 数据库
update_geoip() {
    echo -e "${GREEN}[INFO]${NC} 更新 GeoIP 数据库..."

    local URL="https://gh-proxy.com/https://github.com/MetaCubeX/meta-rules-dat/releases/download/latest/geoip.metadb"

    if curl -L -o "$CONFIG_DIR/Country.mmdb" "$URL"; then
        echo -e "${GREEN}[OK]${NC} GeoIP 数据库更新完成"
    else
        echo -e "${RED}[错误]${NC} GeoIP 数据库下载失败"
        return 1
    fi
}

# 显示帮助
show_help() {
    echo "用法: $0 [命令]"
    echo ""
    echo "命令:"
    echo "  mihomo  更新 mihomo 核心程序"
    echo "  ui      更新管理面板"
    echo "  geoip   更新 GeoIP 数据库"
    echo "  all     更新全部（默认）"
    echo ""
}

# 主函数
main() {
    echo ""
    echo "======================================"
    echo "   Mihomo 代理更新工具"
    echo "======================================"
    echo ""

    local CMD="${1:-all}"

    case "$CMD" in
        mihomo)
            update_mihomo
            ;;
        ui)
            update_ui
            ;;
        geoip)
            update_geoip
            ;;
        all)
            update_mihomo
            update_ui
            update_geoip
            ;;
        -h|--help|help)
            show_help
            exit 0
            ;;
        *)
            echo -e "${RED}[错误]${NC} 未知命令: $CMD"
            show_help
            exit 1
            ;;
    esac

    # 重启服务
    if systemctl is-enabled --quiet mihomo 2>/dev/null; then
        echo ""
        echo -e "${GREEN}[INFO]${NC} 重启服务..."
        systemctl restart mihomo
        sleep 1
        if systemctl is-active --quiet mihomo; then
            echo -e "${GREEN}[OK]${NC} 服务已重启"
        else
            echo -e "${RED}[错误]${NC} 服务重启失败"
        fi
    fi

    echo ""
    echo "更新完成!"
}

main "$@"
