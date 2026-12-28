#!/usr/bin/env python3
"""
爱湫 (AiQiu) 桌宠精简打包器与无声交互控制台.

用法:
  aiqiu upgrade            # 自动拉取最新官方 KuroCat Linux 发行版校验升级并热重载爱湫
  aiqiu rebuild            # 内存构建 3D/2D 资产包并热重载上屏
  aiqiu start / stop       # 启动 / 停止桌宠服务 (kurocat.service)
  aiqiu 3d / 2d            # 切换「爱湫 · 3D机甲」与「爱湫 · 2D灵动」
  aiqiu greet [台词]       # 挥手打招呼气泡 + 开心跳跃
  aiqiu dance              # SuperMimic 机械臂节拍律动 + 托腮定格连招
  aiqiu pat / boop         # 摸头红晕 / 戳眉骨 Q 弹反馈
  aiqiu curious / dizzy    # 歪头好奇 / 陀螺仪眩晕
  aiqiu angry / sleep / wake
  aiqiu think [说明]       # 持续保持右手托腮思考姿态 + 状态气泡
  aiqiu work  [说明]       # 双机械臂自动敲击键盘 + 状态气泡
  aiqiu done  [说明]       # 任务完成欢呼姿态
  aiqiu idle               # 清除顶部状态气泡
  aiqiu status             # 查看当前运行状态
"""

from __future__ import annotations

import base64
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict

sys.dont_write_bytecode = True

PROJECT_DIR = Path(__file__).resolve().parent
CONFIG_DIR = Path.home() / ".config" / "kuro-cat-pet"
SETTINGS_FILE = CONFIG_DIR / "settings.json"
DROPIN_DIR = CONFIG_DIR / "dropin-packs"
MCP_URL = "http://127.0.0.1:27420/mcp"
HEALTH_URL = "http://127.0.0.1:27420/health"

SILENT_ECO_DEFAULTS = {
    "fpsCap": 30,
    "yieldOnFullscreen": True,
    "soundEnabled": False,
    "soundMuted": True,
    "idlePurrEnabled": False,
    "typingSoundEnabled": False,
}


def mcp_call(tool_name: str, arguments: Dict[str, Any], timeout: float = 4.0) -> Dict[str, Any]:
    payload = {
        "jsonrpc": "2.0",
        "id": int(time.time() * 1000) % 1_000_000,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    req = urllib.request.Request(
        MCP_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "error" in data:
        raise RuntimeError(f"MCP error: {data['error']}")
    return data.get("result", {})


def check_health(timeout: float = 1.5) -> Dict[str, Any] | None:
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def preset_silent_settings() -> None:
    """Writes silent + 30 FPS defaults before KuroCat boots so WebKit never spawns audio threads."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    data: Dict[str, Any] = {}
    if SETTINGS_FILE.is_file():
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    data.update(SILENT_ECO_DEFAULTS)
    SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def make_skin_theme(skin_id: str, name: str) -> Dict[str, Any]:
    return {
        "id": skin_id,
        "name": name,
        "emoji": "🤖",
        "builtin": False,
        "furColor": "#EEF2E8",
        "furSecondaryColor": "#7D9D46",
        "outlineColor": "#364622",
        "maskColor": "#789843",
        "earOuterColor": "#9FB965",
        "earInnerColor": "#7D9D46",
        "eyeColorTop": "#3D2C73",
        "eyeColorBottom": "#7B63BD",
        "pupilColor": "#140E2A",
        "eyeCatchlight": True,
        "blushColor": "#EC7E56",
        "blushAlways": True,
        "armColor": "#EEF2E8",
        "pawColor": "#364622",
        "tailColor": "#668834",
        "tailHidden": True,
        "accentColor": "#94C846",
        "accentSideColor": "#3446D0",
        "pattern": "bicolor",
    }


def stage_packages_in_memory() -> None:
    """Builds 3D GLB + 2D PNGs purely in memory and writes one-shot drop-in packs."""
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
    except ImportError:
        sys_py = Path("/usr/bin/python3")
        if sys_py.is_file() and Path(sys.executable).resolve() != sys_py.resolve():
            subprocess.run([str(sys_py), "-B", str(Path(__file__).resolve()), "_stage"], check=True)
            return
        raise

    sys.path.insert(0, str(PROJECT_DIR))
    from build_aiqiu_2d import build_all_2d_layers, to_data_url
    from build_aiqiu_glb import build_aiqiu_glb

    glb_bytes = build_aiqiu_glb()
    layers_2d, thumb_bytes = build_all_2d_layers()
    glb_url = "data:model/gltf-binary;base64," + base64.b64encode(glb_bytes).decode("ascii")
    thumb_url = to_data_url(thumb_bytes)

    pivots = {
        "leftPaw": {"pivotX": 0.34, "pivotY": 0.68, "restDeg": 0, "tapDeg": -15},
        "rightPaw": {"pivotX": 0.66, "pivotY": 0.68, "restDeg": 0, "tapDeg": 15},
        "tail": {"pivotX": 0.62, "pivotY": 0.66},
    }
    sprite_layers = {
        k: {"assetId": f"aiqiu-2d-{k}", "dataUrl": url, **pivots.get(k, {})}
        for k, url in layers_2d.items()
    }
    empty_acc = {"headTop": None, "face": None, "neck": None, "headset": False}

    pkg_2d = {
        "schemaVersion": 1,
        "kind": "kurocat_skin_package",
        "characterKind": "sprite_2d",
        "characterType": "mascot",
        "shortCode": "KC2D-AIQIU2",
        "id": "aiqiu",
        "title": "爱湫 · 2D灵动",
        "author": "AIQ Local Studio",
        "description": "本机机器人「爱湫」2D 多表情灵动版",
        "dimensions": ["2d"],
        "preferredMode": "2d",
        "pinnedFirst": True,
        "activateOnImport": False,
        "thumbnail": thumb_url,
        "skin": make_skin_theme("aiqiu-2d", "爱湫 · 2D灵动"),
        "accessories": empty_acc,
        "sprite2d": {
            "showKuroKeyboard": True,
            "breathAmp": 0.026,
            "mouse": {"reachX": -0.04, "reachY": 0.02, "bodyShiftRatio": 0.32, "tiltDeg": 12},
            "layers": sprite_layers,
        },
    }
    pkg_3d = {
        "schemaVersion": 1,
        "kind": "kurocat_skin_package",
        "characterKind": "glb_3d",
        "characterType": "mascot",
        "shortCode": "KC3D-AIQIU1",
        "id": "aiqiu",
        "title": "爱湫 · 3D机甲",
        "author": "AIQ Local Studio",
        "description": "本机机器人「爱湫」3D 全骨骼机甲版",
        "dimensions": ["3d"],
        "preferredMode": "3d",
        "pinnedFirst": True,
        "activateOnImport": True,
        "thumbnail": thumb_url,
        "skin": make_skin_theme("aiqiu-3d", "爱湫 · 3D机甲"),
        "accessories": empty_acc,
        "glb3d": {
            "assetId": "aiqiu-3d-rig-v1",
            "dataUrl": glb_url,
            "scale": 1.66,
            "offsetY": -0.68,
            "facingYaw": 0.0,
            "showKuroKeyboard": True,
        },
    }

    DROPIN_DIR.mkdir(parents=True, exist_ok=True)
    (DROPIN_DIR / "01-aiqiu-2d.json").write_text(json.dumps(pkg_2d, ensure_ascii=False), encoding="utf-8")
    (DROPIN_DIR / "02-aiqiu-3d.json").write_text(json.dumps(pkg_3d, ensure_ascii=False), encoding="utf-8")


def upgrade_kurocat_binary() -> str:
    """Fetches latest upstream KuroCat Linux .deb, verifies SHA-256, and updates ~/.local/lib/kurocat/KuroCat."""
    machine = platform.machine().lower()
    arch_tag = "amd64" if machine in ("x86_64", "amd64") else ("arm64" if machine in ("aarch64", "arm64") else "")
    if not arch_tag:
        raise RuntimeError(f"Unsupported architecture: {machine}")

    release = None
    for url in (
        "https://kurocat.org/releases/latest.json",
        "https://api.github.com/repos/qianyiai/KuroCat/releases/latest",
    ):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "KuroCat-Installer/1.1"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                release = json.loads(resp.read().decode("utf-8"))
                if release.get("tag_name") and release.get("assets"):
                    break
        except Exception:
            continue
    if not release:
        raise RuntimeError("Failed to fetch upstream KuroCat release metadata.")

    tag = str(release["tag_name"])
    pat = re.compile(rf"linux-{arch_tag}\.deb$")
    asset = next((a for a in release.get("assets", []) if pat.search(a.get("name", ""))), None)
    if not asset:
        raise RuntimeError(f"No Linux {arch_tag} .deb asset found in release {tag}.")

    dl_url = str(asset["browser_download_url"])
    expected_sha = str(asset.get("digest") or "").replace("sha256:", "").strip().lower()
    cur = check_health()
    cur_ver = f"v{cur.get('version')}" if cur and cur.get("version") else "none"
    print(f"[AiQiu] Upgrading KuroCat core: {cur_ver} -> {tag} ({asset['name']})...")

    with tempfile.TemporaryDirectory(prefix="aiqiu_upgrade_") as tmp:
        deb_path = Path(tmp) / asset["name"]
        req = urllib.request.Request(dl_url, headers={"User-Agent": "KuroCat-Installer/1.1"})
        with urllib.request.urlopen(req, timeout=120) as resp, deb_path.open("wb") as out:
            shutil.copyfileobj(resp, out)

        actual_sha = hashlib.sha256(deb_path.read_bytes()).hexdigest().lower()
        if expected_sha and actual_sha != expected_sha:
            raise RuntimeError(f"SHA-256 mismatch: expected {expected_sha}, got {actual_sha}")
        print(f"[AiQiu] SHA-256 verified ({actual_sha[:16]}...)")

        ext_dir = Path(tmp) / "pkg"
        subprocess.run(["dpkg-deb", "-x", str(deb_path), str(ext_dir)], check=True)

        target_bin = Path.home() / ".local" / "lib" / "kurocat" / "KuroCat"
        target_icons = Path.home() / ".local" / "share" / "icons" / "hicolor"
        target_bin.parent.mkdir(parents=True, exist_ok=True)
        target_icons.mkdir(parents=True, exist_ok=True)

        subprocess.run(["systemctl", "--user", "stop", "kurocat.service"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["pkill", "-TERM", "-x", "KuroCat"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.4)

        subprocess.run(["install", "-m", "755", str(ext_dir / "usr" / "bin" / "KuroCat"), str(target_bin)], check=True)
        shutil.copytree(ext_dir / "usr" / "share" / "icons" / "hicolor", target_icons, dirs_exist_ok=True)
    return tag


def restart_service() -> None:
    preset_silent_settings()
    subprocess.run(["systemctl", "--user", "stop", "kurocat.service"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["pkill", "-TERM", "-x", "KuroCat"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    subprocess.run(["systemctl", "--user", "reset-failed", "kurocat.service"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["systemctl", "--user", "start", "kurocat.service"], check=True)

    for _ in range(20):
        time.sleep(0.35)
        h = check_health()
        if h and h.get("ok"):
            for f in DROPIN_DIR.glob("*.imported"):
                f.unlink(missing_ok=True)
            return
    raise RuntimeError("KuroCat failed to start on http://127.0.0.1:27420/health")


def trigger(action: str, text: str = "", ttl_ms: int = 4000) -> None:
    args: Dict[str, Any] = {"action": action, "source": "爱湫 · AIQ", "ttlMs": ttl_ms, "sound": False}
    if text:
        args["text"] = text
    mcp_call("trigger_action", args)


def set_companion(status: str, text: str = "", auto_type: bool = False, ttl_ms: int = 30000) -> None:
    args: Dict[str, Any] = {"status": status, "source": "爱湫 · AIQ", "autoType": auto_type, "ttlMs": ttl_ms, "sound": False}
    if text:
        args["text"] = text
    mcp_call("set_agent_status", args)


def main(argv: list[str]) -> int:
    cmd = (argv[1] if len(argv) > 1 else "status").lower()
    msg = " ".join(argv[2:]).strip()

    if cmd == "_stage":
        stage_packages_in_memory()
        return 0

    if cmd in ("start", "restart"):
        restart_service()
        time.sleep(0.6)
        trigger("wake", msg or "爱湫上线待命 🤖💚")
        return 0

    if cmd == "stop":
        subprocess.run(["systemctl", "--user", "stop", "kurocat.service"], check=False)
        subprocess.run(["pkill", "-TERM", "-x", "KuroCat"], check=False)
        return 0

    if cmd == "upgrade":
        tag = upgrade_kurocat_binary()
        stage_packages_in_memory()
        restart_service()
        time.sleep(0.8)
        mcp_call("update_settings", SILENT_ECO_DEFAULTS)
        trigger("happy", f"已同步升级至 KuroCat {tag} 🤖💚")
        return 0

    if cmd in ("rebuild", "install"):
        stage_packages_in_memory()
        restart_service()
        time.sleep(0.8)
        mcp_call("update_settings", SILENT_ECO_DEFAULTS)
        trigger("happy", "嗨！我是爱湫，已就位待命 🤖💚")
        return 0

    if cmd in ("3d", "2d"):
        breed = f"aiqiu-{cmd}"
        mcp_call("update_settings", {"catBreed": breed, "renderMode": cmd, **SILENT_ECO_DEFAULTS})
        trigger("happy", f"已切换至 爱湫 {cmd.upper()} 模式 🤖", ttl_ms=3000)
        return 0

    if cmd == "dance":
        trigger("curious", "SuperMimic 机械律动准备 ⚡", ttl_ms=2000)
        time.sleep(0.8)
        set_companion("working", "左右机械臂节拍律动中 🤖", auto_type=True, ttl_ms=2400)
        time.sleep(1.7)
        set_companion("thinking", "招牌托腮 Pose 定格 ✨", auto_type=False, ttl_ms=2000)
        time.sleep(1.4)
        trigger("boop")
        set_companion("done", "爱湫律动完成 💚", ttl_ms=3800)
        return 0

    actions = {
        "greet":   ("happy",   msg or "嗨！我是爱湫，一起搞定实验吧 🤖✨"),
        "happy":   ("happy",   msg or "开心能量满格 💚"),
        "pat":     ("pet",     msg or "摸头充电 +100% ☺️"),
        "boop":    ("boop",    msg or "眉骨传感器被戳啦 >_<"),
        "curious": ("curious", msg or "嗯？屏幕上有新发现 👀"),
        "dizzy":   ("dizzy",   msg or "IMU 陀螺仪有点晕 @_@"),
        "angry":   ("angry",   msg or "波浪眉警告 😤"),
        "sleep":   ("sleep",   msg or "低功耗待机中 💤"),
        "wake":    ("wake",    msg or "传感器唤醒待命 ⚡"),
    }
    if cmd in actions:
        act, text = actions[cmd]
        trigger(act, text)
        return 0

    companions = {
        "think": ("thinking", False, 30000, msg or "爱湫正在托腮思考… 🤔"),
        "work":  ("working",  True,  30000, msg or "爱湫双臂执行任务中 ⚡"),
        "done":  ("done",     False, 4500,  msg or "任务完成 🎉"),
        "idle":  ("idle",     False, 1000,  ""),
    }
    if cmd in companions:
        st, auto_t, ttl, text = companions[cmd]
        set_companion(st, text, auto_type=auto_t, ttl_ms=ttl)
        return 0

    if cmd == "status":
        h = check_health()
        print("Health:", json.dumps(h, ensure_ascii=False))
        if h and h.get("ok"):
            s = json.loads(mcp_call("get_settings", {}).get("content", [{}])[0].get("text", "{}"))
            print(f"Character: {s.get('catBreed')} | Mode: {s.get('renderMode')} | FPS: {s.get('fpsCap')} | Scale: {s.get('scale')}")
        return 0

    print(__doc__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
