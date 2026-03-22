# Mihomo 代理服务部署指南

## 项目概述

| 项目 | 用途 | 地址 |
|------|------|------|
| Mihomo (Clash Meta) | 代理核心程序 | https://github.com/MetaCubeX/mihomo |
| meta-rules-dat | GeoIP 数据库 | https://github.com/MetaCubeX/meta-rules-dat |

### 目录结构

```
/root/proxy_find/
├── bin/mihomo              # 代理核心程序
├── config/
│   ├── config.yaml         # 主配置文件
│   ├── subscription.txt    # 订阅链接
│   └── Country.mmdb        # GeoIP 数据库
├── scripts/
│   ├── install.sh          # 一键安装脚本
│   ├── update-subscription.sh
│   └── convert-subscription.py
└── proxy-cli.py            # 命令行管理工具
```

---

## 一、安装部署

### 方式一：一键安装（推荐）

```bash
curl -fsSL https://raw.githubusercontent.com/SaferCracker/Linux_proxy/main/scripts/install.sh | bash
```

安装完成后执行：

```bash
# 1. 添加订阅链接
echo 'https://your-subscription-url' > /root/proxy_find/config/subscription.txt

# 2. 更新订阅
/root/proxy_find/scripts/update-subscription.sh

# 3. 启动服务
systemctl start mihomo

# 4. 验证
curl -x http://127.0.0.1:7890 https://www.google.com
```

---

### 方式二：手动安装

一键安装因网络问题失败时，按以下步骤手动安装。

#### 步骤 1：创建目录结构

```bash
mkdir -p /root/proxy_find/{bin,config,scripts}
```

#### 步骤 2：下载 mihomo

**确定系统架构：**

```bash
uname -m
# x86_64 → amd64
# aarch64 → arm64
```

**下载最新版本：**

访问 https://github.com/MetaCubeX/mihomo/releases/latest 查看最新版本号。

```bash
# 设置版本号和架构
VERSION="v1.19.0"          # 替换为最新版本
ARCH="amd64"               # 或 arm64

# 下载
wget -O /tmp/mihomo.gz \
  "https://github.com/MetaCubeX/mihomo/releases/download/${VERSION}/mihomo-linux-${ARCH}-${VERSION}.gz"

# 解压并安装
gunzip /tmp/mihomo.gz
chmod +x /tmp/mihomo
mv /tmp/mihomo /root/proxy_find/bin/mihomo

# 验证
/root/proxy_find/bin/mihomo -v
```

**下载失败？尝试镜像：**

```bash
# 使用 ghproxy 镜像
wget -O /tmp/mihomo.gz \
  "https://ghproxy.com/https://github.com/MetaCubeX/mihomo/releases/download/${VERSION}/mihomo-linux-${ARCH}-${VERSION}.gz"
```

#### 步骤 3：下载 GeoIP 数据库

```bash
wget -O /root/proxy_find/config/Country.mmdb \
  "https://github.com/MetaCubeX/meta-rules-dat/releases/download/latest/geoip.metadb"
```

**镜像地址：**

```bash
wget -O /root/proxy_find/config/Country.mmdb \
  "https://ghproxy.com/https://github.com/MetaCubeX/meta-rules-dat/releases/download/latest/geoip.metadb"
```

#### 步骤 4：创建配置文件

**创建订阅链接文件：**

```bash
touch /root/proxy_find/config/subscription.txt
```

**创建主配置文件：**

```bash
cat > /root/proxy_find/config/config.yaml << 'EOF'
# Mihomo 配置文件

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
      - DIRECT

  - name: ♻️ 自动选择
    type: url-test
    proxies: []
    url: http://www.gstatic.com/generate_204
    interval: 300

# 分流规则
rules:
  - GEOIP,CN,🚀 节点选择
  - MATCH,🚀 节点选择
EOF
```

#### 步骤 5：获取脚本文件

**方式 A：克隆仓库（推荐）**

```bash
git clone https://github.com/SaferCracker/Linux_proxy.git /tmp/proxy_find
cp -r /tmp/proxy_find/scripts/* /root/proxy_find/scripts/
cp /tmp/proxy_find/proxy-cli.py /root/proxy_find/
chmod +x /root/proxy_find/scripts/*.sh
```

**方式 B：手动创建脚本**

<details>
<summary>点击展开：update-subscription.sh</summary>

```bash
cat > /root/proxy_find/scripts/update-subscription.sh << 'SCRIPT'
#!/bin/bash
set -e

PROJECT_DIR="/root/proxy_find"
CONFIG_DIR="$PROJECT_DIR/config"
SUBSCRIPTION_FILE="$CONFIG_DIR/subscription.txt"
RAW_FILE="$CONFIG_DIR/subscription_raw.txt"
CONFIG_FILE="$CONFIG_DIR/config.yaml"
CONVERT_SCRIPT="$PROJECT_DIR/scripts/convert-subscription.py"

if [ ! -s "$SUBSCRIPTION_FILE" ]; then
    echo "错误: 请先在 $SUBSCRIPTION_FILE 中添加订阅链接"
    exit 1
fi

SUBSCRIPTION_URL=$(head -n 1 "$SUBSCRIPTION_FILE")

if [ -n "$1" ]; then
    SUBSCRIPTION_URL="$1"
    echo "$SUBSCRIPTION_URL" > "$SUBSCRIPTION_FILE"
fi

echo "正在获取订阅..."

if curl -s -x http://127.0.0.1:7890 --connect-timeout 5 -I "http://www.gstatic.com/generate_204" > /dev/null 2>&1; then
    curl -s -x http://127.0.0.1:7890 -o "$RAW_FILE" "$SUBSCRIPTION_URL"
else
    curl -s -o "$RAW_FILE" "$SUBSCRIPTION_URL"
fi

if [ ! -s "$RAW_FILE" ]; then
    echo "错误: 订阅获取失败"
    exit 1
fi

echo "正在转换配置..."
python3 "$CONVERT_SCRIPT" "$RAW_FILE" "$CONFIG_FILE"
echo "订阅更新完成"
SCRIPT

chmod +x /root/proxy_find/scripts/update-subscription.sh
```

</details>

<details>
<summary>点击展开：convert-subscription.py</summary>

从仓库获取或使用一键安装脚本生成。

</details>

#### 步骤 6：配置 systemd 服务

```bash
cat > /etc/systemd/system/mihomo.service << 'EOF'
[Unit]
Description=Mihomo Proxy Service
After=network.target

[Service]
Type=simple
ExecStart=/root/proxy_find/bin/mihomo -d /root/proxy_find/config
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable mihomo
```

#### 步骤 7：添加订阅并启动

```bash
# 添加订阅链接
echo 'https://your-subscription-url' > /root/proxy_find/config/subscription.txt

# 更新订阅
/root/proxy_find/scripts/update-subscription.sh

# 启动服务
systemctl start mihomo

# 验证
curl -x http://127.0.0.1:7890 https://www.google.com
```

---

## 二、服务管理

### systemd 命令

```bash
systemctl status mihomo      # 查看状态
systemctl start mihomo       # 启动
systemctl stop mihomo        # 停止
systemctl restart mihomo     # 重启
systemctl enable mihomo      # 开机自启
systemctl disable mihomo     # 禁用自启
journalctl -u mihomo -f      # 实时日志
```

### 手动脚本

```bash
/root/proxy_find/scripts/start.sh    # 启动
/root/proxy_find/scripts/stop.sh     # 停止
/root/proxy_find/scripts/status.sh   # 状态检查
```

---

## 三、代理使用

### 代理地址

| 协议 | 地址 |
|------|------|
| HTTP/HTTPS | http://127.0.0.1:7890 |
| SOCKS5 | socks5://127.0.0.1:7891 |
| API | http://127.0.0.1:9090 |

### 终端临时使用

```bash
export http_proxy=http://127.0.0.1:7890
export https_proxy=http://127.0.0.1:7890
export all_proxy=socks5://127.0.0.1:7891

# 取消
unset http_proxy https_proxy all_proxy
```

### 永久配置

```bash
echo 'export http_proxy=http://127.0.0.1:7890' >> ~/.bashrc
echo 'export https_proxy=http://127.0.0.1:7890' >> ~/.bashrc
source ~/.bashrc
```

### 特定程序

```bash
# curl
curl -x http://127.0.0.1:7890 https://www.google.com

# wget
wget -e use_proxy=yes -e http_proxy=127.0.0.1:7890 https://example.com

# git
git config --global http.proxy http://127.0.0.1:7890
git config --global https.proxy http://127.0.0.1:7890

# apt
cat > /etc/apt/apt.conf.d/proxy.conf << 'EOF'
Acquire::http::Proxy "http://127.0.0.1:7890";
Acquire::https::Proxy "http://127.0.0.1:7890";
EOF

# Docker
mkdir -p /etc/systemd/system/docker.service.d
cat > /etc/systemd/system/docker.service.d/proxy.conf << 'EOF'
[Service]
Environment="HTTP_PROXY=http://127.0.0.1:7890"
Environment="HTTPS_PROXY=http://127.0.0.1:7890"
Environment="NO_PROXY=localhost,127.0.0.1"
EOF
systemctl daemon-reload && systemctl restart docker
```

---

## 四、订阅管理

### 更新订阅

```bash
# 使用已保存的链接
/root/proxy_find/scripts/update-subscription.sh

# 使用新链接
/root/proxy_find/scripts/update-subscription.sh "https://new-url"

# 更新后重启
systemctl restart mihomo
```

### 定时自动更新

```bash
# 每天凌晨 4 点更新
(crontab -l 2>/dev/null; echo "0 4 * * * /root/proxy_find/scripts/update-subscription.sh && systemctl restart mihomo") | crontab -
```

---

## 五、节点管理

### proxy-cli 工具

```bash
# 交互式切换节点（推荐）
python3 /root/proxy_find/proxy-cli.py switch

# 其他命令
python3 /root/proxy_find/proxy-cli.py list     # 列出节点并测速
python3 /root/proxy_find/proxy-cli.py select 1 # 选择第 1 个节点
python3 /root/proxy_find/proxy-cli.py auto     # 自动选择最快
python3 /root/proxy_find/proxy-cli.py status   # 查看状态
python3 /root/proxy_find/proxy-cli.py toggle   # 切换代理/直连
python3 /root/proxy_find/proxy-cli.py update   # 更新订阅
```

**switch 命令示例：**
```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  节点列表
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[ 1]  120ms ✓    香港 01
[ 2]  150ms ✓    香港 02
[ 3]  timeout     日本 01
[ 4]  200ms ✓    新加坡 01 ←
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
当前节点: 新加坡 01
可用节点: 3/4

请输入节点编号 (回车取消): 1
✓ 已切换到: 香港 01
```

### API 方式

```bash
# 查看所有节点
curl -s http://127.0.0.1:9090/proxies | python3 -m json.tool

# 切换节点
curl -X PUT http://127.0.0.1:9090/proxies/🚀%20节点选择 \
  -H "Content-Type: application/json" \
  -d '{"name":"节点名称"}'

# 切换到直连
curl -X PUT http://127.0.0.1:9090/proxies/🚀%20节点选择 \
  -H "Content-Type: application/json" \
  -d '{"name":"DIRECT"}'
```

---

## 六、故障排查

### 服务无法启动

```bash
# 查看错误日志
journalctl -u mihomo -n 50

# 检查配置语法
/root/proxy_find/bin/mihomo -t -d /root/proxy_find/config

# 检查端口占用
netstat -tlnp | grep -E '7890|7891|9090'

# 杀掉残留进程
pkill -9 mihomo && systemctl start mihomo
```

### 无法连接代理

```bash
# 检查服务状态
systemctl status mihomo

# 测试本地连接
curl -x http://127.0.0.1:7890 http://www.gstatic.com/generate_204 -I

# 查看日志
tail -100 /root/proxy_find/mihomo.log
```

### 订阅更新失败

```bash
# 手动测试订阅链接
curl -I "https://your-subscription-url"

# 检查原始内容
cat /root/proxy_find/config/subscription_raw.txt | head -5
```

---

## 七、升级与卸载

### 升级 mihomo

```bash
# 停止服务
systemctl stop mihomo

# 备份
cp /root/proxy_find/bin/mihomo /root/proxy_find/bin/mihomo.bak

# 下载新版本
VERSION="v1.19.0"
ARCH="amd64"  # 或 arm64
wget -O /tmp/mihomo.gz \
  "https://github.com/MetaCubeX/mihomo/releases/download/${VERSION}/mihomo-linux-${ARCH}-${VERSION}.gz"

# 安装
gunzip /tmp/mihomo.gz && chmod +x /tmp/mihomo
mv /tmp/mihomo /root/proxy_find/bin/mihomo

# 启动
systemctl start mihomo
```

### 完全卸载

```bash
systemctl stop mihomo && systemctl disable mihomo
rm /etc/systemd/system/mihomo.service
rm -rf /root/proxy_find
systemctl daemon-reload

# 清理环境变量
sed -i '/http_proxy/d' ~/.bashrc
sed -i '/https_proxy/d' ~/.bashrc
```

---

## 快速参考

```bash
# ========== 服务 ==========
systemctl status mihomo
systemctl restart mihomo
journalctl -u mihomo -f

# ========== proxy-cli ==========
python3 /root/proxy_find/proxy-cli.py switch   # 交互式切换
python3 /root/proxy_find/proxy-cli.py auto
python3 /root/proxy_find/proxy-cli.py status

# ========== 代理 ==========
export http_proxy=http://127.0.0.1:7890
unset http_proxy https_proxy

# ========== 故障排查 ==========
/root/proxy_find/bin/mihomo -t -d /root/proxy_find/config
```
