#!/usr/bin/env python3
"""
Mihomo 9090 Web UI 反向代理 & 多订阅管理服务

功能:
1. 监听 9090 端口，将所有原有 Mihomo UI / REST API / WebSocket 透明转发到内部 Mihomo API (默认 127.0.0.1:9091)
2. 动态向 MetaCubeXD (/ui/) HTML 注入轻量订阅管理脚本 (/_sub/ui.js)，升级 UI 面板不丢失功能
3. 提供受 Mihomo secret 保护的多订阅管理、切换与更新接口 (/_sub/api/subscriptions/*)
   - 所有接口绝不回显原始订阅 URL
   - 安全更新流程: 下载到临时文件 -> 转换配置 -> mihomo -t 校验 -> 原子替换 -> Mihomo API 热重载
"""

import argparse
import asyncio
import hmac
import json
import os
import re
import secrets
import shutil
import signal
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_DIR / "config"
CONFIG_FILE = CONFIG_DIR / "config.yaml"
SUBSCRIPTION_FILE = CONFIG_DIR / "subscription.txt"
SUBSCRIPTIONS_STORE_FILE = CONFIG_DIR / "subscriptions.json"
RAW_FILE = CONFIG_DIR / "subscription_raw.txt"
CONVERTER_SCRIPT = PROJECT_DIR / "scripts" / "convert-subscription.py"
MIHOMO_BIN = PROJECT_DIR / "bin" / "mihomo"
UI_JS_FILE = PROJECT_DIR / "scripts" / "sub-ui.js"

HTML_INJECT_TAG = b'<script src="/_sub/ui.js" defer></script>'
MAX_HEADER_BYTES = 65536
MAX_API_BODY_BYTES = 1024 * 1024  # 1MB


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_mihomo_secret() -> str:
    """从 config.yaml 读取当前 secret，不存在则回退到环境变量 SECRET"""
    if CONFIG_FILE.exists():
        try:
            with CONFIG_FILE.open("r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    m = re.match(r"^\s*secret\s*:\s*(.+?)\s*$", line)
                    if m:
                        val = m.group(1).strip()
                        if (val.startswith('"') and '"' in val[1:]) or (
                            val.startswith("'") and "'" in val[1:]
                        ):
                            q = val[0]
                            val = val[1 : val.index(q, 1)]
                        else:
                            val = val.split("#", 1)[0].strip()
                        return val
        except Exception:
            pass
    return os.environ.get("SECRET", "")


def get_config_meta() -> tuple[str, int | None]:
    updated_at = ""
    proxy_count = None
    if CONFIG_FILE.exists():
        try:
            mtime = CONFIG_FILE.stat().st_mtime
            updated_at = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
            with CONFIG_FILE.open("r", encoding="utf-8", errors="ignore") as f:
                for _ in range(15):
                    line = f.readline()
                    if not line:
                        break
                    m = re.search(r"代理数量:\s*(\d+)", line)
                    if m:
                        proxy_count = int(m.group(1))
                        break
        except Exception:
            pass
    return updated_at, proxy_count


def get_saved_subscription_url() -> str:
    if SUBSCRIPTION_FILE.exists():
        try:
            for line in SUBSCRIPTION_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if line:
                    return line
        except Exception:
            pass
    return ""


def validate_sub_url(url: str) -> str | None:
    if not url:
        return "订阅链接不能为空"
    if not (url.startswith("http://") or url.startswith("https://")) or any(
        ch in url for ch in ("\r", "\n", " ", "\t")
    ):
        return "订阅链接格式无效（必须以 http:// 或 https:// 开头且不含空白字符）"
    return None


def validate_sub_name(name: str) -> str | None:
    if not name:
        return "订阅名称不能为空"
    if len(name) > 64:
        return "订阅名称不能超过 64 个字符"
    return None


def save_subscriptions_store(store: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = CONFIG_DIR / f".subscriptions.{os.getpid()}.{secrets.token_hex(4)}.tmp"
    tmp_path.write_text(json.dumps(store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, SUBSCRIPTIONS_STORE_FILE)


def load_subscriptions_store() -> dict:
    """读取多订阅存储；首次使用时自动从 config/subscription.txt 迁移"""
    if SUBSCRIPTIONS_STORE_FILE.exists():
        try:
            data = json.loads(SUBSCRIPTIONS_STORE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("items"), list):
                items = [x for x in data["items"] if isinstance(x, dict) and x.get("id") and x.get("url")]
                active_id = str(data.get("active_id", "") or "")
                if items and not any(x["id"] == active_id for x in items):
                    active_id = items[0]["id"]
                return {"active_id": active_id, "items": items}
        except Exception as e:
            log(f"读取 subscriptions.json 失败，尝试回退迁移: {e}")

    legacy_url = get_saved_subscription_url()
    updated_at, proxy_count = get_config_meta()
    items = []
    active_id = ""
    if legacy_url:
        active_id = "default"
        items.append(
            {
                "id": active_id,
                "name": "默认订阅",
                "url": legacy_url,
                "created_at": updated_at or now_str(),
                "updated_at": updated_at,
                "proxy_count": proxy_count,
            }
        )
    store = {"active_id": active_id, "items": items}
    try:
        save_subscriptions_store(store)
    except Exception as e:
        log(f"初始化 subscriptions.json 失败: {e}")
    return store


def sanitize_item(item: dict, active_id: str) -> dict:
    """脱敏订阅项：绝不返回 url"""
    return {
        "id": item.get("id", ""),
        "name": item.get("name", ""),
        "active": item.get("id") == active_id,
        "created_at": item.get("created_at", ""),
        "updated_at": item.get("updated_at", ""),
        "proxy_count": item.get("proxy_count"),
    }


def build_subscriptions_payload(updating: bool) -> dict:
    store = load_subscriptions_store()
    active_id = store["active_id"]
    items = store["items"]
    active_item = next((x for x in items if x["id"] == active_id), None)
    cfg_updated, cfg_count = get_config_meta()
    return {
        "active_id": active_id,
        "active_name": active_item["name"] if active_item else "",
        "configured": bool(items),
        "updated_at": (active_item.get("updated_at") if active_item else "") or cfg_updated,
        "proxy_count": active_item.get("proxy_count") if (active_item and active_item.get("proxy_count") is not None) else cfg_count,
        "updating": updating,
        "items": [sanitize_item(x, active_id) for x in items],
    }


def check_auth(headers_dict: dict, query_params: dict) -> bool:
    secret = get_mihomo_secret()
    if not secret:
        return True
    auth = headers_dict.get("authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth[7:].strip()
        if hmac.compare_digest(token, secret):
            return True
    token_q = query_params.get("token", [""])[0]
    if token_q and hmac.compare_digest(token_q, secret):
        return True
    return False


def format_http_response(
    status_code: int,
    reason: str,
    body: bytes,
    content_type: str = "application/json; charset=utf-8",
    extra_headers: list | None = None,
) -> bytes:
    lines = [
        f"HTTP/1.1 {status_code} {reason}",
        f"Content-Type: {content_type}",
        f"Content-Length: {len(body)}",
        "Access-Control-Allow-Origin: *",
        "Access-Control-Allow-Methods: GET, POST, PATCH, DELETE, OPTIONS",
        "Access-Control-Allow-Headers: Authorization, Content-Type",
        "Cache-Control: no-store",
        "Connection: close",
    ]
    if extra_headers:
        lines.extend(extra_headers)
    head = ("\r\n".join(lines) + "\r\n\r\n").encode("utf-8")
    return head + body


def json_response(status_code: int, reason: str, payload: dict) -> bytes:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return format_http_response(status_code, reason, body)


async def read_http_head(reader: asyncio.StreamReader, timeout: float = 30.0) -> bytes | None:
    try:
        data = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=timeout)
        if len(data) > MAX_HEADER_BYTES:
            return None
        return data
    except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError, ConnectionError):
        return None


def parse_request_head(raw_head: bytes):
    text = raw_head[:-4].decode("iso-8859-1")
    lines = text.split("\r\n")
    if not lines:
        return None
    parts = lines[0].split(" ", 2)
    if len(parts) != 3:
        return None
    method, target, version = parts
    headers = []
    headers_lower = {}
    for line in lines[1:]:
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k_s = k.strip()
        v_s = v.strip()
        headers.append((k_s, v_s))
        headers_lower[k_s.lower()] = v_s
    return method, target, version, headers, headers_lower


def parse_response_head(raw_head: bytes):
    text = raw_head[:-4].decode("iso-8859-1")
    lines = text.split("\r\n")
    if not lines:
        return None
    parts = lines[0].split(" ", 2)
    if len(parts) < 2:
        return None
    version = parts[0]
    try:
        status_code = int(parts[1])
    except ValueError:
        return None
    reason = parts[2] if len(parts) > 2 else ""
    headers = []
    headers_lower = {}
    for line in lines[1:]:
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k_s = k.strip()
        v_s = v.strip()
        headers.append((k_s, v_s))
        headers_lower[k_s.lower()] = v_s
    return version, status_code, reason, headers, headers_lower


async def read_request_body(reader: asyncio.StreamReader, headers_lower: dict, max_bytes: int) -> bytes:
    te = headers_lower.get("transfer-encoding", "").lower()
    if "chunked" in te:
        chunks = bytearray()
        while True:
            size_line = await asyncio.wait_for(reader.readline(), timeout=15.0)
            if not size_line:
                break
            size = int(size_line.strip().split(b";", 1)[0], 16)
            if size == 0:
                await asyncio.wait_for(reader.readuntil(b"\r\n"), timeout=15.0)
                break
            if len(chunks) + size > max_bytes:
                raise ValueError("Request body too large")
            chunk = await asyncio.wait_for(reader.readexactly(size), timeout=15.0)
            chunks.extend(chunk)
            await asyncio.wait_for(reader.readexactly(2), timeout=15.0)
        return bytes(chunks)

    cl = headers_lower.get("content-length")
    if not cl:
        return b""
    length = int(cl)
    if length < 0 or length > max_bytes:
        raise ValueError("Invalid or too large Content-Length")
    if length == 0:
        return b""
    return await asyncio.wait_for(reader.readexactly(length), timeout=30.0)


async def read_response_body_full(reader: asyncio.StreamReader, headers_lower: dict) -> bytes:
    te = headers_lower.get("transfer-encoding", "").lower()
    if "chunked" in te:
        chunks = bytearray()
        while True:
            size_line = await asyncio.wait_for(reader.readline(), timeout=15.0)
            if not size_line:
                break
            size_str = size_line.strip().split(b";", 1)[0]
            if not size_str:
                continue
            size = int(size_str, 16)
            if size == 0:
                break
            chunk = await asyncio.wait_for(reader.readexactly(size), timeout=15.0)
            chunks.extend(chunk)
            await asyncio.wait_for(reader.readexactly(2), timeout=15.0)
        return bytes(chunks)

    cl = headers_lower.get("content-length")
    if cl is not None:
        length = int(cl)
        if length == 0:
            return b""
        return await asyncio.wait_for(reader.readexactly(length), timeout=30.0)

    return await asyncio.wait_for(reader.read(), timeout=30.0)


async def pipe_stream(src: asyncio.StreamReader, dst: asyncio.StreamWriter) -> None:
    try:
        while True:
            data = await src.read(65536)
            if not data:
                break
            dst.write(data)
            await dst.drain()
    except (ConnectionError, asyncio.CancelledError, OSError):
        pass


async def forward_request_body(
    client_reader: asyncio.StreamReader,
    upstream_writer: asyncio.StreamWriter,
    headers_lower: dict,
) -> None:
    te = headers_lower.get("transfer-encoding", "").lower()
    if "chunked" in te:
        while True:
            size_line = await asyncio.wait_for(client_reader.readline(), timeout=30.0)
            if not size_line:
                break
            upstream_writer.write(size_line)
            size = int(size_line.strip().split(b";", 1)[0], 16)
            if size == 0:
                while True:
                    trailer = await asyncio.wait_for(client_reader.readline(), timeout=30.0)
                    upstream_writer.write(trailer)
                    if trailer in (b"\r\n", b"\n", b""):
                        break
                await upstream_writer.drain()
                break
            remaining = size + 2
            while remaining > 0:
                chunk = await asyncio.wait_for(
                    client_reader.read(min(65536, remaining)), timeout=30.0
                )
                if not chunk:
                    raise ConnectionError("Unexpected EOF in chunked body")
                upstream_writer.write(chunk)
                remaining -= len(chunk)
            await upstream_writer.drain()
        return

    cl = headers_lower.get("content-length")
    if not cl:
        return
    remaining = int(cl)
    while remaining > 0:
        chunk = await asyncio.wait_for(
            client_reader.read(min(65536, remaining)), timeout=30.0
        )
        if not chunk:
            break
        upstream_writer.write(chunk)
        await upstream_writer.drain()
        remaining -= len(chunk)


async def run_cmd(cmd: list[str], env: dict | None = None, timeout: float = 60.0) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.communicate()
        return -1, "", f"命令执行超时 ({timeout}s)"
    return (
        proc.returncode if proc.returncode is not None else -1,
        stdout_b.decode("utf-8", errors="replace"),
        stderr_b.decode("utf-8", errors="replace"),
    )


async def is_local_proxy_open(host: str = "127.0.0.1", port: int = 7890) -> bool:
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=1.5)
        writer.close()
        await writer.wait_closed()
        return True
    except Exception:
        return False


async def download_subscription(url: str, out_path: Path, mode: str) -> tuple[bool, str, str]:
    """下载订阅内容，支持 auto / direct / proxy 三种模式，错误信息自动脱敏"""
    base_cmd = [
        "curl",
        "-fsSL",
        "--connect-timeout",
        "15",
        "--max-time",
        "45",
        "-A",
        "v2rayN/6.31",
        "-o",
        str(out_path),
    ]

    attempts: list[tuple[str, list[str]]] = []
    if mode == "direct":
        attempts.append(("直连", base_cmd + ["--noproxy", "*", url]))
    elif mode == "proxy":
        attempts.append(("代理(7890)", base_cmd + ["-x", "http://127.0.0.1:7890", url]))
    else:
        if await is_local_proxy_open():
            attempts.append(("代理(7890)", base_cmd + ["-x", "http://127.0.0.1:7890", url]))
            attempts.append(("直连", base_cmd + ["--noproxy", "*", url]))
        else:
            attempts.append(("直连", base_cmd + ["--noproxy", "*", url]))
            attempts.append(("代理(7890)", base_cmd + ["-x", "http://127.0.0.1:7890", url]))

    errors = []
    for label, cmd in attempts:
        rc, _, err = await run_cmd(cmd, timeout=50.0)
        if rc == 0 and out_path.exists() and out_path.stat().st_size > 0:
            return True, label, ""
        safe_err = (err.strip() or f"exit {rc}").replace(url, "<subscription-url>")
        errors.append(f"{label}失败: {safe_err}")
        if out_path.exists():
            try:
                out_path.unlink()
            except OSError:
                pass

    return False, "", "；".join(errors)


def hot_reload_mihomo(upstream_host: str, upstream_port: int, secret: str) -> tuple[bool, str]:
    api_url = f"http://{upstream_host}:{upstream_port}/configs?force=true"
    payload = json.dumps({"path": str(CONFIG_FILE)}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if secret:
        headers["Authorization"] = f"Bearer {secret}"
    req = urllib.request.Request(api_url, data=payload, headers=headers, method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status in (200, 204):
                return True, ""
            return False, f"HTTP {resp.status}"
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return False, f"HTTP {e.code}: {body}"
    except Exception as e:
        return False, str(e)


class UIProxyServer:
    def __init__(self, listen_host: str, listen_port: int, upstream_host: str, upstream_port: int):
        self.listen_host = listen_host
        self.listen_port = listen_port
        self.upstream_host = upstream_host
        self.upstream_port = upstream_port
        self.update_lock = asyncio.Lock()
        self.active_writers: set[asyncio.StreamWriter] = set()

    def close_all_clients(self) -> None:
        for w in list(self.active_writers):
            try:
                w.close()
            except Exception:
                pass

    async def handle_client(
        self, client_reader: asyncio.StreamReader, client_writer: asyncio.StreamWriter
    ) -> None:
        self.active_writers.add(client_writer)
        try:
            raw_head = await read_http_head(client_reader)
            if not raw_head:
                return
            parsed = parse_request_head(raw_head)
            if not parsed:
                client_writer.write(json_response(400, "Bad Request", {"error": "Malformed HTTP request"}))
                await client_writer.drain()
                return

            method, target, version, headers, headers_lower = parsed
            split_url = urllib.parse.urlsplit(target)
            path = split_url.path
            query_params = urllib.parse.parse_qs(split_url.query)

            if path.startswith("/_sub/"):
                await self.handle_sub_route(
                    method, path, query_params, headers_lower, client_reader, client_writer
                )
                return

            await self.proxy_to_upstream(
                method, target, version, path, headers, headers_lower, raw_head, client_reader, client_writer
            )
        except Exception as e:
            log(f"请求处理异常: {e}")
        finally:
            self.active_writers.discard(client_writer)
            try:
                client_writer.close()
                await client_writer.wait_closed()
            except Exception:
                pass

    async def parse_json_body(self, client_reader: asyncio.StreamReader, headers_lower: dict) -> dict:
        raw_body = await read_request_body(client_reader, headers_lower, MAX_API_BODY_BYTES)
        body = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        if not isinstance(body, dict):
            raise ValueError("JSON body must be an object")
        return body

    async def handle_sub_route(
        self,
        method: str,
        path: str,
        query_params: dict,
        headers_lower: dict,
        client_reader: asyncio.StreamReader,
        client_writer: asyncio.StreamWriter,
    ) -> None:
        if method == "OPTIONS":
            client_writer.write(format_http_response(204, "No Content", b""))
            await client_writer.drain()
            return

        if path == "/_sub/ui.js" and method == "GET":
            if not UI_JS_FILE.exists():
                client_writer.write(json_response(404, "Not Found", {"error": "ui.js not found"}))
            else:
                js_bytes = UI_JS_FILE.read_bytes()
                client_writer.write(
                    format_http_response(
                        200,
                        "OK",
                        js_bytes,
                        content_type="application/javascript; charset=utf-8",
                    )
                )
            await client_writer.drain()
            return

        if not check_auth(headers_lower, query_params):
            client_writer.write(json_response(401, "Unauthorized", {"error": "认证失败，请检查面板密钥"}))
            await client_writer.drain()
            return

        # GET /_sub/api/subscriptions 或兼容旧路径 GET /_sub/api/subscription
        if path in ("/_sub/api/subscriptions", "/_sub/api/subscription") and method == "GET":
            payload = build_subscriptions_payload(self.update_lock.locked())
            client_writer.write(json_response(200, "OK", payload))
            await client_writer.drain()
            return

        # POST /_sub/api/subscriptions - 新增订阅（可选立即切换并拉取）
        if path == "/_sub/api/subscriptions" and method == "POST":
            try:
                body = await self.parse_json_body(client_reader, headers_lower)
            except Exception as e:
                client_writer.write(json_response(400, "Bad Request", {"error": f"无效的请求体: {e}"}))
                await client_writer.drain()
                return

            name = str(body.get("name", "") or "").strip()
            url = str(body.get("url", "") or "").strip()
            activate = bool(body.get("activate", False))
            mode = str(body.get("use_proxy", "auto") or "auto").strip().lower()

            name_err = validate_sub_name(name)
            if name_err:
                client_writer.write(json_response(400, "Bad Request", {"ok": False, "error": name_err}))
                await client_writer.drain()
                return
            url_err = validate_sub_url(url)
            if url_err:
                client_writer.write(json_response(400, "Bad Request", {"ok": False, "error": url_err}))
                await client_writer.drain()
                return

            if activate and self.update_lock.locked():
                client_writer.write(json_response(409, "Conflict", {"ok": False, "error": "正在更新订阅中，请稍候"}))
                await client_writer.drain()
                return

            store = load_subscriptions_store()
            new_id = f"sub_{secrets.token_hex(4)}"
            new_item = {
                "id": new_id,
                "name": name,
                "url": url,
                "created_at": now_str(),
                "updated_at": "",
                "proxy_count": None,
            }
            store["items"].append(new_item)
            if not store["active_id"]:
                store["active_id"] = new_id
            save_subscriptions_store(store)
            log(f"新增订阅: {name} (id={new_id})")

            if activate:
                async with self.update_lock:
                    status, reason, payload = await self.apply_subscription_by_id(new_id, mode)
                    payload["created_id"] = new_id
                    if not payload.get("ok"):
                        # 新增条目已保存，提示用户可调整拉取方式后重试
                        payload["saved"] = True
                        payload.update(build_subscriptions_payload(False))
                    client_writer.write(json_response(status, reason, payload))
                    await client_writer.drain()
                    return

            resp_data = build_subscriptions_payload(self.update_lock.locked())
            resp_data["ok"] = True
            resp_data["created_id"] = new_id
            client_writer.write(json_response(201, "Created", resp_data))
            await client_writer.drain()
            return

        # 匹配 /_sub/api/subscriptions/<id> 及 /_sub/api/subscriptions/<id>/apply
        m_apply = re.match(r"^/_sub/api/subscriptions/([A-Za-z0-9_-]+)/apply$", path)
        if m_apply and method == "POST":
            sub_id = m_apply.group(1)
            try:
                body = await self.parse_json_body(client_reader, headers_lower)
            except Exception as e:
                client_writer.write(json_response(400, "Bad Request", {"ok": False, "error": f"无效的请求体: {e}"}))
                await client_writer.drain()
                return

            if self.update_lock.locked():
                client_writer.write(json_response(409, "Conflict", {"ok": False, "error": "正在更新订阅中，请稍候"}))
                await client_writer.drain()
                return

            mode = str(body.get("use_proxy", "auto") or "auto").strip().lower()
            async with self.update_lock:
                status, reason, payload = await self.apply_subscription_by_id(sub_id, mode)
                client_writer.write(json_response(status, reason, payload))
                await client_writer.drain()
                return

        m_item = re.match(r"^/_sub/api/subscriptions/([A-Za-z0-9_-]+)$", path)
        if m_item and method == "PATCH":
            sub_id = m_item.group(1)
            try:
                body = await self.parse_json_body(client_reader, headers_lower)
            except Exception as e:
                client_writer.write(json_response(400, "Bad Request", {"ok": False, "error": f"无效的请求体: {e}"}))
                await client_writer.drain()
                return

            store = load_subscriptions_store()
            item = next((x for x in store["items"] if x["id"] == sub_id), None)
            if not item:
                client_writer.write(json_response(404, "Not Found", {"ok": False, "error": "订阅不存在"}))
                await client_writer.drain()
                return

            if "name" in body and body["name"] is not None:
                new_name = str(body["name"]).strip()
                name_err = validate_sub_name(new_name)
                if name_err:
                    client_writer.write(json_response(400, "Bad Request", {"ok": False, "error": name_err}))
                    await client_writer.drain()
                    return
                item["name"] = new_name

            if "url" in body and body["url"] is not None:
                new_url = str(body["url"]).strip()
                if new_url:
                    url_err = validate_sub_url(new_url)
                    if url_err:
                        client_writer.write(json_response(400, "Bad Request", {"ok": False, "error": url_err}))
                        await client_writer.drain()
                        return
                    item["url"] = new_url
                    if store["active_id"] == sub_id:
                        SUBSCRIPTION_FILE.write_text(new_url + "\n", encoding="utf-8")

            save_subscriptions_store(store)
            log(f"编辑订阅: {item['name']} (id={sub_id})")
            resp_data = build_subscriptions_payload(self.update_lock.locked())
            resp_data["ok"] = True
            client_writer.write(json_response(200, "OK", resp_data))
            await client_writer.drain()
            return

        if m_item and method == "DELETE":
            sub_id = m_item.group(1)
            if self.update_lock.locked():
                client_writer.write(json_response(409, "Conflict", {"ok": False, "error": "正在更新订阅中，请稍候"}))
                await client_writer.drain()
                return

            store = load_subscriptions_store()
            item = next((x for x in store["items"] if x["id"] == sub_id), None)
            if not item:
                client_writer.write(json_response(404, "Not Found", {"ok": False, "error": "订阅不存在"}))
                await client_writer.drain()
                return

            if store["active_id"] == sub_id:
                client_writer.write(
                    json_response(
                        400,
                        "Bad Request",
                        {"ok": False, "error": "不能删除当前正在使用的订阅，请先切换到其他订阅"},
                    )
                )
                await client_writer.drain()
                return

            store["items"] = [x for x in store["items"] if x["id"] != sub_id]
            save_subscriptions_store(store)
            log(f"删除订阅: {item['name']} (id={sub_id})")
            resp_data = build_subscriptions_payload(self.update_lock.locked())
            resp_data["ok"] = True
            client_writer.write(json_response(200, "OK", resp_data))
            await client_writer.drain()
            return

        # 兼容旧路径 POST /_sub/api/subscription/update
        if path == "/_sub/api/subscription/update" and method == "POST":
            try:
                body = await self.parse_json_body(client_reader, headers_lower)
            except Exception as e:
                client_writer.write(json_response(400, "Bad Request", {"ok": False, "error": f"无效的请求体: {e}"}))
                await client_writer.drain()
                return

            if self.update_lock.locked():
                client_writer.write(json_response(409, "Conflict", {"ok": False, "error": "正在更新订阅中，请稍候"}))
                await client_writer.drain()
                return

            mode = str(body.get("use_proxy", "auto") or "auto").strip().lower()
            target_id = str(body.get("id", "") or "").strip()
            override_url = str(body.get("url", "") or "").strip()

            async with self.update_lock:
                store = load_subscriptions_store()
                if not target_id:
                    target_id = store["active_id"]
                if override_url:
                    url_err = validate_sub_url(override_url)
                    if url_err:
                        client_writer.write(json_response(400, "Bad Request", {"ok": False, "error": url_err}))
                        await client_writer.drain()
                        return
                    item = next((x for x in store["items"] if x["id"] == target_id), None)
                    if item:
                        item["url"] = override_url
                    else:
                        target_id = "default"
                        store["items"].append(
                            {
                                "id": target_id,
                                "name": "默认订阅",
                                "url": override_url,
                                "created_at": now_str(),
                                "updated_at": "",
                                "proxy_count": None,
                            }
                        )
                        store["active_id"] = target_id
                    save_subscriptions_store(store)

                status, reason, payload = await self.apply_subscription_by_id(target_id, mode)
                client_writer.write(json_response(status, reason, payload))
                await client_writer.drain()
                return

        client_writer.write(json_response(404, "Not Found", {"error": "Not Found"}))
        await client_writer.drain()

    async def apply_subscription_by_id(self, sub_id: str, mode: str) -> tuple[int, str, dict]:
        if mode not in ("auto", "direct", "proxy"):
            mode = "auto"

        store = load_subscriptions_store()
        item = next((x for x in store["items"] if x["id"] == sub_id), None)
        if not item:
            return 404, "Not Found", {"ok": False, "error": "指定的订阅不存在"}

        req_url = str(item.get("url", "") or "").strip()
        url_err = validate_sub_url(req_url)
        if url_err:
            return 400, "Bad Request", {"ok": False, "error": url_err}

        if not CONVERTER_SCRIPT.exists():
            return 500, "Internal Server Error", {"ok": False, "error": "转换脚本不存在"}
        if not MIHOMO_BIN.exists():
            return 500, "Internal Server Error", {"ok": False, "error": "mihomo 核心文件不存在"}

        current_secret = get_mihomo_secret()
        logs = []
        tmp_dir = Path(tempfile.mkdtemp(prefix="mihomo-sub-", dir=str(CONFIG_DIR)))
        tmp_raw = tmp_dir / "subscription_raw.txt"
        tmp_cfg = tmp_dir / "config.yaml"
        backup_cfg = CONFIG_DIR / "config.yaml.bak"

        try:
            action_label = "更新" if store["active_id"] == sub_id else "切换并更新"
            log(f"开始{action_label}订阅 [{item['name']}] (id={sub_id}, 模式: {mode})")
            ok, dl_method, dl_err = await download_subscription(req_url, tmp_raw, mode)
            if not ok:
                log(f"订阅 [{item['name']}] 下载失败: {dl_err}")
                return 502, "Bad Gateway", {
                    "ok": False,
                    "error": f"订阅下载失败（原配置未受影响）: {dl_err}",
                }
            logs.append(f"[下载] 成功 ({dl_method}, {tmp_raw.stat().st_size} bytes)")

            conv_env = os.environ.copy()
            conv_env["EXTERNAL_CONTROLLER"] = f"{self.upstream_host}:{self.upstream_port}"
            if current_secret:
                conv_env["SECRET"] = current_secret

            rc, conv_out, conv_err = await run_cmd(
                [sys.executable, str(CONVERTER_SCRIPT), str(tmp_raw), str(tmp_cfg)],
                env=conv_env,
                timeout=30.0,
            )
            if conv_out.strip():
                logs.append("[转换]\n" + conv_out.strip())
            if rc != 0 or not tmp_cfg.exists() or tmp_cfg.stat().st_size == 0:
                err_msg = conv_err.strip() or conv_out.strip() or f"exit {rc}"
                log(f"配置转换失败: {err_msg}")
                return 422, "Unprocessable Entity", {
                    "ok": False,
                    "error": f"订阅解析/转换失败（原配置未受影响）: {err_msg}",
                    "log": "\n".join(logs),
                }

            # 使用 mihomo -t 校验生成的配置文件，确保不会破坏运行中的代理与 TUN
            rc, test_out, test_err = await run_cmd(
                [str(MIHOMO_BIN), "-t", "-d", str(CONFIG_DIR), "-f", str(tmp_cfg)],
                timeout=20.0,
            )
            test_combined = (test_out + "\n" + test_err).strip()
            if rc != 0:
                log(f"mihomo 配置校验失败: {test_combined}")
                return 422, "Unprocessable Entity", {
                    "ok": False,
                    "error": f"配置语法校验失败（原配置未受影响）: {test_combined}",
                    "log": "\n".join(logs),
                }
            logs.append("[校验] mihomo -t 校验通过")

            # 备份旧配置并原子替换
            had_old_cfg = CONFIG_FILE.exists()
            if had_old_cfg:
                shutil.copy2(CONFIG_FILE, backup_cfg)

            tmp_sub_file = tmp_dir / "subscription.txt"
            tmp_sub_file.write_text(req_url + "\n", encoding="utf-8")
            os.replace(tmp_sub_file, SUBSCRIPTION_FILE)
            os.replace(tmp_raw, RAW_FILE)
            os.replace(tmp_cfg, CONFIG_FILE)

            # 热重载 Mihomo 配置
            reload_ok, reload_err = await asyncio.to_thread(
                hot_reload_mihomo, self.upstream_host, self.upstream_port, current_secret
            )
            if not reload_ok:
                log(f"Mihomo 热重载失败，正在回滚配置: {reload_err}")
                if had_old_cfg and backup_cfg.exists():
                    shutil.copy2(backup_cfg, CONFIG_FILE)
                return 500, "Internal Server Error", {
                    "ok": False,
                    "error": f"Mihomo 热重载失败，已回滚旧配置: {reload_err}",
                    "log": "\n".join(logs),
                }

            logs.append("[重载] Mihomo 配置热重载成功")
            cfg_updated, cfg_count = get_config_meta()
            # 更新 store 中的 active_id 与元信息
            store = load_subscriptions_store()
            store["active_id"] = sub_id
            for x in store["items"]:
                if x["id"] == sub_id:
                    x["updated_at"] = cfg_updated or now_str()
                    x["proxy_count"] = cfg_count
                    break
            save_subscriptions_store(store)

            log(f"订阅 [{item['name']}] {action_label}成功，共 {cfg_count} 个节点")
            resp = build_subscriptions_payload(False)
            resp.update(
                {
                    "ok": True,
                    "download_method": dl_method,
                    "log": "\n".join(logs),
                }
            )
            return 200, "OK", resp
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    async def proxy_to_upstream(
        self,
        method: str,
        target: str,
        version: str,
        path: str,
        headers: list[tuple[str, str]],
        headers_lower: dict,
        raw_head: bytes,
        client_reader: asyncio.StreamReader,
        client_writer: asyncio.StreamWriter,
    ) -> None:
        try:
            upstream_reader, upstream_writer = await asyncio.wait_for(
                asyncio.open_connection(self.upstream_host, self.upstream_port),
                timeout=10.0,
            )
        except Exception as e:
            client_writer.write(
                json_response(
                    502,
                    "Bad Gateway",
                    {"error": f"无法连接到 Mihomo API ({self.upstream_host}:{self.upstream_port}): {e}"},
                )
            )
            await client_writer.drain()
            return

        try:
            is_upgrade = "upgrade" in headers_lower or "upgrade" in headers_lower.get("connection", "").lower()
            if is_upgrade:
                upstream_writer.write(raw_head)
                await upstream_writer.drain()
                t1 = asyncio.create_task(pipe_stream(client_reader, upstream_writer))
                t2 = asyncio.create_task(pipe_stream(upstream_reader, client_writer))
                _, pending = await asyncio.wait({t1, t2}, return_when=asyncio.FIRST_COMPLETED)
                for t in pending:
                    t.cancel()
                return

            should_inject_html = method == "GET" and path in ("/ui", "/ui/", "/ui/index.html", "/ui/200.html")

            req_lines = [f"{method} {target} {version}"]
            skip_req_headers = {"connection"}
            if should_inject_html:
                skip_req_headers.update({"accept-encoding", "if-none-match", "if-modified-since"})
            for k, v in headers:
                if k.lower() in skip_req_headers:
                    continue
                req_lines.append(f"{k}: {v}")
            req_lines.append("Connection: close")
            upstream_writer.write(("\r\n".join(req_lines) + "\r\n\r\n").encode("iso-8859-1"))
            await upstream_writer.drain()

            await forward_request_body(client_reader, upstream_writer, headers_lower)

            resp_raw_head = await read_http_head(upstream_reader, timeout=60.0)
            if not resp_raw_head:
                return
            resp_parsed = parse_response_head(resp_raw_head)
            if not resp_parsed:
                return
            resp_ver, status_code, reason, resp_headers, resp_headers_lower = resp_parsed

            content_type = resp_headers_lower.get("content-type", "").lower()
            if should_inject_html and status_code == 200 and "text/html" in content_type:
                body = await read_response_body_full(upstream_reader, resp_headers_lower)
                if HTML_INJECT_TAG not in body:
                    idx = body.lower().rfind(b"</body>")
                    if idx != -1:
                        body = body[:idx] + HTML_INJECT_TAG + body[idx:]
                    else:
                        body = body + HTML_INJECT_TAG

                out_lines = [f"{resp_ver} {status_code} {reason}"]
                skip_resp = {"content-length", "transfer-encoding", "connection", "etag", "last-modified"}
                for k, v in resp_headers:
                    if k.lower() in skip_resp:
                        continue
                    out_lines.append(f"{k}: {v}")
                out_lines.append(f"Content-Length: {len(body)}")
                out_lines.append("Cache-Control: no-cache")
                out_lines.append("Connection: close")
                client_writer.write(("\r\n".join(out_lines) + "\r\n\r\n").encode("iso-8859-1") + body)
                await client_writer.drain()
                return

            out_lines = [f"{resp_ver} {status_code} {reason}"]
            for k, v in resp_headers:
                if k.lower() == "connection":
                    continue
                out_lines.append(f"{k}: {v}")
            out_lines.append("Connection: close")
            client_writer.write(("\r\n".join(out_lines) + "\r\n\r\n").encode("iso-8859-1"))
            await client_writer.drain()

            await pipe_stream(upstream_reader, client_writer)
        finally:
            try:
                upstream_writer.close()
                await upstream_writer.wait_closed()
            except Exception:
                pass


async def run_server(args: argparse.Namespace) -> None:
    proxy = UIProxyServer(
        listen_host=args.listen_host,
        listen_port=args.listen_port,
        upstream_host=args.upstream_host,
        upstream_port=args.upstream_port,
    )
    server = await asyncio.start_server(
        proxy.handle_client,
        host=args.listen_host,
        port=args.listen_port,
        reuse_address=True,
    )
    addrs = ", ".join(str(s.getsockname()) for s in (server.sockets or []))
    log(f"Mihomo UI Proxy 已启动: {addrs} -> {args.upstream_host}:{args.upstream_port}")

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    try:
        await stop_event.wait()
    finally:
        server.close()
        proxy.close_all_clients()
        try:
            await asyncio.wait_for(server.wait_closed(), timeout=2.0)
        except asyncio.TimeoutError:
            pass
    log("Mihomo UI Proxy 已停止")


def main() -> int:
    parser = argparse.ArgumentParser(description="Mihomo 9090 UI 反向代理与多订阅管理服务")
    parser.add_argument(
        "--listen-host",
        default=os.environ.get("UI_PROXY_HOST", "0.0.0.0"),
        help="监听地址 (默认: 0.0.0.0)",
    )
    parser.add_argument(
        "--listen-port",
        type=int,
        default=int(os.environ.get("UI_PROXY_PORT", "9090")),
        help="监听端口 (默认: 9090)",
    )
    parser.add_argument(
        "--upstream-host",
        default=os.environ.get("MIHOMO_API_HOST", "127.0.0.1"),
        help="上游 Mihomo API 地址 (默认: 127.0.0.1)",
    )
    parser.add_argument(
        "--upstream-port",
        type=int,
        default=int(os.environ.get("MIHOMO_API_PORT", "9091")),
        help="上游 Mihomo API 端口 (默认: 9091)",
    )
    args = parser.parse_args()
    asyncio.run(run_server(args))
    return 0


if __name__ == "__main__":
    sys.exit(main())
