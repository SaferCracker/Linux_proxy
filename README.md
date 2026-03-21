# Mihomo 代理使用说明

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
