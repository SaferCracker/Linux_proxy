#!/bin/bash
#
# Mihomo 代理服务一键安装脚本
# 支持: Debian/Ubuntu/CentOS/Arch Linux
# 架构: x86_64 (amd64), aarch64 (arm64)
#
# 特性: 自动检测已存在的文件，跳过下载步骤
#

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 项目目录
PROJECT_DIR="/root/proxy_find"
BIN_DIR="$PROJECT_DIR/bin"
CONFIG_DIR="$PROJECT_DIR/config"
SCRIPTS_DIR="$PROJECT_DIR/scripts"

# 打印函数
info() { echo -e "${GREEN}[INFO]${NC} $1"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }
skip() { echo -e "${BLUE}[SKIP]${NC} $1"; }

# 检测系统架构
get_arch() {
    local arch=$(uname -m)
    case $arch in
        x86_64|amd64)
            echo "amd64"
            ;;
        aarch64|arm64)
            echo "arm64"
            ;;
        *)
            error "不支持的架构: $arch"
            ;;
    esac
}

# 检测系统类型
get_os() {
    if [ -f /etc/debian_version ]; then
        echo "debian"
    elif [ -f /etc/redhat-release ]; then
        echo "centos"
    elif [ -f /etc/arch-release ]; then
        echo "arch"
    else
        echo "unknown"
    fi
}

# 安装依赖
install_deps() {
    local os=$(get_os)
    info "安装依赖..."

    case $os in
        debian)
            apt-get update -qq
            apt-get install -y -qq curl wget ca-certificates >/dev/null
            ;;
        centos)
            yum install -y -q curl wget ca-certificates >/dev/null 2>&1 || \
            dnf install -y -q curl wget ca-certificates >/dev/null 2>&1
            ;;
        arch)
            pacman -Sy --noconfirm curl wget ca-certificates >/dev/null
            ;;
        *)
            warn "未知系统，跳过依赖安装"
            ;;
    esac
}

# 检查 mihomo 是否已存在且有效
check_mihomo_exists() {
    local mihomo_file="$BIN_DIR/mihomo"

    if [ -f "$mihomo_file" ]; then
        if [ -x "$mihomo_file" ]; then
            # 尝试执行版本检查
            if "$mihomo_file" -v &>/dev/null; then
                return 0
            fi
        fi
    fi
    return 1
}

# 检查 GeoIP 数据库是否已存在且有效
check_mmdb_exists() {
    local mmdb_file="$CONFIG_DIR/Country.mmdb"

    if [ -f "$mmdb_file" ]; then
        local size=$(stat -c%s "$mmdb_file" 2>/dev/null || stat -f%z "$mmdb_file" 2>/dev/null)
        # 文件大小应大于 1MB
        if [ -n "$size" ] && [ "$size" -gt 1048576 ]; then
            return 0
        fi
    fi
    return 1
}

# 下载文件（带进度显示）
download_with_progress() {
    local url="$1"
    local output="$2"
    local description="$3"

    echo -e "${GREEN}[INFO]${NC} 下载: $description"
    echo -e "       URL: $url"

    # 使用 wget 显示进度条
    if wget --progress=bar:force -O "$output" "$url" 2>&1; then
        echo ""
        return 0
    else
        echo ""
        return 1
    fi
}

# 获取最新版本号
get_latest_version() {
    echo -e "${GREEN}[INFO]${NC} 获取最新版本信息..."

    local version
    version=$(curl -s --connect-timeout 10 https://api.github.com/repos/MetaCubeX/mihomo/releases/latest | \
        grep '"tag_name"' | sed -E 's/.*"([^"]+)".*/\1/')

    if [ -z "$version" ]; then
        echo -e "${YELLOW}[WARN]${NC} 无法获取最新版本，使用默认版本 v1.19.0"
        echo "v1.19.0"
    else
        echo "$version"
    fi
}

# 下载或检查 mihomo
setup_mihomo() {
    local arch=$(get_arch)

    mkdir -p "$BIN_DIR"

    echo ""
    echo -e "${GREEN}[STEP]${NC} 检查 mihomo"

    # 检查是否已存在
    if check_mihomo_exists; then
        local current_version
        current_version=$("$BIN_DIR/mihomo" -v 2>&1 | head -1 || echo "未知版本")
        skip "mihomo 已存在: $current_version"
        info "文件位置: $BIN_DIR/mihomo"
        return 0
    fi

    # 需要下载
    local version=$(get_latest_version)
    local filename="mihomo-linux-${arch}-${version}.gz"
    local download_url="https://github.com/MetaCubeX/mihomo/releases/download/${version}/${filename}"

    echo -e "${GREEN}[INFO]${NC} 需要下载 mihomo ${version} (${arch})"

    # 尝试下载，带重试
    local retry=0
    local max_retry=3

    while [ $retry -lt $max_retry ]; do
        if download_with_progress "$download_url" "/tmp/mihomo.gz" "mihomo 核心程序"; then
            # 验证文件
            if [ -f "/tmp/mihomo.gz" ] && [ -s "/tmp/mihomo.gz" ]; then
                # 解压
                echo -e "${GREEN}[INFO]${NC} 解压文件..."
                gunzip -f /tmp/mihomo.gz
                chmod +x /tmp/mihomo
                mv /tmp/mihomo "$BIN_DIR/mihomo"

                info "mihomo 安装完成: $BIN_DIR/mihomo"
                "$BIN_DIR/mihomo" -v
                return 0
            fi
        fi

        retry=$((retry + 1))
        if [ $retry -lt $max_retry ]; then
            echo -e "${YELLOW}[WARN]${NC} 下载失败，正在重试 ($retry/$max_retry)..."
            sleep 2
        fi
    done

    warn "mihomo 下载失败，请手动下载后重新运行此脚本"
    echo ""
    echo "手动下载方法:"
    echo "  1. 访问 https://github.com/MetaCubeX/mihomo/releases/latest"
    echo "  2. 下载对应架构的文件: mihomo-linux-${arch}-${version}.gz"
    echo "  3. 解压: gunzip mihomo-linux-${arch}-${version}.gz"
    echo "  4. 安装: chmod +x mihomo-linux-${arch}-${version} && mv mihomo-linux-${arch}-${version} $BIN_DIR/mihomo"
    echo "  5. 重新运行: bash $0"
    echo ""

    # 不退出，允许用户手动补齐后继续
    return 1
}

# 下载或检查 GeoIP 数据库
setup_mmdb() {
    mkdir -p "$CONFIG_DIR"

    echo ""
    echo -e "${GREEN}[STEP]${NC} 检查 GeoIP 数据库"

    # 检查是否已存在
    if check_mmdb_exists; then
        local size=$(du -h "$CONFIG_DIR/Country.mmdb" | cut -f1)
        skip "GeoIP 数据库已存在 (${size})"
        info "文件位置: $CONFIG_DIR/Country.mmdb"
        return 0
    fi

    # 需要下载
    local mmdb_url="https://github.com/MetaCubeX/meta-rules-dat/releases/download/latest/geoip.metadb"
    local mmdb_file="$CONFIG_DIR/Country.mmdb"

    echo -e "${GREEN}[INFO]${NC} 需要下载 GeoIP 数据库"

    if download_with_progress "$mmdb_url" "$mmdb_file" "GeoIP 数据库 (~9MB)"; then
        info "GeoIP 数据库下载完成"
        return 0
    else
        warn "GeoIP 数据库下载失败，请手动下载:"
        echo "  URL: $mmdb_url"
        echo "  保存到: $mmdb_file"
        echo "  下载后重新运行: bash $0"
        return 1
    fi
}

# 创建目录结构
create_dirs() {
    info "创建目录结构..."
    mkdir -p "$BIN_DIR"
    mkdir -p "$CONFIG_DIR"
    mkdir -p "$SCRIPTS_DIR"
}

# 创建默认配置文件
create_config() {
    info "创建配置文件..."

    # 订阅链接文件
    if [ ! -f "$CONFIG_DIR/subscription.txt" ]; then
        touch "$CONFIG_DIR/subscription.txt"
    fi

    # 默认配置（仅在文件不存在时创建）
    if [ ! -f "$CONFIG_DIR/config.yaml" ]; then
        cat > "$CONFIG_DIR/config.yaml" << 'EOF'
# Mihomo 配置文件
# 请先运行 update-subscription.sh 更新订阅

# 基础设置
mixed-port: 7890
socks-port: 7891
port: 7892
allow-lan: true
bind-address: '*'
mode: rule
log-level: info
ipv6: false
external-controller: 127.0.0.1:9090

# DNS 设置
dns:
  enable: true
  ipv6: false
  enhanced-mode: fake-ip
  fake-ip-range: 198.18.0.1/16
  fake-ip-filter:
    - '*.lan'
    - localhost.ptlogin2.qq.com
  nameserver:
    - 223.5.5.5
    - 119.29.29.29
  fallback:
    - 8.8.8.8
    - 1.1.1.1
  fallback-filter:
    geoip: true
    geoip-code: CN

# 代理列表 (由订阅更新脚本自动生成)
proxies: []

# 代理组
proxy-groups:
  - name: 🚀 节点选择
    type: select
    proxies:
      - ♻️ 自动选择
      - 🔰 故障转移
      - DIRECT

  - name: ♻️ 自动选择
    type: url-test
    proxies: []
    url: http://www.gstatic.com/generate_204
    interval: 300

  - name: 🔰 故障转移
    type: fallback
    proxies: []
    url: http://www.gstatic.com/generate_204
    interval: 300

# 分流规则
rules:
  - GEOIP,CN,🚀 节点选择
  - MATCH,🚀 节点选择
EOF
    else
        skip "配置文件已存在: $CONFIG_DIR/config.yaml"
    fi
}

# 创建订阅更新脚本
create_update_script() {
    if [ -f "$SCRIPTS_DIR/update-subscription.sh" ]; then
        skip "订阅更新脚本已存在"
        return
    fi

    info "创建订阅更新脚本..."

    cat > "$SCRIPTS_DIR/update-subscription.sh" << 'SCRIPT'
#!/bin/bash
#
# 订阅更新脚本
#

set -e

PROJECT_DIR="/root/proxy_find"
CONFIG_DIR="$PROJECT_DIR/config"
SUBSCRIPTION_FILE="$CONFIG_DIR/subscription.txt"
RAW_FILE="$CONFIG_DIR/subscription_raw.txt"
CONFIG_FILE="$CONFIG_DIR/config.yaml"
CONVERT_SCRIPT="$PROJECT_DIR/scripts/convert-subscription.py"

# 检查订阅链接
if [ ! -s "$SUBSCRIPTION_FILE" ]; then
    echo "错误: 请先在 $SUBSCRIPTION_FILE 中添加订阅链接"
    exit 1
fi

SUBSCRIPTION_URL=$(head -n 1 "$SUBSCRIPTION_FILE")

# 如果命令行提供了 URL，使用命令行的
if [ -n "$1" ]; then
    SUBSCRIPTION_URL="$1"
    echo "$SUBSCRIPTION_URL" > "$SUBSCRIPTION_FILE"
fi

echo "正在获取订阅..."

# 使用代理获取订阅（如果服务已运行）
if curl -s -x http://127.0.0.1:7890 --connect-timeout 5 -I "http://www.gstatic.com/generate_204" > /dev/null 2>&1; then
    curl -s -x http://127.0.0.1:7890 -o "$RAW_FILE" "$SUBSCRIPTION_URL"
else
    curl -s -o "$RAW_FILE" "$SUBSCRIPTION_URL"
fi

# 检查是否获取成功
if [ ! -s "$RAW_FILE" ]; then
    echo "错误: 订阅获取失败"
    exit 1
fi

echo "正在转换配置..."

# 转换订阅
python3 "$CONVERT_SCRIPT" "$RAW_FILE" "$CONFIG_FILE"

echo "订阅更新完成"
SCRIPT

    chmod +x "$SCRIPTS_DIR/update-subscription.sh"
}

# 创建订阅转换脚本
create_convert_script() {
    if [ -f "$SCRIPTS_DIR/convert-subscription.py" ]; then
        skip "订阅转换脚本已存在"
        return
    fi

    info "创建订阅转换脚本..."

    cat > "$SCRIPTS_DIR/convert-subscription.py" << 'PYTHON'
#!/usr/bin/env python3
"""
订阅格式转换脚本
将 base64 编码的订阅转换为 mihomo 配置文件
"""

import base64
import json
import os
import re
import sys
from datetime import datetime
from urllib.parse import parse_qs, urlparse

def decode_subscription(raw_file):
    """解码订阅文件"""
    with open(raw_file, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read().strip()

    # 尝试 base64 解码
    try:
        # 移除可能的空白字符
        content = content.replace('\n', '').replace('\r', '')
        decoded = base64.b64decode(content).decode('utf-8')
        return decoded.split('\n')
    except:
        # 可能已经是解码后的内容
        return content.split('\n')

def parse_vmess(link):
    """解析 vmess 链接"""
    if not link.startswith('vmess://'):
        return None

    try:
        decoded = base64.b64decode(link[8:]).decode('utf-8')
        data = json.loads(decoded)

        proxy = {
            'name': data.get('ps', 'vmess'),
            'type': 'vmess',
            'server': data.get('add'),
            'port': int(data.get('port', 443)),
            'uuid': data.get('id'),
            'alterId': int(data.get('aid', 0)),
            'cipher': data.get('scy', 'auto'),
            'udp': True
        }

        net = data.get('net', 'tcp')
        if net == 'ws':
            proxy['network'] = 'ws'
            proxy['ws-opts'] = {
                'path': data.get('path', '/'),
                'headers': {'Host': data.get('host', proxy['server'])}
            }
        elif net == 'grpc':
            proxy['network'] = 'grpc'
            proxy['grpc-opts'] = {
                'grpc-service-name': data.get('path', '')
            }

        tls = data.get('tls', '')
        if tls == 'tls':
            proxy['tls'] = True
            if data.get('sni'):
                proxy['servername'] = data['sni']

        return proxy
    except Exception as e:
        return None

def parse_vless(link):
    """解析 vless 链接"""
    if not link.startswith('vless://'):
        return None

    try:
        # vless://uuid@server:port?params#name
        parsed = urlparse(link)
        params = parse_qs(parsed.query)

        proxy = {
            'name': parsed.fragment or 'vless',
            'type': 'vless',
            'server': parsed.hostname,
            'port': parsed.port,
            'uuid': parsed.username,
            'udp': True
        }

        # 处理传输层
        net = params.get('type', ['tcp'])[0]
        if net == 'ws':
            proxy['network'] = 'ws'
            proxy['ws-opts'] = {
                'path': params.get('path', ['/'])[0],
                'headers': {'Host': params.get('host', [proxy['server']])[0]}
            }
        elif net == 'grpc':
            proxy['network'] = 'grpc'
            proxy['grpc-opts'] = {
                'grpc-service-name': params.get('serviceName', [''])[0]
            }

        # TLS
        if params.get('security', [''])[0] == 'tls':
            proxy['tls'] = True
            if params.get('sni'):
                proxy['servername'] = params['sni'][0]

        # Reality
        if params.get('security', [''])[0] == 'reality':
            proxy['tls'] = True
            proxy['reality-opts'] = {
                'public-key': params.get('pbk', [''])[0],
                'short-id': params.get('sid', [''])[0]
            }
            if params.get('sni'):
                proxy['servername'] = params['sni'][0]
            proxy['client-fingerprint'] = params.get('fp', ['chrome'])[0]

        # flow
        if params.get('flow'):
            proxy['flow'] = params['flow'][0]

        return proxy
    except Exception as e:
        return None

def parse_trojan(link):
    """解析 trojan 链接"""
    if not link.startswith('trojan://'):
        return None

    try:
        parsed = urlparse(link)
        params = parse_qs(parsed.query)

        proxy = {
            'name': parsed.fragment or 'trojan',
            'type': 'trojan',
            'server': parsed.hostname,
            'port': parsed.port,
            'password': parsed.username,
            'udp': True,
            'tls': True
        }

        if params.get('sni'):
            proxy['sni'] = params['sni'][0]

        net = params.get('type', ['tcp'])[0]
        if net == 'ws':
            proxy['network'] = 'ws'
            proxy['ws-opts'] = {
                'path': params.get('path', ['/'])[0]
            }

        return proxy
    except Exception as e:
        return None

def parse_ss(link):
    """解析 shadowsocks 链接"""
    if not link.startswith('ss://'):
        return None

    try:
        # ss://base64(method:password)@server:port#name
        # 或 ss://base64(method:password@server:port)#name
        parsed = urlparse(link)

        name = parsed.fragment or 'ss'

        if parsed.username:
            # 格式: ss://base64(method:password)@server:port#name
            decoded = base64.urlsafe_b64decode(parsed.username + '==').decode('utf-8')
            if ':' in decoded:
                method, password = decoded.split(':', 1)
            else:
                return None
            server = parsed.hostname
            port = parsed.port
        else:
            # 格式: ss://base64(method:password@server:port)#name
            decoded = base64.urlsafe_b64decode(link[5:].split('#')[0] + '==').decode('utf-8')
            match = re.match(r'(.+):(.+)@(.+):(\d+)', decoded)
            if not match:
                return None
            method, password, server, port = match.groups()

        return {
            'name': name,
            'type': 'ss',
            'server': server,
            'port': int(port),
            'cipher': method,
            'password': password,
            'udp': True
        }
    except Exception as e:
        return None

def parse_hysteria2(link):
    """解析 hysteria2 链接"""
    if not link.startswith('hysteria2://') and not link.startswith('hy2://'):
        return None

    try:
        parsed = urlparse(link)
        params = parse_qs(parsed.query)

        proxy = {
            'name': parsed.fragment or 'hysteria2',
            'type': 'hysteria2',
            'server': parsed.hostname,
            'port': parsed.port,
            'password': parsed.username,
            'udp': True
        }

        if params.get('sni'):
            proxy['sni'] = params['sni'][0]

        return proxy
    except Exception as e:
        return None

def parse_link(link):
    """解析代理链接"""
    link = link.strip()
    if not link:
        return None

    parsers = [
        parse_vmess,
        parse_vless,
        parse_trojan,
        parse_ss,
        parse_hysteria2
    ]

    for parser in parsers:
        proxy = parser(link)
        if proxy:
            return proxy

    return None

def generate_config(proxies, template_file=None):
    """生成 mihomo 配置"""
    # 过滤无效节点
    valid_proxies = [p for p in proxies if p and isinstance(p, dict)]

    # 过滤流量信息节点
    real_proxies = []
    for p in valid_proxies:
        name = p.get('name', '')
        if name.startswith('剩余流量') or name.startswith('套餐到期'):
            continue
        real_proxies.append(p)

    # 生成 YAML 格式的代理列表
    proxy_yaml = 'proxies:\n'
    for p in real_proxies:
        proxy_yaml += f"  - {json.dumps(p, ensure_ascii=False)}\n"

    # 代理组中的节点名称列表
    proxy_names = [p['name'] for p in real_proxies]

    # 生成配置
    config = f'''# Mihomo 配置文件
# 生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
# 代理数量: {len(real_proxies)}

# 基础设置
mixed-port: 7890
socks-port: 7891
port: 7892
allow-lan: true
bind-address: '*'
mode: rule
log-level: info
ipv6: false
external-controller: 127.0.0.1:9090

# DNS 设置
dns:
  enable: true
  ipv6: false
  enhanced-mode: fake-ip
  fake-ip-range: 198.18.0.1/16
  fake-ip-filter:
    - '*.lan'
    - localhost.ptlogin2.qq.com
  nameserver:
    - 223.5.5.5
    - 119.29.29.29
  fallback:
    - 8.8.8.8
    - 1.1.1.1
  fallback-filter:
    geoip: true
    geoip-code: CN

# 代理列表
{proxy_yaml}
# 代理组
proxy-groups:
  - name: 🚀 节点选择
    type: select
    proxies:
      - ♻️ 自动选择
      - 🔰 故障转移
      - DIRECT

  - name: ♻️ 自动选择
    type: url-test
    proxies:
{chr(10).join([f"      - {name}" for name in proxy_names])}
    url: http://www.gstatic.com/generate_204
    interval: 300

  - name: 🔰 故障转移
    type: fallback
    proxies:
{chr(10).join([f"      - {name}" for name in proxy_names])}
    url: http://www.gstatic.com/generate_204
    interval: 300

# 分流规则
rules:
  - GEOIP,CN,🚀 节点选择
  - MATCH,🚀 节点选择
'''
    return config

def main():
    if len(sys.argv) < 3:
        print("用法: convert-subscription.py <raw_file> <output_file>")
        sys.exit(1)

    raw_file = sys.argv[1]
    output_file = sys.argv[2]

    # 解码订阅
    lines = decode_subscription(raw_file)

    # 解析代理
    proxies = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        proxy = parse_link(line)
        if proxy:
            proxies.append(proxy)

    if not proxies:
        print("错误: 未找到有效的代理节点")
        sys.exit(1)

    print(f"解析到 {len(proxies)} 个节点")

    # 生成配置
    config = generate_config(proxies)

    # 写入文件
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(config)

    print(f"配置已保存到: {output_file}")

if __name__ == '__main__':
    main()
PYTHON

    chmod +x "$SCRIPTS_DIR/convert-subscription.py"
}

# 创建服务管理脚本
create_service_scripts() {
    info "创建服务管理脚本..."

    # 启动脚本
    if [ ! -f "$SCRIPTS_DIR/start.sh" ]; then
        cat > "$SCRIPTS_DIR/start.sh" << 'SCRIPT'
#!/bin/bash
PROJECT_DIR="/root/proxy_find"
PID_FILE="$PROJECT_DIR/mihomo.pid"
LOG_FILE="$PROJECT_DIR/mihomo.log"

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if kill -0 "$PID" 2>/dev/null; then
        echo "mihomo 已在运行 (PID: $PID)"
        exit 0
    fi
fi

cd "$PROJECT_DIR"
nohup "$PROJECT_DIR/bin/mihomo" -d "$PROJECT_DIR/config" > "$LOG_FILE" 2>&1 &
echo $! > "$PID_FILE"
echo "mihomo 已启动 (PID: $(cat $PID_FILE))"
SCRIPT
        chmod +x "$SCRIPTS_DIR/start.sh"
    fi

    # 停止脚本
    if [ ! -f "$SCRIPTS_DIR/stop.sh" ]; then
        cat > "$SCRIPTS_DIR/stop.sh" << 'SCRIPT'
#!/bin/bash
PROJECT_DIR="/root/proxy_find"
PID_FILE="$PROJECT_DIR/mihomo.pid"

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if kill -0 "$PID" 2>/dev/null; then
        kill "$PID"
        rm -f "$PID_FILE"
        echo "mihomo 已停止"
    else
        echo "mihomo 未运行"
        rm -f "$PID_FILE"
    fi
else
    echo "PID 文件不存在"
fi
SCRIPT
        chmod +x "$SCRIPTS_DIR/stop.sh"
    fi

    # 状态脚本
    if [ ! -f "$SCRIPTS_DIR/status.sh" ]; then
        cat > "$SCRIPTS_DIR/status.sh" << 'SCRIPT'
#!/bin/bash
PROJECT_DIR="/root/proxy_find"
PID_FILE="$PROJECT_DIR/mihomo.pid"

echo "=== mihomo 状态 ==="

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if kill -0 "$PID" 2>/dev/null; then
        echo "进程状态: 运行中 (PID: $PID)"
    else
        echo "进程状态: 未运行 (PID 文件存在但进程不存在)"
    fi
else
    echo "进程状态: 未运行"
fi

echo ""
echo "=== 端口监听 ==="
netstat -tlnp 2>/dev/null | grep -E "7890|7891|9090" || echo "无监听端口"

echo ""
echo "=== 连接测试 ==="
if curl -s -x http://127.0.0.1:7890 --connect-timeout 5 -I "http://www.gstatic.com/generate_204" > /dev/null 2>&1; then
    echo "代理连接: 正常"
else
    echo "代理连接: 异常"
fi
SCRIPT
        chmod +x "$SCRIPTS_DIR/status.sh"
    fi
}

# 创建 systemd 服务
create_systemd_service() {
    info "创建 systemd 服务..."

    cat > "$SCRIPTS_DIR/mihomo.service" << 'SERVICE'
[Unit]
Description=Mihomo Proxy Service
After=network.target

[Service]
Type=simple
User=root
ExecStart=/root/proxy_find/bin/mihomo -d /root/proxy_find/config
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target
SERVICE

    # 安装服务
    cp "$SCRIPTS_DIR/mihomo.service" /etc/systemd/system/
    systemctl daemon-reload
    systemctl enable mihomo

    info "systemd 服务已创建并启用"
}

# 创建 proxy-cli 工具
create_proxy_cli() {
    if [ -f "$PROJECT_DIR/proxy-cli.py" ]; then
        skip "proxy-cli 工具已存在"
        return
    fi

    info "创建 proxy-cli 工具..."

    # 从仓库复制或创建
    if [ -f "$(dirname "$0")/../proxy-cli.py" ]; then
        cp "$(dirname "$0")/../proxy-cli.py" "$PROJECT_DIR/proxy-cli.py"
    else
        # 创建简化版本
        cat > "$PROJECT_DIR/proxy-cli.py" << 'PROXYCLI'
#!/usr/bin/env python3
"""Mihomo 代理节点管理工具"""

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

API_URL = "http://127.0.0.1:9090"
MAIN_SELECTOR = "🚀 节点选择"
AUTO_SELECTOR = "♻️ 自动选择"
DELAY_TIMEOUT = 5000
DELAY_URL = "http://www.gstatic.com/generate_204"
PROJECT_DIR = "/root/proxy_find"

def api_request(path, method="GET", data=None):
    url = f"{API_URL}{path}"
    headers = {"Content-Type": "application/json"}
    try:
        if data:
            data = json.dumps(data).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=10) as response:
            if response.status == 204:
                return {}
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError:
        return {"error": "无法连接到 mihomo API"}
    except Exception as e:
        return {"error": str(e)}

def get_proxy_nodes():
    result = api_request("/proxies")
    if "error" in result:
        return result
    proxies = result.get("proxies", {})
    auto_group = proxies.get(AUTO_SELECTOR, {})
    all_nodes = auto_group.get("all", [])
    nodes = []
    for name in all_nodes:
        if name in ["DIRECT", "REJECT"]:
            continue
        if name.startswith("剩余流量") or name.startswith("套餐到期"):
            continue
        if name in proxies and proxies[name].get("type") in ["Selector", "URLTest", "Fallback"]:
            continue
        nodes.append(name)
    return nodes

def get_current_proxy():
    proxies = api_request("/proxies")
    if "error" in proxies:
        return "未知"
    selector = proxies.get("proxies", {}).get(MAIN_SELECTOR, {})
    main_now = selector.get("now", "未知")
    if main_now == AUTO_SELECTOR:
        auto_group = proxies.get("proxies", {}).get(AUTO_SELECTOR, {})
        return auto_group.get("now", "未知")
    return main_now

def test_delay(proxy_name):
    encoded_name = urllib.parse.quote(proxy_name, safe="")
    path = f"/proxies/{encoded_name}/delay?timeout={DELAY_TIMEOUT}&url={DELAY_URL}"
    result = api_request(path)
    return result.get("delay")

def test_all_delays(nodes):
    delays = {}
    def test_node(name):
        return name, test_delay(name)
    with ThreadPoolExecutor(max_workers=20) as executor:
        futures = {executor.submit(test_node, name): name for name in nodes}
        for future in as_completed(futures):
            name, delay = future.result()
            delays[name] = delay
    return delays

def select_proxy(proxy_name):
    encoded_selector = urllib.parse.quote(AUTO_SELECTOR, safe="")
    result = api_request(f"/proxies/{encoded_selector}", "PUT", {"name": proxy_name})
    if "error" in result:
        return False, result["error"]
    encoded_main = urllib.parse.quote(MAIN_SELECTOR, safe="")
    api_request(f"/proxies/{encoded_main}", "PUT", {"name": AUTO_SELECTOR})
    return True, None

def cmd_list(args):
    nodes = get_proxy_nodes()
    if isinstance(nodes, dict) and "error" in nodes:
        print(f"错误: {nodes['error']}")
        return 1
    if not nodes:
        print("未找到任何节点")
        return 1
    current = get_current_proxy()
    print(f"正在测速 ({len(nodes)} 个节点)...")
    delays = test_all_delays(nodes)
    sorted_nodes = sorted(nodes, key=lambda x: (delays.get(x) is None, delays.get(x) or 99999))
    print("━" * 60)
    for i, name in enumerate(sorted_nodes, 1):
        delay = delays.get(name)
        delay_str = f"{delay}ms" if delay else "timeout"
        mark = " ←" if name == current else ""
        print(f"[{i:2d}] {delay_str:10s} {name}{mark}")
    print("━" * 60)
    available = sum(1 for d in delays.values() if d is not None)
    print(f"当前: {current} | 可用: {available}/{len(nodes)}")
    return 0

def cmd_select(args):
    nodes = get_proxy_nodes()
    if isinstance(nodes, dict) and "error" in nodes:
        print(f"错误: {nodes['error']}")
        return 1
    try:
        index = int(args.index)
        if index < 1 or index > len(nodes):
            print(f"错误: 序号必须在 1-{len(nodes)} 之间")
            return 1
    except ValueError:
        print("错误: 请输入有效的数字")
        return 1
    proxy_name = nodes[index - 1]
    success, error = select_proxy(proxy_name)
    if success:
        print(f"✓ 已切换到: {proxy_name}")
        return 0
    else:
        print(f"✗ 切换失败: {error}")
        return 1

def cmd_auto(args):
    nodes = get_proxy_nodes()
    if isinstance(nodes, dict) and "error" in nodes:
        print(f"错误: {nodes['error']}")
        return 1
    print("正在测速并选择最快节点...")
    delays = test_all_delays(nodes)
    fastest = min(
        ((name, delay) for name, delay in delays.items() if delay is not None),
        key=lambda x: x[1],
        default=(None, None)
    )
    if not fastest[0]:
        print("✗ 没有可用节点")
        return 1
    success, _ = select_proxy(fastest[0])
    if success:
        print(f"✓ 已选择最快节点: {fastest[0]} ({fastest[1]}ms)")
        return 0
    return 1

def cmd_status(args):
    try:
        result = subprocess.run(["systemctl", "is-active", "mihomo"], capture_output=True, text=True)
        running = result.returncode == 0
    except:
        running = False
    current = get_current_proxy()
    print("━" * 60)
    print(f"服务状态: {'运行中' if running else '未运行'}")
    print(f"当前节点: {current}")
    print(f"HTTP 代理: http://127.0.0.1:7890")
    print(f"SOCKS 代理: socks5://127.0.0.1:7891")
    print("━" * 60)
    return 0

def cmd_toggle(args):
    proxies = api_request("/proxies")
    if "error" in proxies:
        print(f"错误: {proxies['error']}")
        return 1
    selector = proxies.get("proxies", {}).get(MAIN_SELECTOR, {})
    current = selector.get("now", "")
    encoded = urllib.parse.quote(MAIN_SELECTOR, safe="")
    if current == "DIRECT":
        result = api_request(f"/proxies/{encoded}", "PUT", {"name": AUTO_SELECTOR})
        print("✓ 已切换到代理模式")
    else:
        result = api_request(f"/proxies/{encoded}", "PUT", {"name": "DIRECT"})
        print("✓ 已切换到直连模式")
    return 0

def cmd_update(args):
    script = os.path.join(PROJECT_DIR, "scripts", "update-subscription.sh")
    if not os.path.exists(script):
        print("✗ 订阅更新脚本不存在")
        return 1
    print("正在更新订阅...")
    result = subprocess.run([script], capture_output=True, text=True, timeout=120)
    if result.returncode == 0:
        subprocess.run(["systemctl", "restart", "mihomo"], timeout=30)
        print("✓ 订阅更新成功")
        return 0
    else:
        print(f"✗ 更新失败: {result.stderr}")
        return 1

def main():
    parser = argparse.ArgumentParser(description="Mihomo 代理节点管理工具")
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("list", help="列出节点并测速")
    subparsers.add_parser("auto", help="自动选择最快节点")
    subparsers.add_parser("status", help="查看状态")
    subparsers.add_parser("toggle", help="切换代理/直连")
    subparsers.add_parser("update", help="更新订阅")
    select_parser = subparsers.add_parser("select", help="选择节点")
    select_parser.add_argument("index", help="节点序号")
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        return 0
    commands = {"list": cmd_list, "select": cmd_select, "auto": cmd_auto, "status": cmd_status, "toggle": cmd_toggle, "update": cmd_update}
    return commands[args.command](args)

if __name__ == "__main__":
    sys.exit(main())
PROXYCLI
    fi

    chmod +x "$PROJECT_DIR/proxy-cli.py"
}

# 检查安装完整性
check_installation() {
    echo ""
    echo -e "${GREEN}[STEP]${NC} 检查安装完整性"
    echo ""

    local missing=0

    # 检查 mihomo
    if check_mihomo_exists; then
        echo -e "  ${GREEN}✓${NC} mihomo: $BIN_DIR/mihomo"
    else
        echo -e "  ${RED}✗${NC} mihomo: 缺失"
        missing=$((missing + 1))
    fi

    # 检查 GeoIP
    if check_mmdb_exists; then
        echo -e "  ${GREEN}✓${NC} GeoIP: $CONFIG_DIR/Country.mmdb"
    else
        echo -e "  ${RED}✗${NC} GeoIP: 缺失"
        missing=$((missing + 1))
    fi

    # 检查配置
    if [ -f "$CONFIG_DIR/config.yaml" ]; then
        echo -e "  ${GREEN}✓${NC} 配置: $CONFIG_DIR/config.yaml"
    else
        echo -e "  ${RED}✗${NC} 配置: 缺失"
        missing=$((missing + 1))
    fi

    # 检查脚本
    if [ -f "$SCRIPTS_DIR/update-subscription.sh" ]; then
        echo -e "  ${GREEN}✓${NC} 订阅脚本: $SCRIPTS_DIR/update-subscription.sh"
    else
        echo -e "  ${RED}✗${NC} 订阅脚本: 缺失"
        missing=$((missing + 1))
    fi

    # 检查转换脚本
    if [ -f "$SCRIPTS_DIR/convert-subscription.py" ]; then
        echo -e "  ${GREEN}✓${NC} 转换脚本: $SCRIPTS_DIR/convert-subscription.py"
    else
        echo -e "  ${RED}✗${NC} 转换脚本: 缺失"
        missing=$((missing + 1))
    fi

    # 检查 proxy-cli
    if [ -f "$PROJECT_DIR/proxy-cli.py" ]; then
        echo -e "  ${GREEN}✓${NC} proxy-cli: $PROJECT_DIR/proxy-cli.py"
    else
        echo -e "  ${RED}✗${NC} proxy-cli: 缺失"
        missing=$((missing + 1))
    fi

    # 检查 systemd 服务
    if [ -f "/etc/systemd/system/mihomo.service" ]; then
        echo -e "  ${GREEN}✓${NC} systemd 服务: /etc/systemd/system/mihomo.service"
    else
        echo -e "  ${RED}✗${NC} systemd 服务: 缺失"
        missing=$((missing + 1))
    fi

    echo ""

    if [ $missing -gt 0 ]; then
        warn "缺少 $missing 个必要组件"
        echo "请手动补齐缺失的文件后重新运行此脚本"
        return 1
    fi

    info "所有组件已就绪"
    return 0
}

# 主安装流程
main() {
    echo ""
    echo "======================================"
    echo "   Mihomo 代理服务安装脚本"
    echo "======================================"
    echo ""

    # 检查 root 权限
    if [ "$EUID" -ne 0 ]; then
        error "请使用 root 权限运行此脚本"
    fi

    # 安装步骤
    install_deps
    create_dirs
    setup_mihomo
    setup_mmdb
    create_config
    create_update_script
    create_convert_script
    create_service_scripts
    create_proxy_cli
    create_systemd_service

    # 检查安装完整性
    check_installation

    echo ""
    echo "======================================"
    echo "   安装完成!"
    echo "======================================"
    echo ""
    echo "下一步操作:"
    echo ""
    echo "1. 添加订阅链接:"
    echo "   echo 'https://your-subscription-url' > $CONFIG_DIR/subscription.txt"
    echo ""
    echo "2. 更新订阅:"
    echo "   $SCRIPTS_DIR/update-subscription.sh"
    echo ""
    echo "3. 启动服务:"
    echo "   systemctl start mihomo"
    echo ""
    echo "4. 使用 proxy-cli 管理节点:"
    echo "   python3 $PROJECT_DIR/proxy-cli.py list"
    echo "   python3 $PROJECT_DIR/proxy-cli.py auto"
    echo ""
    echo "代理地址:"
    echo "   HTTP:  http://127.0.0.1:7890"
    echo "   SOCKS: socks5://127.0.0.1:7891"
    echo ""
}

main "$@"
