# Mihomo 代理服务部署指南

## 项目概述

| 项目 | 用途 | 地址 |
|------|------|------|
| Mihomo (Clash Meta) | 代理核心程序 | https://github.com/MetaCubeX/mihomo |
| Metacubexd | Web 管理面板 | https://github.com/MetaCubeX/metacubexd |
| meta-rules-dat | GeoIP 数据库 | https://github.com/MetaCubeX/meta-rules-dat |

### 目录结构

```
proxy_find/                     # 可克隆到任意目录
├── bin/mihomo              # 代理核心程序（已包含，支持离线部署）
├── config/
│   ├── config.yaml         # 主配置文件
│   ├── subscription.txt    # 订阅链接
│   ├── Country.mmdb        # GeoIP 数据库（已包含，支持离线部署）
│   └── ui/                 # Web 管理面板（已包含）
├── scripts/
│   ├── convert-subscription.py
│   └── mihomo.service
├── start.sh                # 快速启动脚本
├── update.sh               # 更新脚本
├── proxy-cli.py            # 命令行管理工具
├── Dockerfile              # Docker 构建文件
├── docker-compose.yml      # Docker Compose 配置
└── docker-entrypoint.sh    # Docker 入口脚本
```

> **离线部署支持**：项目已包含 mihomo 二进制、GeoIP 数据库和 Web UI，克隆后无需额外下载即可部署。

---

## 一、Docker 部署（推荐）

### 方式一：使用 Docker Compose（推荐）

```bash
# 克隆项目（可克隆到任意目录）
git clone https://github.com/SaferCracker/Linux_proxy.git ~/proxy_find
cd ~/proxy_find

# 设置订阅链接并启动
SUBSCRIPTION_URL="https://your-subscription-url" docker-compose up -d
```

### 方式二：使用 Docker 命令

```bash
# 构建镜像
cd ~/proxy_find
docker build -t proxy_find .

# 启动容器
docker run -d \
  --name mihomo-proxy \
  --restart unless-stopped \
  -e SUBSCRIPTION_URL="https://your-subscription-url" \
  -e SECRET="proxy123" \
  -p 7890:7890 \
  -p 9090:9090 \
  proxy_find
```

### Docker 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| SUBSCRIPTION_URL | 订阅链接（必填） | - |
| SECRET | 管理面板密钥 | proxy123 |
| TZ | 时区 | Asia/Shanghai |

### Docker 端口

| 端口 | 说明 |
|------|------|
| 7890 | HTTP/SOCKS 混合代理端口 |
| 9090 | Web 管理面板端口 |

### Docker 常用命令

```bash
# 查看日志
docker logs -f mihomo-proxy

# 重启服务
docker restart mihomo-proxy

# 停止服务
docker-compose down

# 更新订阅（重启容器即可）
docker restart mihomo-proxy
```

---

## 二、本地部署

### 快速启动

克隆项目后，一条命令启动代理：

```bash
# 克隆项目（可克隆到任意目录）
git clone https://github.com/SaferCracker/Linux_proxy.git ~/proxy_find
cd ~/proxy_find

# 启动代理（输入订阅链接）
./start.sh "https://your-subscription-url"
```

> **注意**：项目支持克隆到任意目录，脚本会自动检测路径。

启动成功后：

| 服务 | 地址 |
|------|------|
| HTTP 代理 | http://127.0.0.1:7890 |
| SOCKS 代理 | socks5://127.0.0.1:7891 |
| 管理面板 | http://服务器IP:9090/ui |
| 面板密钥 | proxy123 |

---

## 三、更新组件

```bash
# 更新全部组件
./update.sh

# 仅更新 mihomo
./update.sh mihomo

# 仅更新管理面板
./update.sh ui

# 仅更新 GeoIP 数据库
./update.sh geoip
```

---

## 四、命令行管理工具

```bash
# 交互式切换节点（推荐）
python3 proxy-cli.py switch

# 列出所有节点并测速
python3 proxy-cli.py list

# 选择节点（先显示列表再选择）
python3 proxy-cli.py select
python3 proxy-cli.py select 3    # 直接选择第 3 个

# 自动选择最快节点
python3 proxy-cli.py auto

# 查看状态
python3 proxy-cli.py status

# 切换代理/直连
python3 proxy-cli.py toggle

# 更新订阅
python3 proxy-cli.py update
```

---

## 五、Web 管理面板

面板已内置，启动后直接访问：`http://服务器IP:9090/ui`

密钥：`proxy123`

### 功能

- 查看所有节点及延迟
- 切换代理节点
- 查看实时连接
- 修改分流规则
- 查看流量统计

### API 常用操作

```bash
# 查看所有代理组
curl -s http://127.0.0.1:9090/proxies -H "Authorization: Bearer proxy123" | python3 -m json.tool

# 切换节点
curl -X PUT "http://127.0.0.1:9090/proxies/🚀%20节点选择" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer proxy123" \
  -d '{"name":"香港 01"}'

# 测试节点延迟
curl -s "http://127.0.0.1:9090/proxies/香港%2001/delay?timeout=5000&url=http://www.gstatic.com/generate_204" \
  -H "Authorization: Bearer proxy123"

# 重新加载配置
curl -X PUT http://127.0.0.1:9090/configs \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer proxy123" \
  -d '{"path":"/root/proxy_find/config/config.yaml"}'
```

---

## 六、服务管理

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

---

## 七、代理使用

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

## 八、故障排查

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
journalctl -u mihomo -f
```

### 订阅更新失败

```bash
# 手动测试订阅链接
curl -I "https://your-subscription-url"

# 检查原始内容
cat /root/proxy_find/config/subscription_raw.txt | head -5
```

---

## 九、升级与卸载

### 升级

```bash
# 使用更新脚本
./update.sh all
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
# ========== Docker 部署（推荐）==========
SUBSCRIPTION_URL="订阅URL" docker-compose up -d

# ========== 本地部署启动 ==========
./start.sh "订阅URL"

# ========== 更新 ==========
./update.sh

# ========== 管理 ==========
python3 proxy-cli.py switch   # 交互式切换
python3 proxy-cli.py auto     # 自动选择最快
python3 proxy-cli.py status   # 查看状态

# ========== 代理 ==========
export http_proxy=http://127.0.0.1:7890
unset http_proxy https_proxy

# ========== 故障排查 ==========
/root/proxy_find/bin/mihomo -t -d /root/proxy_find/config
journalctl -u mihomo -f
```
