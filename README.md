# Mihomo 代理使用说明

## 快速安装

```bash
# 一键安装
curl -fsSL https://raw.githubusercontent.com/SaferCracker/Linux_proxy/main/scripts/install.sh | bash
```

---

## 手动安装

如果一键安装因网络问题失败，可按以下步骤手动安装。

### 1. 创建目录结构

```bash
mkdir -p /root/proxy_find/{bin,config,scripts}
```

### 2. 下载 mihomo

访问 [mihomo Releases](https://github.com/MetaCubeX/mihomo/releases/latest) 下载对应架构的文件：

| 架构 | 文件名 |
|------|--------|
| x86_64 (amd64) | mihomo-linux-amd64-vX.XX.X.gz |
| aarch64 (arm64) | mihomo-linux-arm64-vX.XX.X.gz |

```bash
# 示例：下载 amd64 版本（请替换为最新版本号）
VERSION="v1.19.0"
ARCH="amd64"  # 或 "arm64"

wget -O /tmp/mihomo.gz "https://github.com/MetaCubeX/mihomo/releases/download/${VERSION}/mihomo-linux-${ARCH}-${VERSION}.gz"

# 解压并安装
gunzip /tmp/mihomo.gz
chmod +x /tmp/mihomo
mv /tmp/mihomo /root/proxy_find/bin/mihomo

# 验证安装
/root/proxy_find/bin/mihomo -v
```

### 3. 下载 GeoIP 数据库

```bash
wget -O /root/proxy_find/config/Country.mmdb \
  "https://github.com/MetaCubeX/meta-rules-dat/releases/download/latest/geoip.metadb"
```

### 4. 获取配置文件

从 GitHub 仓库获取配置文件和脚本：

```bash
# 克隆仓库（推荐）
git clone https://github.com/SaferCracker/Linux_proxy.git /tmp/proxy_find
cp -r /tmp/proxy_find/scripts/* /root/proxy_find/scripts/
cp /tmp/proxy_find/proxy-cli.py /root/proxy_find/

# 或者手动创建配置文件
cat > /root/proxy_find/config/config.yaml << 'EOF'
mixed-port: 7890
allow-lan: true
mode: rule
log-level: info
external-controller: 127.0.0.1:9090

dns:
  enable: true
  enhanced-mode: fake-ip
  nameserver:
    - 223.5.5.5
    - 119.29.29.29

proxies: []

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

rules:
  - GEOIP,CN,🚀 节点选择
  - MATCH,🚀 节点选择
EOF

# 创建订阅链接文件
touch /root/proxy_find/config/subscription.txt
```

### 5. 配置 systemd 服务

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

### 6. 添加订阅并启动

```bash
# 添加订阅链接
echo 'https://your-subscription-url' > /root/proxy_find/config/subscription.txt

# 更新订阅（需要先有 update-subscription.sh 脚本）
/root/proxy_find/scripts/update-subscription.sh

# 启动服务
systemctl start mihomo

# 验证
curl -x http://127.0.0.1:7890 https://www.google.com
```

---

## 服务管理

```bash
# 查看状态
systemctl status mihomo

# 启动/停止/重启
systemctl start mihomo
systemctl stop mihomo
systemctl restart mihomo

# 查看日志
journalctl -u mihomo -f
```

## 代理地址

| 协议 | 地址 |
|------|------|
| HTTP/HTTPS | http://127.0.0.1:7890 |
| SOCKS5 | socks5://127.0.0.1:7891 |
| API | http://127.0.0.1:9090 |

## 使用代理

### 临时使用（当前终端）
```bash
export http_proxy=http://127.0.0.1:7890
export https_proxy=http://127.0.0.1:7890
export all_proxy=socks5://127.0.0.1:7891
```

### curl/wget
```bash
curl -x http://127.0.0.1:7890 https://www.google.com
wget -e use_proxy=yes -e http_proxy=127.0.0.1:7890 https://www.google.com
```

### git
```bash
git config --global http.proxy http://127.0.0.1:7890
git config --global https.proxy http://127.0.0.1:7890
```

### apt
```bash
# 创建 /etc/apt/apt.conf.d/proxy.conf
Acquire::http::Proxy "http://127.0.0.1:7890";
Acquire::https::Proxy "http://127.0.0.1:7890";
```

## 更新订阅

```bash
/root/proxy_find/scripts/update-subscription.sh
```

订阅链接已保存在 `/root/proxy_find/config/subscription.txt`

## 文件结构

```
/root/proxy_find/
├── bin/
│   └── mihomo          # 主程序
├── config/
│   ├── config.yaml     # 配置文件
│   ├── subscription.txt # 订阅链接
│   └── Country.mmdb    # GeoIP 数据库
└── scripts/
    ├── update-subscription.sh  # 更新订阅
    ├── start.sh        # 启动服务
    ├── stop.sh         # 停止服务
    ├── status.sh       # 查看状态
    └── convert-subscription.py # 订阅转换脚本
```

## 切换节点

通过 API 切换节点：

```bash
# 查看所有节点
curl http://127.0.0.1:9090/proxies

# 切换到指定节点
curl -X PUT http://127.0.0.1:9090/proxies/🚀%20节点选择 \
  -H "Content-Type: application/json" \
  -d '{"name":"🇯🇵日本东京01 | 电信联通推荐"}'
```

## 自动更新订阅

可以添加 cron 任务定期更新订阅：

```bash
# 每天凌晨 4 点更新订阅
echo "0 4 * * * /root/proxy_find/scripts/update-subscription.sh && systemctl restart mihomo" | crontab -
```
