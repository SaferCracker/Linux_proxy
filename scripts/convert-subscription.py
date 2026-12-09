#!/usr/bin/env python3
"""
将 v2ray 格式的订阅链接转换为 mihomo/clash 配置文件
支持: vless, vmess, trojan, ss, hysteria2
"""

import os
import sys
import re
import json
import base64
import urllib.parse
from datetime import datetime

def parse_vless(url):
    """解析 vless:// 链接"""
    # vless://uuid@server:port?params#name
    match = re.match(r'vless://([^@]+)@([^:]+):(\d+)\?(.*)#(.*)', url)
    if not match:
        return None

    uuid, server, port, params_str, name = match.groups()
    name = urllib.parse.unquote(name)
    params = urllib.parse.parse_qs(params_str)

    proxy = {
        'name': name,
        'type': 'vless',
        'server': server,
        'port': int(port),
        'uuid': uuid,
        'udp': True,
        'tls': params.get('security', ['none'])[0] in ['tls', 'reality'],
    }

    # 网络类型
    net_type = params.get('type', ['tcp'])[0]
    if net_type == 'ws':
        proxy['network'] = 'ws'
        proxy['ws-opts'] = {
            'path': urllib.parse.unquote(params.get('path', ['/'])[0]),
            'headers': {'Host': params.get('host', [server])[0]}
        }
    elif net_type == 'tcp':
        proxy['network'] = 'tcp'

    # TLS/Reality
    security = params.get('security', ['none'])[0]
    if security == 'tls':
        proxy['servername'] = params.get('sni', [server])[0]
        if params.get('insecure', ['0'])[0] == '1':
            proxy['skip-cert-verify'] = True
        # fingerprint
        fp = params.get('fp', [''])[0]
        if fp:
            proxy['client-fingerprint'] = fp
    elif security == 'reality':
        proxy['reality-opts'] = {
            'public-key': params.get('pbk', [''])[0],
            'short-id': params.get('sid', [''])[0],
        }
        proxy['servername'] = params.get('sni', [''])[0]
        # flow
        flow = params.get('flow', [''])[0]
        if flow:
            proxy['flow'] = flow
        # fingerprint
        fp = params.get('fp', [''])[0]
        if fp:
            proxy['client-fingerprint'] = fp

    return proxy

def parse_hysteria2(url):
    """解析 hysteria2:// 链接"""
    # hysteria2://password@server:port/?params#name
    match = re.match(r'hysteria2://([^@]+)@([^:]+):(\d+)/?\??(.*)#(.*)', url)
    if not match:
        return None

    password, server, port, params_str, name = match.groups()
    name = urllib.parse.unquote(name)
    params = urllib.parse.parse_qs(params_str) if params_str else {}

    proxy = {
        'name': name,
        'type': 'hysteria2',
        'server': server,
        'port': int(port),
        'password': password,
        'skip-cert-verify': params.get('insecure', ['0'])[0] == '1',
    }

    sni = params.get('sni', [''])[0]
    if sni:
        proxy['sni'] = sni

    # 多端口范围
    mport = params.get('mport', [''])[0]
    if mport and '-' in mport:
        proxy['ports'] = mport

    return proxy

def parse_vmess(url):
    """解析 vmess:// 链接"""
    # vmess://base64_json
    try:
        b64 = url.replace('vmess://', '')
        # 添加填充
        b64 += '=' * (4 - len(b64) % 4)
        data = json.loads(base64.b64decode(b64))

        proxy = {
            'name': data.get('ps', 'vmess'),
            'type': 'vmess',
            'server': data.get('add'),
            'port': int(data.get('port', 443)),
            'uuid': data.get('id'),
            'alterId': int(data.get('aid', 0)),
            'cipher': data.get('scy', 'auto'),
            'udp': True,
        }

        net = data.get('net', 'tcp')
        if net == 'ws':
            proxy['network'] = 'ws'
            proxy['ws-opts'] = {
                'path': data.get('path', '/'),
                'headers': {'Host': data.get('host', proxy['server'])}
            }

        tls = data.get('tls', '')
        if tls == 'tls':
            proxy['tls'] = True
            proxy['servername'] = data.get('sni', data.get('host', proxy['server']))

        return proxy
    except:
        return None

def parse_trojan(url):
    """解析 trojan:// 链接"""
    # trojan://password@server:port?sni=xxx#name
    match = re.match(r'trojan://([^@]+)@([^:]+):(\d+)(\?[^#]*)?#(.*)', url)
    if not match:
        return None

    password, server, port, params_str, name = match.groups()
    name = urllib.parse.unquote(name) if name else 'trojan'
    params = urllib.parse.parse_qs(params_str[1:]) if params_str else {}

    proxy = {
        'name': name,
        'type': 'trojan',
        'server': server,
        'port': int(port),
        'password': password,
        'udp': True,
        'skip-cert-verify': params.get('allowInsecure', ['0'])[0] == '1',
    }

    sni = params.get('sni', [''])[0]
    if sni:
        proxy['sni'] = sni

    return proxy

def parse_ss(url):
    """解析 ss:// 链接"""
    # ss://base64(method:password)@server:port#name
    # 或 ss://base64(method:password@server:port)#name
    try:
        url = url.replace('ss://', '')
        name = ''
        if '#' in url:
            url, name = url.split('#', 1)
            name = urllib.parse.unquote(name)

        if '@' in url:
            # 格式: method:password@server:port
            cred, server_part = url.rsplit('@', 1)
            if ':' in cred:
                method, password = cred.split(':', 1)
            else:
                cred = base64.urlsafe_b64decode(cred + '==').decode()
                method, password = cred.split(':', 1)
            server, port = server_part.rsplit(':', 1)
        else:
            # 纯 base64
            decoded = base64.urlsafe_b64decode(url + '==').decode()
            method, rest = decoded.split(':', 1)
            password, server_port = rest.rsplit('@', 1)
            server, port = server_port.rsplit(':', 1)

        return {
            'name': name or 'ss',
            'type': 'ss',
            'server': server,
            'port': int(port),
            'cipher': method,
            'password': password,
            'udp': True,
        }
    except:
        return None

def generate_config(proxies):
    """生成 mihomo 配置文件"""
    # 过滤无效代理
    proxies = [p for p in proxies if p is not None]

    if not proxies:
        return None

    # 获取代理名称列表
    proxy_names = [p['name'] for p in proxies]

    external_controller = os.environ.get("EXTERNAL_CONTROLLER", "127.0.0.1:9091")
    secret = os.environ.get("SECRET", "proxy123")

    config = f'''# Mihomo 配置文件
# 生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
# 代理数量: {len(proxies)}

# 基础设置
mixed-port: 7890
socks-port: 7891
port: 7892
allow-lan: true
bind-address: '*'
mode: rule
log-level: info
ipv6: false
external-controller: {external_controller}
external-ui: ui
secret: {json.dumps(secret, ensure_ascii=False)}

# TUN 设置（保持开启，其他项目依赖，勿关）
tun:
  enable: true
  device: Meta
  stack: gVisor
  dns-hijack:
    - '0.0.0.0:53'
  auto-route: true
  auto-detect-interface: true

# 域名嗅探：客户端以真实 IP 直连时通过 TLS SNI / HTTP Host 还原域名
sniffer:
  enable: true
  parse-pure-ip: true
  sniff:
    TLS:
      ports: [443, 8443]
    HTTP:
      ports: [80, 8080]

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
proxies:
'''

    # 添加代理配置
    for proxy in proxies:
        config += f"  - {json.dumps(proxy, ensure_ascii=False, indent=4).replace(chr(10), chr(10) + '    ')}\n"

    # 代理组
    config += f'''
# 代理组
proxy-groups:
  - name: '🚀 节点选择'
    type: select
    proxies:
      - '♻️ 自动选择'
      - '🔰 故障转移'
      - 'DIRECT'
{chr(10).join([f"      - '{name}'" for name in proxy_names[:10]])}
      # ... 更多节点

  - name: '♻️ 自动选择'
    type: url-test
    url: 'http://www.gstatic.com/generate_204'
    interval: 300
    tolerance: 50
    proxies:
{chr(10).join([f"      - '{name}'" for name in proxy_names])}

  - name: '🔰 故障转移'
    type: fallback
    url: 'http://www.gstatic.com/generate_204'
    interval: 300
    proxies:
{chr(10).join([f"      - '{name}'" for name in proxy_names])}

# 规则
rules:
  # 内网/AI 平台直连（放在所有代理规则之前）
  - DOMAIN-SUFFIX,openxlab.org.cn,DIRECT
  - DOMAIN-SUFFIX,intern-ai.org.cn,DIRECT
  # IP 兜底：discovery-api.intern-ai.org.cn 当前真实 IP（阿里云上海）
  - IP-CIDR,47.100.69.224/32,DIRECT,no-resolve
  # 股票行情 & 研报数据源（全部走直连）
  - DOMAIN-SUFFIX,sina.com.cn,DIRECT
  - DOMAIN-SUFFIX,sinajs.cn,DIRECT
  - DOMAIN-SUFFIX,eastmoney.com,DIRECT
  - DOMAIN-SUFFIX,sse.com.cn,DIRECT
  - DOMAIN-SUFFIX,szse.cn,DIRECT
  - DOMAIN-SUFFIX,gtimg.cn,DIRECT
  - DOMAIN-SUFFIX,finance.qq.com,DIRECT
  - DOMAIN-SUFFIX,10jqka.com.cn,DIRECT
  - DOMAIN-SUFFIX,baostock.com,DIRECT
  # 直连
  - DOMAIN-SUFFIX,cn,🚀 节点选择
  - DOMAIN-KEYWORD,baidu,🚀 节点选择
  - DOMAIN-KEYWORD,taobao,🚀 节点选择
  - DOMAIN-KEYWORD,alipay,🚀 节点选择
  - DOMAIN-KEYWORD,tmall,🚀 节点选择
  - DOMAIN-KEYWORD,jd.com,🚀 节点选择

  # 代理
  - DOMAIN-SUFFIX,google.com,🚀 节点选择
  - DOMAIN-SUFFIX,googleapis.com,🚀 节点选择
  - DOMAIN-SUFFIX,youtube.com,🚀 节点选择
  - DOMAIN-SUFFIX,ytimg.com,🚀 节点选择
  - DOMAIN-SUFFIX,github.com,🚀 节点选择
  - DOMAIN-SUFFIX,githubusercontent.com,🚀 节点选择
  - DOMAIN-SUFFIX,twitter.com,🚀 节点选择
  - DOMAIN-SUFFIX,x.com,🚀 节点选择
  - DOMAIN-SUFFIX,telegram.org,🚀 节点选择
  - DOMAIN-SUFFIX,t.me,🚀 节点选择
  - DOMAIN-SUFFIX,openai.com,🚀 节点选择
  - DOMAIN-SUFFIX,anthropic.com,🚀 节点选择
  - DOMAIN-SUFFIX,claude.ai,🚀 节点选择
  - DOMAIN-KEYWORD,google,🚀 节点选择
  - DOMAIN-KEYWORD,facebook,🚀 节点选择
  - DOMAIN-KEYWORD,instagram,🚀 节点选择
  - DOMAIN-KEYWORD,twitter,🚀 节点选择

  # GeoIP
  - GEOIP,LAN,DIRECT
  - GEOIP,CN,🚀 节点选择

  # 兜底
  - MATCH,🚀 节点选择
'''

    return config

def main():
    if len(sys.argv) != 3:
        print("用法: convert-subscription.py <输入文件> <输出文件>")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = sys.argv[2]

    # 读取订阅内容
    with open(input_file, 'r', encoding='utf-8') as f:
        content = f.read().strip()

    # 尝试 base64 解码
    try:
        # 检查是否已经是明文
        if content.startswith('vless://') or content.startswith('vmess://') or content.startswith('hysteria2://'):
            lines = content.split('\n')
        else:
            # 尝试 base64 解码
            decoded = base64.b64decode(content).decode('utf-8')
            lines = decoded.split('\n')
    except:
        lines = content.split('\n')

    # 解析代理
    proxies = []
    for line in lines:
        line = line.strip()
        if not line:
            continue

        try:
            if line.startswith('vless://'):
                proxy = parse_vless(line)
            elif line.startswith('hysteria2://'):
                proxy = parse_hysteria2(line)
            elif line.startswith('vmess://'):
                proxy = parse_vmess(line)
            elif line.startswith('trojan://'):
                proxy = parse_trojan(line)
            elif line.startswith('ss://'):
                proxy = parse_ss(line)
            else:
                continue

            if proxy:
                proxies.append(proxy)
                print(f"解析: {proxy['name']}")
        except Exception as e:
            print(f"解析失败: {line[:50]}... - {e}")

    print(f"\n共解析 {len(proxies)} 个代理节点")

    # 生成配置
    config = generate_config(proxies)
    if config:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(config)
        print(f"配置已保存: {output_file}")
    else:
        print("错误: 无法生成配置")
        sys.exit(1)

if __name__ == '__main__':
    main()
