# Mihomo 代理服务标准操作手册 (SOP)

## 一、项目概述

### 1.1 使用的开源项目

| 项目 | 用途 | GitHub 地址 |
|------|------|-------------|
| Mihomo (Clash Meta) | 代理核心程序 | https://github.com/MetaCubeX/mihomo |
| meta-rules-dat | GeoIP 数据库 | https://github.com/MetaCubeX/meta-rules-dat |

### 1.2 目录结构

```
/root/proxy_find/
├── bin/
│   └── mihomo                    # 代理核心程序 (12MB)
├── config/
│   ├── config.yaml               # 主配置文件 (包含所有节点)
│   ├── config.yaml.bak           # 配置备份
│   ├── subscription.txt          # 订阅链接存储
│   ├── subscription_raw.txt      # 原始订阅数据
│   └── Country.mmdb              # GeoIP 数据库 (9MB)
├── scripts/
│   ├── install.sh                # 一键安装脚本
│   ├── mihomo.service            # systemd 服务文件
│   ├── update-subscription.sh    # 订阅更新脚本
│   ├── convert-subscription.py   # 订阅格式转换脚本
│   ├── start.sh                  # 手动启动脚本
│   ├── stop.sh                   # 手动停止脚本
│   └── status.sh                 # 状态检查脚本
├── proxy-cli.py                  # 命令行管理工具
├── mihomo.log                    # 运行日志
├── mihomo.pid                    # 进程 PID
└── README.md                     # 使用说明
```

---

## 二、快速部署

### 2.1 一键安装

在新服务器上执行以下命令即可完成部署：

```bash
# 下载并运行安装脚本
curl -fsSL https://raw.githubusercontent.com/SaferCracker/Linux_proxy/main/scripts/install.sh | bash
```

或者：

```bash
# 克隆仓库
git clone https://github.com/SaferCracker/Linux_proxy.git /root/proxy_find
cd /root/proxy_find

# 运行安装脚本
bash scripts/install.sh
```

### 2.2 安装后配置

安装完成后，执行以下步骤：

```bash
# 1. 添加订阅链接
echo 'https://your-subscription-url' > /root/proxy_find/config/subscription.txt

# 2. 更新订阅
/root/proxy_find/scripts/update-subscription.sh

# 3. 启动服务
systemctl start mihomo

# 4. 验证服务状态
python3 /root/proxy_find/proxy-cli.py status
```

### 2.3 安装脚本功能

安装脚本会自动完成以下操作：

| 步骤 | 说明 |
|------|------|
| 检测系统架构 | 支持 x86_64 (amd64) 和 aarch64 (arm64) |
| 安装依赖 | curl, wget, ca-certificates |
| 下载 mihomo | 从 GitHub Releases 下载最新版本 |
| 下载 GeoIP | meta-rules-dat 数据库 |
| 创建配置文件 | 默认 config.yaml |
| 创建脚本 | 订阅更新、服务管理脚本 |
| 安装 proxy-cli | 命令行管理工具 |
| 配置 systemd | 创建并启用 mihomo 服务 |

---

## 三、服务操作

### 2.1 服务管理 (推荐方式)

```bash
# 查看服务状态
systemctl status mihomo

# 启动服务
systemctl start mihomo

# 停止服务
systemctl stop mihomo

# 重启服务
systemctl restart mihomo

# 查看实时日志
journalctl -u mihomo -f

# 查看最近 100 行日志
journalctl -u mihomo -n 100
```

### 2.2 手动管理脚本

```bash
# 启动
/root/proxy_find/scripts/start.sh

# 停止
/root/proxy_find/scripts/stop.sh

# 查看状态 (包含端口监听和连接测试)
/root/proxy_find/scripts/status.sh
```

### 2.3 开机自启

```bash
# 启用开机自启 (已配置)
systemctl enable mihomo

# 禁用开机自启
systemctl disable mihomo
```

---

## 四、代理使用方式

### 3.1 代理地址

| 协议 | 地址 | 说明 |
|------|------|------|
| HTTP/HTTPS | `http://127.0.0.1:7890` | 混合端口，推荐使用 |
| SOCKS5 | `socks5://127.0.0.1:7891` | 纯 SOCKS 协议 |
| HTTP (纯) | `http://127.0.0.1:7892` | 纯 HTTP 协议 |
| RESTful API | `http://127.0.0.1:9090` | 管理接口 |

### 3.2 终端临时使用

```bash
# 设置环境变量
export http_proxy=http://127.0.0.1:7890
export https_proxy=http://127.0.0.1:7890
export all_proxy=socks5://127.0.0.1:7891

# 取消代理
unset http_proxy https_proxy all_proxy

# 测试代理
curl -I https://www.google.com
curl https://api.ipify.org
```

### 3.3 永久配置 (写入 shell 配置)

```bash
# 添加到 ~/.bashrc 或 ~/.zshrc
echo 'export http_proxy=http://127.0.0.1:7890' >> ~/.bashrc
echo 'export https_proxy=http://127.0.0.1:7890' >> ~/.bashrc
echo 'export all_proxy=socks5://127.0.0.1:7891' >> ~/.bashrc
source ~/.bashrc
```

### 3.4 特定程序配置

#### curl
```bash
curl -x http://127.0.0.1:7890 https://www.google.com
```

#### wget
```bash
wget -e use_proxy=yes -e http_proxy=127.0.0.1:7890 https://example.com/file
```

#### git
```bash
# 设置代理
git config --global http.proxy http://127.0.0.1:7890
git config --global https.proxy http://127.0.0.1:7890

# 取消代理
git config --global --unset http.proxy
git config --global --unset https.proxy
```

#### apt
```bash
# 创建代理配置
cat > /etc/apt/apt.conf.d/proxy.conf << 'EOF'
Acquire::http::Proxy "http://127.0.0.1:7890";
Acquire::https::Proxy "http://127.0.0.1:7890";
EOF

# 删除代理配置
rm /etc/apt/apt.conf.d/proxy.conf
```

#### Docker
```bash
# 创建 Docker 代理配置
mkdir -p /etc/systemd/system/docker.service.d
cat > /etc/systemd/system/docker.service.d/proxy.conf << 'EOF'
[Service]
Environment="HTTP_PROXY=http://127.0.0.1:7890"
Environment="HTTPS_PROXY=http://127.0.0.1:7890"
Environment="NO_PROXY=localhost,127.0.0.1"
EOF

# 重启 Docker
systemctl daemon-reload
systemctl restart docker
```

---

## 五、订阅管理

### 4.1 更新订阅

```bash
# 使用已保存的订阅链接更新
/root/proxy_find/scripts/update-subscription.sh

# 使用新的订阅链接
/root/proxy_find/scripts/update-subscription.sh "https://your-subscription-url"

# 更新后重启服务
systemctl restart mihomo
```

### 4.2 修改订阅链接

```bash
# 直接编辑订阅链接文件
echo "https://your-new-subscription-url" > /root/proxy_find/config/subscription.txt

# 然后更新
/root/proxy_find/scripts/update-subscription.sh
```

### 4.3 定时自动更新

```bash
# 添加 cron 任务 (每天凌晨 4 点更新)
(crontab -l 2>/dev/null; echo "0 4 * * * /root/proxy_find/scripts/update-subscription.sh && systemctl restart mihomo >> /root/proxy_find/cron.log 2>&1") | crontab -

# 查看当前 cron 任务
crontab -l

# 删除自动更新任务
crontab -l | grep -v "update-subscription" | crontab -
```

---

## 六、节点切换

### 5.1 通过 API 查看节点

```bash
# 查看所有代理组
curl -s http://127.0.0.1:9090/proxies | python3 -m json.tool

# 查看特定代理组
curl -s http://127.0.0.1:9090/proxies/🚀%20节点选择 | python3 -m json.tool

# 查看所有节点列表
curl -s http://127.0.0.1:9090/proxies/♻️%20自动选择 | python3 -c "import sys,json; d=json.load(sys.stdin); print('\n'.join(d.get('all',[])))"
```

### 5.2 通过 API 切换节点

```bash
# 切换到指定节点
curl -X PUT http://127.0.0.1:9090/proxies/🚀%20节点选择 \
  -H "Content-Type: application/json" \
  -d '{"name":"🇯🇵日本东京01 | 电信联通推荐"}'

# 切换到自动选择
curl -X PUT http://127.0.0.1:9090/proxies/🚀%20节点选择 \
  -H "Content-Type: application/json" \
  -d '{"name":"♻️ 自动选择"}'

# 切换到直连
curl -X PUT http://127.0.0.1:9090/proxies/🚀%20节点选择 \
  -H "Content-Type: application/json" \
  -d '{"name":"DIRECT"}'
```

### 5.3 延迟测试

```bash
# 测试单个节点延迟
curl -X GET "http://127.0.0.1:9090/proxies/🇯🇵日本东京01%20%7C%20电信联通推荐/delay?timeout=5000&url=http://www.gstatic.com/generate_204"

# 测试代理组所有节点延迟
curl -X GET "http://127.0.0.1:9090/group/🚀%20节点选择/delay?timeout=5000&url=http://www.gstatic.com/generate_204"
```

---

## 七、配置文件说明

### 6.1 主配置文件 (config.yaml)

```yaml
# 基础设置
mixed-port: 7890          # HTTP/SOCKS 混合端口
socks-port: 7891          # SOCKS 独立端口
port: 7892                # HTTP 独立端口
allow-lan: true           # 允许局域网访问
bind-address: '*'         # 绑定所有网卡
mode: rule                # 规则模式
log-level: info           # 日志级别
external-controller: 127.0.0.1:9090  # API 端口

# DNS 设置
dns:
  enable: true
  enhanced-mode: fake-ip  # fake-ip 模式，提升响应速度
  fake-ip-range: 198.18.0.1/16
  nameserver:
    - 223.5.5.5           # 国内 DNS
    - 119.29.29.29
  fallback:
    - 8.8.8.8             # 国外 DNS
    - 1.1.1.1

# 代理列表
proxies:
  - name: "节点名称"
    type: vless           # 协议类型: vless/vmess/trojan/ss/hysteria2
    server: xxx.com
    port: 443
    uuid: xxxx
    # ... 其他参数

# 代理组
proxy-groups:
  - name: 🚀 节点选择      # 主选择组
    type: select
  - name: ♻️ 自动选择      # 自动测速选最快
    type: url-test
  - name: 🔰 故障转移      # 故障自动切换
    type: fallback

# 分流规则
rules:
  - DOMAIN-SUFFIX,cn,🚀 节点选择    # 国内域名
  - DOMAIN-SUFFIX,google.com,🚀 节点选择  # Google
  - GEOIP,CN,🚀 节点选择            # 国内 IP
  - MATCH,🚀 节点选择               # 兜底规则
```

### 6.2 修改配置后生效

```bash
# 方法 1: 重启服务
systemctl restart mihomo

# 方法 2: 热重载 (不中断连接)
curl -X PUT http://127.0.0.1:9090/configs -H "Content-Type: application/json" -d '{"path":"/root/proxy_find/config/config.yaml"}'
```

---

## 八、故障排查

### 7.1 服务无法启动

```bash
# 查看详细错误
journalctl -u mihomo -n 50

# 检查配置文件语法
/root/proxy_find/bin/mihomo -t -d /root/proxy_find/config

# 检查端口占用
netstat -tlnp | grep -E '7890|7891|9090'

# 杀掉残留进程
pkill -9 mihomo
systemctl start mihomo
```

### 7.2 无法连接代理

```bash
# 检查服务状态
systemctl status mihomo

# 检查端口监听
netstat -tlnp | grep mihomo

# 查看日志
tail -100 /root/proxy_find/mihomo.log

# 测试本地连接
curl -x http://127.0.0.1:7890 http://www.gstatic.com/generate_204 -I
```

### 7.3 节点无法使用

```bash
# 测试节点延迟
curl -s "http://127.0.0.1:9090/proxies/🚀%20节点选择/delay?timeout=10000&url=http://www.gstatic.com/generate_204"

# 切换到其他节点
curl -X PUT http://127.0.0.1:9090/proxies/🚀%20节点选择 \
  -H "Content-Type: application/json" \
  -d '{"name":"🇭🇰香港01 | 移动联通推荐"}'

# 更新订阅获取新节点
/root/proxy_find/scripts/update-subscription.sh
systemctl restart mihomo
```

### 7.4 订阅更新失败

```bash
# 手动测试订阅链接
curl -I "https://dash.xn--cp3a08l.com/api/v1/pq/8628b8020438e2b46dcd228c01543d19"

# 检查原始订阅内容
cat /root/proxy_find/config/subscription_raw.txt | head -5

# 手动运行转换脚本调试
python3 /root/proxy_find/scripts/convert-subscription.py /root/proxy_find/config/subscription_raw.txt /tmp/test.yaml
```

---

## 九、升级程序

### 8.1 检查新版本

```bash
curl -s https://api.github.com/repos/MetaCubeX/mihomo/releases/latest | grep tag_name
```

### 8.2 升级步骤

```bash
# 停止服务
systemctl stop mihomo

# 备份旧版本
cp /root/proxy_find/bin/mihomo /root/proxy_find/bin/mihomo.bak

# 下载新版本 (根据系统架构选择)
# ARM64:
curl -L -o /tmp/mihomo.gz "https://github.com/MetaCubeX/mihomo/releases/download/v1.19.0/mihomo-linux-arm64-v1.19.0.gz"
# AMD64:
# curl -L -o /tmp/mihomo.gz "https://github.com/MetaCubeX/mihomo/releases/download/v1.19.0/mihomo-linux-amd64-v1.19.0.gz"

# 解压并安装
gunzip /tmp/mihomo.gz
chmod +x /tmp/mihomo
mv /tmp/mihomo /root/proxy_find/bin/mihomo

# 验证版本
/root/proxy_find/bin/mihomo -v

# 启动服务
systemctl start mihomo
```

---

## 十、完全卸载

### 9.1 停止并禁用服务

```bash
systemctl stop mihomo
systemctl disable mihomo
rm /etc/systemd/system/mihomo.service
systemctl daemon-reload
```

### 9.2 删除所有文件

```bash
rm -rf /root/proxy_find
```

### 9.3 清理环境变量 (如果配置过)

```bash
# 编辑 ~/.bashrc 删除以下行
# export http_proxy=http://127.0.0.1:7890
# export https_proxy=http://127.0.0.1:7890
# export all_proxy=socks5://127.0.0.1:7891

# 或者直接执行
sed -i '/http_proxy/d' ~/.bashrc
sed -i '/https_proxy/d' ~/.bashrc
sed -i '/all_proxy/d' ~/.bashrc
source ~/.bashrc
```

### 9.4 清理其他配置

```bash
# 清理 git 代理
git config --global --unset http.proxy
git config --global --unset https.proxy

# 清理 apt 代理
rm -f /etc/apt/apt.conf.d/proxy.conf

# 清理 Docker 代理
rm -rf /etc/systemd/system/docker.service.d
systemctl daemon-reload
systemctl restart docker

# 清理 cron 任务
crontab -l | grep -v "update-subscription" | crontab -
```

---

## 十一、proxy-cli 命令行工具

### 10.1 工具简介

`proxy-cli.py` 是一个交互式命令行工具，提供节点管理、测速、切换等功能。

### 10.2 基本用法

```bash
# 查看帮助
python3 /root/proxy_find/proxy-cli.py --help

# 列出所有节点并测速
python3 /root/proxy_find/proxy-cli.py list

# 选择指定节点（按序号）
python3 /root/proxy_find/proxy-cli.py select 3

# 自动选择最快节点
python3 /root/proxy_find/proxy-cli.py auto

# 查看当前状态
python3 /root/proxy_find/proxy-cli.py status

# 切换代理/直连模式
python3 /root/proxy_find/proxy-cli.py toggle

# 更新订阅
python3 /root/proxy_find/proxy-cli.py update
```

### 10.3 命令详解

#### list - 列出节点并测速

```bash
$ python3 /root/proxy_find/proxy-cli.py list
正在获取节点列表...
正在测速 (90 个节点)，请稍候...
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
序号  延迟    节点名称
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[1]   223ms ✓  🇸🇬新加坡3 | 高速专线-hy2
[2]   234ms ✓  🇸🇬新加坡4 | 高速专线-hy2
[3]   296ms    🇯🇵日本东京01-0.1倍 | 电信联通推荐
...
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
当前节点: 🇸🇬新加坡3 | 高速专线-hy2
可用节点: 78/90
```

- 节点按延迟从低到高排序
- `✓` 标记表示延迟 < 500ms
- `timeout` 表示节点不可用

#### select - 选择节点

```bash
$ python3 /root/proxy_find/proxy-cli.py select 1
✓ 已切换到: 🇸🇬新加坡3 | 高速专线-hy2
```

#### auto - 自动选择最快节点

```bash
$ python3 /root/proxy_find/proxy-cli.py auto
正在测速并选择最快节点...
✓ 已自动选择最快节点: 🇸🇬新加坡3 | 高速专线-hy2 (223ms)
```

#### status - 查看状态

```bash
$ python3 /root/proxy_find/proxy-cli.py status
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
服务状态: 运行中 (PID: 77165)
当前节点: 🇸🇬新加坡3 | 高速专线-hy2
代理模式: 代理
HTTP 代理: http://127.0.0.1:7890
SOCKS 代理: socks5://127.0.0.1:7891
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

#### toggle - 切换代理/直连

```bash
$ python3 /root/proxy_find/proxy-cli.py toggle
✓ 已切换到直连模式

$ python3 /root/proxy_find/proxy-cli.py toggle
✓ 已切换到代理模式
```

#### update - 更新订阅

```bash
$ python3 /root/proxy_find/proxy-cli.py update
正在更新订阅...
✓ 订阅更新成功，共 92 个节点
```

---

## 十二、快速参考卡

```bash
# ========== 服务管理 ==========
systemctl status mihomo      # 查看状态
systemctl restart mihomo     # 重启服务
journalctl -u mihomo -f      # 查看日志

# ========== proxy-cli 工具 ==========
python3 /root/proxy_find/proxy-cli.py list     # 列出节点并测速
python3 /root/proxy_find/proxy-cli.py select 1 # 选择第1个节点
python3 /root/proxy_find/proxy-cli.py auto     # 自动选择最快
python3 /root/proxy_find/proxy-cli.py status   # 查看状态
python3 /root/proxy_find/proxy-cli.py toggle   # 切换代理/直连
python3 /root/proxy_find/proxy-cli.py update   # 更新订阅

# ========== 代理使用 ==========
export http_proxy=http://127.0.0.1:7890
export https_proxy=http://127.0.0.1:7890
unset http_proxy https_proxy

# ========== 故障排查 ==========
/root/proxy_find/scripts/status.sh              # 检查状态
/root/proxy_find/bin/mihomo -t -d /root/proxy_find/config  # 测试配置

# ========== 完全卸载 ==========
systemctl stop mihomo && systemctl disable mihomo
rm /etc/systemd/system/mihomo.service
rm -rf /root/proxy_find
systemctl daemon-reload
```

---

## 十三、联系与资源

- **Mihomo 项目**: https://github.com/MetaCubeX/mihomo
- **Mihomo Wiki**: https://wiki.metacubex.one
- **问题反馈**: https://github.com/MetaCubeX/mihomo/issues
