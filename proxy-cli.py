#!/usr/bin/env python3
"""
Mihomo 代理节点管理工具
交互式命令行工具，支持节点列表、测速、切换、订阅更新等功能
"""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

# API 基础地址
API_URL = "http://127.0.0.1:9090"
API_SECRET = "proxy123"  # 与 config.yaml 中的 secret 一致

# 主代理组名称
MAIN_SELECTOR = "🚀 节点选择"
AUTO_SELECTOR = "♻️ 自动选择"

# 测速配置
DELAY_TIMEOUT = 5000  # 毫秒
DELAY_URL = "http://www.gstatic.com/generate_204"

# 项目路径（自动检测）
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
PID_FILE = os.path.join(PROJECT_DIR, "mihomo.pid")


def api_request(path, method="GET", data=None):
    """发送 API 请求"""
    url = f"{API_URL}{path}"
    headers = {"Content-Type": "application/json"}
    if API_SECRET:
        headers["Authorization"] = f"Bearer {API_SECRET}"

    try:
        if data:
            data = json.dumps(data).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=10) as response:
            if response.status == 204:
                return {}
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 400:
            try:
                error_body = json.loads(e.read().decode("utf-8"))
                return {"error": error_body.get("error", "Unknown error")}
            except:
                return {"error": f"HTTP {e.code}"}
        return {"error": f"HTTP {e.code}"}
    except urllib.error.URLError:
        return {"error": "无法连接到 mihomo API，请确认服务是否运行"}
    except Exception as e:
        return {"error": str(e)}


def get_proxies():
    """获取所有代理信息"""
    result = api_request("/proxies")
    if "error" in result:
        return result

    proxies = result.get("proxies", {})
    return proxies


def get_proxy_nodes():
    """获取所有可用节点（过滤流量信息等非节点）"""
    proxies = get_proxies()
    if "error" in proxies:
        return proxies

    # 获取自动选择组的所有节点
    auto_group = proxies.get(AUTO_SELECTOR, {})
    all_nodes = auto_group.get("all", [])

    # 过滤掉非真实节点（流量信息、到期时间等）
    nodes = []
    for name in all_nodes:
        # 跳过特殊节点
        if name in ["DIRECT", "REJECT"]:
            continue
        # 跳过流量信息节点
        if name.startswith("剩余流量") or name.startswith("套餐到期"):
            continue
        # 跳过代理组
        if name in proxies and proxies[name].get("type") in ["Selector", "URLTest", "Fallback"]:
            continue
        nodes.append(name)

    return nodes


def get_current_proxy():
    """获取当前选中的节点"""
    proxies = get_proxies()
    if "error" in proxies:
        return proxies

    # 首先检查主选择器
    selector = proxies.get(MAIN_SELECTOR, {})
    main_now = selector.get("now", "未知")

    # 如果主选择器指向自动选择组，获取自动选择组的当前节点
    if main_now == AUTO_SELECTOR:
        auto_group = proxies.get(AUTO_SELECTOR, {})
        return auto_group.get("now", "未知")

    return main_now


def test_delay(proxy_name):
    """测试单个节点延迟"""
    encoded_name = urllib.parse.quote(proxy_name, safe="")
    path = f"/proxies/{encoded_name}/delay?timeout={DELAY_TIMEOUT}&url={DELAY_URL}"
    result = api_request(path)

    if "error" in result:
        return None

    return result.get("delay")


def test_all_delays(nodes):
    """并发测试所有节点延迟"""
    delays = {}

    def test_node(name):
        delay = test_delay(name)
        return name, delay

    with ThreadPoolExecutor(max_workers=20) as executor:
        futures = {executor.submit(test_node, name): name for name in nodes}

        for future in as_completed(futures):
            name, delay = future.result()
            delays[name] = delay

    return delays


def select_proxy(proxy_name):
    """切换到指定节点"""
    # 切换自动选择组的当前节点
    encoded_selector = urllib.parse.quote(AUTO_SELECTOR, safe="")
    result = api_request(f"/proxies/{encoded_selector}", "PUT", {"name": proxy_name})

    if "error" in result:
        return False, result["error"]

    # 同时确保主选择器指向自动选择组
    encoded_main = urllib.parse.quote(MAIN_SELECTOR, safe="")
    main_result = api_request(f"/proxies/{encoded_main}", "PUT", {"name": AUTO_SELECTOR})

    return True, None


def get_service_status():
    """获取服务状态"""
    # 检查进程
    pid = None
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, "r") as f:
                pid = f.read().strip()
        except:
            pass

    # 检查进程是否运行
    running = False
    if pid:
        try:
            os.kill(int(pid), 0)
            running = True
        except:
            pass

    # 尝试通过 systemctl 检查
    try:
        result = subprocess.run(
            ["systemctl", "is-active", "mihomo"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            running = True
    except:
        pass

    return running, pid


def get_proxy_mode():
    """获取当前代理模式（代理/直连）"""
    current = get_current_proxy()
    if current == "DIRECT":
        return "直连"
    return "代理"


def toggle_proxy():
    """切换代理/直连模式"""
    current = get_current_proxy()
    main_selector = get_main_selector_now()

    if main_selector == "DIRECT":
        # 切换到代理模式，使用自动选择
        encoded_selector = urllib.parse.quote(MAIN_SELECTOR, safe="")
        result = api_request(f"/proxies/{encoded_selector}", "PUT", {"name": AUTO_SELECTOR})
        if "error" in result:
            return False, result["error"]
        return True, "代理"
    else:
        # 切换到直连
        encoded_selector = urllib.parse.quote(MAIN_SELECTOR, safe="")
        result = api_request(f"/proxies/{encoded_selector}", "PUT", {"name": "DIRECT"})
        if "error" in result:
            return False, result["error"]
        return True, "直连"


def get_main_selector_now():
    """获取主选择器当前选项"""
    proxies = get_proxies()
    if "error" in proxies:
        return "未知"

    selector = proxies.get(MAIN_SELECTOR, {})
    return selector.get("now", "未知")


def update_subscription():
    """更新订阅"""
    script_path = os.path.join(PROJECT_DIR, "scripts", "update-subscription.sh")

    if not os.path.exists(script_path):
        return False, "订阅更新脚本不存在"

    try:
        result = subprocess.run(
            [script_path],
            capture_output=True,
            text=True,
            timeout=120
        )

        if result.returncode == 0:
            # 重启服务
            subprocess.run(["systemctl", "restart", "mihomo"], timeout=30)
            return True, result.stdout
        else:
            return False, result.stderr or "更新失败"
    except subprocess.TimeoutExpired:
        return False, "更新超时"
    except Exception as e:
        return False, str(e)


def print_header(title):
    """打印标题头"""
    print("━" * 60)
    print(f"  {title}")
    print("━" * 60)


def print_table_row(index, delay, name, current=None):
    """打印表格行"""
    # 延迟显示
    if delay is None:
        delay_str = "timeout"
        delay_color = ""
    elif delay > 500:
        delay_str = f"{delay}ms"
        delay_color = ""
    else:
        delay_str = f"{delay}ms ✓"
        delay_color = ""

    # 当前节点标记
    current_mark = " ←" if name == current else ""

    print(f"[{index:2d}]  {delay_str:10s} {name}{current_mark}")


def cmd_list(args):
    """列出所有节点并测速"""
    print("正在获取节点列表...")

    nodes = get_proxy_nodes()
    if isinstance(nodes, dict) and "error" in nodes:
        print(f"错误: {nodes['error']}")
        return 1

    if not nodes:
        print("未找到任何节点")
        return 1

    current = get_current_proxy()

    print(f"正在测速 ({len(nodes)} 个节点)，请稍候...")

    delays = test_all_delays(nodes)

    # 按延迟排序（timeout 排最后）
    sorted_nodes = sorted(
        nodes,
        key=lambda x: (delays.get(x) is None, delays.get(x) or 99999)
    )

    print_header("节点列表")

    # 统计可用节点
    available = sum(1 for d in delays.values() if d is not None)

    for i, name in enumerate(sorted_nodes, 1):
        print_table_row(i, delays.get(name), name, current)

    print("━" * 60)
    print(f"当前节点: {current}")
    print(f"可用节点: {available}/{len(nodes)}")

    return 0


def cmd_select(args):
    """选择指定节点（先显示列表再选择）"""
    print("正在获取节点列表...")

    nodes = get_proxy_nodes()
    if isinstance(nodes, dict) and "error" in nodes:
        print(f"错误: {nodes['error']}")
        return 1

    if not nodes:
        print("未找到任何节点")
        return 1

    current = get_current_proxy()

    print(f"正在测速 ({len(nodes)} 个节点)，请稍候...")

    delays = test_all_delays(nodes)

    # 按延迟排序（timeout 排最后）
    sorted_nodes = sorted(
        nodes,
        key=lambda x: (delays.get(x) is None, delays.get(x) or 99999)
    )

    print_header("节点列表")

    # 统计可用节点
    available = sum(1 for d in delays.values() if d is not None)

    for i, name in enumerate(sorted_nodes, 1):
        print_table_row(i, delays.get(name), name, current)

    print("━" * 60)
    print(f"当前节点: {current}")
    print(f"可用节点: {available}/{len(nodes)}")

    # 解析序号参数或交互输入
    if args.index:
        try:
            index = int(args.index)
            if index < 1 or index > len(sorted_nodes):
                print(f"\n错误: 序号必须在 1-{len(sorted_nodes)} 之间")
                return 1
        except ValueError:
            print("\n错误: 请输入有效的数字序号")
            return 1
    else:
        # 交互式输入
        print()
        try:
            choice = input("请输入节点编号 (回车取消): ").strip()
            if not choice:
                print("已取消")
                return 0
            index = int(choice)
            if index < 1 or index > len(sorted_nodes):
                print(f"错误: 序号必须在 1-{len(sorted_nodes)} 之间")
                return 1
        except ValueError:
            print("错误: 请输入有效的数字序号")
            return 1
        except KeyboardInterrupt:
            print("\n已取消")
            return 0

    proxy_name = sorted_nodes[index - 1]
    print(f"\n正在切换到: {proxy_name}")
    success, error = select_proxy(proxy_name)

    if success:
        print(f"✓ 已切换到: {proxy_name}")
        return 0
    else:
        print(f"✗ 切换失败: {error}")
        return 1


def cmd_auto(args):
    """自动选择最快节点"""
    print("正在测速并选择最快节点...")

    nodes = get_proxy_nodes()
    if isinstance(nodes, dict) and "error" in nodes:
        print(f"错误: {nodes['error']}")
        return 1

    if not nodes:
        print("未找到任何节点")
        return 1

    delays = test_all_delays(nodes)

    # 找出最快节点
    fastest = None
    fastest_delay = None

    for name, delay in delays.items():
        if delay is not None:
            if fastest_delay is None or delay < fastest_delay:
                fastest = name
                fastest_delay = delay

    if not fastest:
        print("✗ 没有可用节点")
        return 1

    print(f"正在切换到最快节点: {fastest}")
    success, error = select_proxy(fastest)

    if success:
        print(f"✓ 已自动选择最快节点: {fastest} ({fastest_delay}ms)")
        return 0
    else:
        print(f"✗ 切换失败: {error}")
        return 1


def cmd_status(args):
    """显示当前状态"""
    running, pid = get_service_status()
    current = get_current_proxy()
    mode = get_proxy_mode()

    print_header("服务状态")

    if running:
        pid_str = f"运行中 (PID: {pid})" if pid else "运行中"
        print(f"服务状态: {pid_str}")
    else:
        print("服务状态: 未运行")

    print(f"当前节点: {current}")
    print(f"代理模式: {mode}")
    print(f"HTTP 代理: http://127.0.0.1:7890")
    print(f"SOCKS 代理: socks5://127.0.0.1:7891")

    print("━" * 60)

    return 0


def cmd_toggle(args):
    """切换代理/直连模式"""
    success, result = toggle_proxy()

    if success:
        print(f"✓ 已切换到{result}模式")
        return 0
    else:
        print(f"✗ 切换失败: {result}")
        return 1


def cmd_switch(args):
    """交互式切换节点：列出节点 -> 选择数字 -> 切换"""
    print("正在获取节点列表...")

    nodes = get_proxy_nodes()
    if isinstance(nodes, dict) and "error" in nodes:
        print(f"错误: {nodes['error']}")
        return 1

    if not nodes:
        print("未找到任何节点")
        return 1

    current = get_current_proxy()

    print(f"正在测速 ({len(nodes)} 个节点)，请稍候...")

    delays = test_all_delays(nodes)

    # 按延迟排序（timeout 排最后）
    sorted_nodes = sorted(
        nodes,
        key=lambda x: (delays.get(x) is None, delays.get(x) or 99999)
    )

    print_header("节点列表")

    # 统计可用节点
    available = sum(1 for d in delays.values() if d is not None)

    for i, name in enumerate(sorted_nodes, 1):
        print_table_row(i, delays.get(name), name, current)

    print("━" * 60)
    print(f"当前节点: {current}")
    print(f"可用节点: {available}/{len(nodes)}")

    # 交互式选择
    print()
    try:
        choice = input("请输入节点编号 (回车取消): ").strip()
        if not choice:
            print("已取消")
            return 0

        index = int(choice)
        if index < 1 or index > len(sorted_nodes):
            print(f"错误: 序号必须在 1-{len(sorted_nodes)} 之间")
            return 1

        proxy_name = sorted_nodes[index - 1]
        print(f"正在切换到: {proxy_name}")
        success, error = select_proxy(proxy_name)

        if success:
            print(f"✓ 已切换到: {proxy_name}")
            return 0
        else:
            print(f"✗ 切换失败: {error}")
            return 1

    except ValueError:
        print("错误: 请输入有效的数字序号")
        return 1
    except KeyboardInterrupt:
        print("\n已取消")
        return 0


def cmd_update(args):
    """更新订阅"""
    print("正在更新订阅...")

    success, message = update_subscription()

    if success:
        # 统计节点数
        nodes = get_proxy_nodes()
        count = len(nodes) if not isinstance(nodes, dict) else 0
        print(f"✓ 订阅更新成功，共 {count} 个节点")
        return 0
    else:
        print(f"✗ 订阅更新失败: {message}")
        return 1


def main():
    parser = argparse.ArgumentParser(
        description="Mihomo 代理节点管理工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s switch           交互式切换节点（推荐）
  %(prog)s list             列出所有节点并测速
  %(prog)s select 3         选择第 3 个节点
  %(prog)s auto             自动选择最快节点
  %(prog)s status           查看当前状态
  %(prog)s toggle           切换代理/直连模式
  %(prog)s update           更新订阅
"""
    )

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # list 命令
    subparsers.add_parser("list", help="列出所有节点并测速")

    # select 命令
    select_parser = subparsers.add_parser("select", help="选择指定节点（可指定序号或交互选择）")
    select_parser.add_argument("index", nargs="?", help="节点序号（可选，不填则交互选择）")

    # auto 命令
    subparsers.add_parser("auto", help="自动选择最快节点")

    # switch 命令
    subparsers.add_parser("switch", help="交互式切换节点（推荐）")

    # status 命令
    subparsers.add_parser("status", help="查看当前状态")

    # toggle 命令
    subparsers.add_parser("toggle", help="切换代理/直连模式")

    # update 命令
    subparsers.add_parser("update", help="更新订阅")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    commands = {
        "list": cmd_list,
        "select": cmd_select,
        "auto": cmd_auto,
        "switch": cmd_switch,
        "status": cmd_status,
        "toggle": cmd_toggle,
        "update": cmd_update,
    }

    return commands[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
