"""
KuroCat 本地 MCP / Health 客户端.

修复与强化:
- 使用单调递增 itertools.count(1) 生成 JSON-RPC ID，修复毫秒时间戳取模碰撞问题；
- 捕获 URLError / ConnectionRefusedError / TimeoutError 并抛出结构化 McpOfflineError，避免向终端倾倒底层堆栈；
- 所有动作与状态调用永久硬编码 sound=False，确保绝对无声。
"""

from __future__ import annotations

import itertools
import json
import urllib.error
import urllib.request
from typing import Any, Dict

MCP_URL = "http://127.0.0.1:27420/mcp"
HEALTH_URL = "http://127.0.0.1:27420/health"

_RPC_ID = itertools.count(1)


class McpOfflineError(RuntimeError):
    """桌宠本地 MCP 端口未监听或尚未就绪."""


def check_health(timeout: float = 1.5) -> Dict[str, Any] | None:
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def mcp_call(tool_name: str, arguments: Dict[str, Any], timeout: float = 4.0) -> Dict[str, Any]:
    payload = {
        "jsonrpc": "2.0",
        "id": next(_RPC_ID),
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    req = urllib.request.Request(
        MCP_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
        raise McpOfflineError("爱湫桌宠服务当前未运行或尚未就绪，请先执行 `aiqiu start`。") from exc

    if "error" in data:
        raise RuntimeError(f"MCP 调用失败 ({tool_name}): {data['error']}")
    return data.get("result", {})


def trigger(action: str, text: str = "", ttl_ms: int = 4000) -> None:
    args: Dict[str, Any] = {
        "action": action,
        "source": "爱湫 · AIQ",
        "ttlMs": ttl_ms,
        "sound": False,
    }
    if text:
        args["text"] = text
    mcp_call("trigger_action", args)


def set_companion(status: str, text: str = "", auto_type: bool = False, ttl_ms: int = 30000) -> None:
    args: Dict[str, Any] = {
        "status": status,
        "source": "爱湫 · AIQ",
        "autoType": auto_type,
        "ttlMs": ttl_ms,
        "sound": False,
    }
    if text:
        args["text"] = text
    mcp_call("set_agent_status", args)
