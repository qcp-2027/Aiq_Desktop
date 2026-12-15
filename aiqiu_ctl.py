#!/usr/bin/env python3
"""
爱湫 (AiQiu) 桌宠二开打包器与灵动交互动作控制台 (KuroCat Secondary-Dev Controller).

Usage:
  aiqiu rebuild            # 重新生成 3D GLB + 2D 图层并热重载到桌面
  aiqiu greet [台词]       # 爱湫挥手打招呼 + 开心跳跃
  aiqiu pat                # 摸头互动（脸颊红晕 + 开心笑眼）
  aiqiu boop               # 戳眉骨传感器（Q弹仰头缓冲）
  aiqiu curious            # 歪头好奇盯屏幕
  aiqiu dizzy              # IMU 陀螺仪眩晕摇晃
  aiqiu angry              # 浓眉鼓气小傲娇
  aiqiu think [任务说明]   # 单手托腮思考姿态（持续保持，适合 AI/ROS 任务思考阶段）
  aiqiu work [任务说明]    # 双机械手自动敲击 3D 机械键盘工作状态
  aiqiu done [完成说明]    # 任务完成欢呼庆祝 + 提示音
  aiqiu dance              # 爱湫 SuperMimic 机械律动连招表演
  aiqiu sleep / wake       # 待机打盹休眠 / 唤醒待命
  aiqiu 3d / 2d            # 一键热切换「爱湫 · 3D机甲」与「爱湫 · 2D灵动」模式
  aiqiu eco [on|2d|off]    # 节能低占模式（30 FPS + 全屏退让 + 静音省掉31个音频线程，或切2D零WebGL）
  aiqiu start / stop       # 通过 E 核隔离的 systemd 用户服务启动 / 停止桌宠
  aiqiu status             # 查看当前桌宠运行状态与激活皮肤
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Tuple

PROJECT_DIR = Path(__file__).resolve().parent
DIST_DIR = PROJECT_DIR / "dist"
KUROCAT_CONFIG_DIR = Path.home() / ".config" / "kuro-cat-pet"
DROPIN_DIR = KUROCAT_CONFIG_DIR / "dropin-packs"
KUROCAT_BIN = Path.home() / ".local" / "bin" / "KuroCat"
MCP_URL = "http://127.0.0.1:27420/mcp"
HEALTH_URL = "http://127.0.0.1:27420/health"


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


def make_base_skin_config(skin_id: str, name: str) -> Dict[str, Any]:
    """Shared 爱湫 color theme (also drives KuroCat's 3D mechanical keyboard & mouse RGB accents!)."""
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
        # Matcha-lime pressed key glow + Royal Cobalt-Blue side/mouse accent!
        "accentColor": "#94C846",
        "accentSideColor": "#3446D0",
        "pattern": "bicolor",
    }


def build_and_stage_packages(scale_3d: float = 1.66, offset_y_3d: float = -0.68) -> Tuple[Path, Path]:
    """Builds 3D GLB + 2D layers and stages KuroCat drop-in packages."""
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
    except ImportError:
        if Path("/usr/bin/python3").is_file() and Path(sys.executable).resolve() != Path("/usr/bin/python3").resolve():
            subprocess.run(["/usr/bin/python3", str(Path(__file__).resolve()), "_stage_only"], check=True)
            return DROPIN_DIR / "01-aiqiu-2d.json", DROPIN_DIR / "02-aiqiu-3d.json"
        raise

    sys.path.insert(0, str(PROJECT_DIR))
    from build_aiqiu_2d import build_all_2d_layers, to_data_url
    from build_aiqiu_glb import build_aiqiu_glb

    glb_path = DIST_DIR / "aiqiu.glb"
    atlas_path = DIST_DIR / "aiqiu_atlas_preview.png"
    layers_dir = DIST_DIR / "layers_2d"

    glb_bytes = build_aiqiu_glb(glb_path, atlas_preview_path=atlas_path)
    layers_2d, thumb_bytes = build_all_2d_layers(layers_dir)

    glb_data_url = "data:model/gltf-binary;base64," + base64.b64encode(glb_bytes).decode("ascii")
    thumb_data_url = to_data_url(thumb_bytes)

    # 1) 2D Interactive Layered Package (imported first -> aiqiu-2d)
    sprite_layers_spec = {}
    for key, durl in layers_2d.items():
        layer_entry: Dict[str, Any] = {"assetId": f"aiqiu-2d-{key}", "dataUrl": durl}
        if key == "leftPaw":
            layer_entry.update({"pivotX": 0.34, "pivotY": 0.68, "restDeg": 0, "tapDeg": -15})
        elif key == "rightPaw":
            layer_entry.update({"pivotX": 0.66, "pivotY": 0.68, "restDeg": 0, "tapDeg": 15})
        elif key == "tail":
            layer_entry.update({"pivotX": 0.62, "pivotY": 0.66})
        sprite_layers_spec[key] = layer_entry

    pkg_2d = {
        "schemaVersion": 1,
        "kind": "kurocat_skin_package",
        "characterKind": "sprite_2d",
        "shortCode": "KC2D-AIQIU2",
        "id": "aiqiu",
        "title": "爱湫 · 2D灵动",
        "author": "AIQ Local Studio",
        "description": "本机专属机器人「爱湫」2D 多表情灵动版：星空眼追随光标、摸头红晕弯月眼、打盹休眠、密码全息防窥护盾与键鼠联动。",
        "dimensions": ["2d"],
        "preferredMode": "2d",
        "pinnedFirst": True,
        "activateOnImport": False,
        "thumbnail": thumb_data_url,
        "skin": make_base_skin_config("aiqiu-2d", "爱湫 · 2D灵动"),
        "accessories": {"headTop": None, "face": None, "neck": None, "headset": False},
        "sprite2d": {
            "showKuroKeyboard": True,
            "breathAmp": 0.026,
            "mouse": {"reachX": -0.04, "reachY": 0.02, "bodyShiftRatio": 0.32, "tiltDeg": 12},
            "layers": sprite_layers_spec,
        },
    }

    # 2) 3D Skinned Humanoid GLB Package (imported second -> pinned #1 & activated on desktop -> aiqiu-3d)
    pkg_3d = {
        "schemaVersion": 1,
        "kind": "kurocat_skin_package",
        "characterKind": "glb_3d",
        "shortCode": "KC3D-AIQIU1",
        "id": "aiqiu",
        "title": "爱湫 · 3D机甲",
        "author": "AIQ Local Studio",
        "description": "本机专属机器人「爱湫」3D 全骨骼机甲版：双臂双骨骼 IK 实时敲键盘与握鼠标、头部星空眼追随光标、AI 托腮思考与拖拽物理惯性。",
        "dimensions": ["3d"],
        "preferredMode": "3d",
        "pinnedFirst": True,
        "activateOnImport": True,
        "thumbnail": thumb_data_url,
        "skin": make_base_skin_config("aiqiu-3d", "爱湫 · 3D机甲"),
        "accessories": {"headTop": None, "face": None, "neck": None, "headset": False},
        "glb3d": {
            "assetId": "aiqiu-3d-rig-v1",
            "dataUrl": glb_data_url,
            "scale": scale_3d,
            "offsetY": offset_y_3d,
            "facingYaw": 0.0,
            "showKuroKeyboard": True,
        },
    }

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    out_2d = DIST_DIR / "aiqiu-2d.kurocat.json"
    out_3d = DIST_DIR / "aiqiu-3d.kurocat.json"
    out_2d.write_text(json.dumps(pkg_2d, ensure_ascii=False), encoding="utf-8")
    out_3d.write_text(json.dumps(pkg_3d, ensure_ascii=False), encoding="utf-8")

    DROPIN_DIR.mkdir(parents=True, exist_ok=True)
    drop_2d = DROPIN_DIR / "01-aiqiu-2d.json"
    drop_3d = DROPIN_DIR / "02-aiqiu-3d.json"
    drop_2d.write_text(out_2d.read_text(encoding="utf-8"), encoding="utf-8")
    drop_3d.write_text(out_3d.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"[AiQiu] Staged drop-in packs in {DROPIN_DIR}:")
    print(f"  - {drop_2d.name} ({out_2d.stat().st_size / 1024:.1f} KB)")
    print(f"  - {drop_3d.name} ({out_3d.stat().st_size / 1024:.1f} KB)")
    return drop_2d, drop_3d


def cleanup_imported_dropin_duplicates() -> None:
    """Removes redundant *.imported copies in dropin-packs after KuroCat persists them to wardrobe-skins."""
    if not DROPIN_DIR.is_dir():
        return
    removed = 0
    for f in DROPIN_DIR.glob("*.imported"):
        try:
            f.unlink()
            removed += 1
        except OSError:
            pass
    if removed:
        print(f"[AiQiu] Cleaned {removed} redundant .imported backup file(s) from {DROPIN_DIR}")


def restart_kurocat_desktop() -> None:
    """Cleanly starts/restarts KuroCat in the user's systemd desktop scope."""
    unit_file = Path.home() / ".config" / "systemd" / "user" / "kurocat.service"
    subprocess.run(["systemctl", "--user", "stop", "kurocat.service"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["pkill", "-TERM", "-x", "KuroCat"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.6)

    if unit_file.is_file():
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
        subprocess.run(["systemctl", "--user", "reset-failed", "kurocat.service"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["systemctl", "--user", "start", "kurocat.service"], check=True)
    else:
        display = os.environ.get("DISPLAY", ":1")
        xauth = os.environ.get("XAUTHORITY", f"/run/user/{os.getuid()}/gdm/Xauthority")
        subprocess.run(
            [
                "systemd-run",
                "--user",
                "--unit=kurocat",
                "--collect",
                "-p",
                f"Environment=DISPLAY={display}",
                "-p",
                f"Environment=XAUTHORITY={xauth}",
                str(KUROCAT_BIN),
            ],
            check=True,
        )
    for _ in range(20):
        time.sleep(0.35)
        h = check_health()
        if h and h.get("ok"):
            print(f"[AiQiu] KuroCat v{h.get('version')} is live on desktop!")
            return
    raise RuntimeError("KuroCat did not respond on http://127.0.0.1:27420/health within timeout.")


def run_dance_combo() -> None:
    """Multi-beat interactive SuperMimic robot dance routine on desktop!"""
    mcp_call(
        "trigger_action",
        {"action": "curious", "source": "爱湫 · AIQ", "text": "SuperMimic 机械律动准备 🎵", "ttlMs": 2200, "sound": True},
    )
    time.sleep(0.9)
    mcp_call(
        "set_agent_status",
        {"status": "working", "autoType": True, "source": "爱湫 · AIQ", "text": "左右机械臂节拍律动中 ⚡", "ttlMs": 2600},
    )
    time.sleep(1.8)
    mcp_call(
        "set_agent_status",
        {"status": "thinking", "autoType": False, "source": "爱湫 · AIQ", "text": "招牌托腮 Pose 定格 ✨", "ttlMs": 2200},
    )
    time.sleep(1.5)
    mcp_call("trigger_action", {"action": "boop", "sound": False})
    mcp_call(
        "set_agent_status",
        {"status": "done", "source": "爱湫 · AIQ", "text": "爱湫律动表演完成！💚", "ttlMs": 4500, "sound": True},
    )
    print("[AiQiu] Dance routine completed!")


def main(argv: list[str]) -> int:
    cmd = (argv[1] if len(argv) > 1 else "status").lower()
    extra_msg = " ".join(argv[2:]).strip()

    if cmd == "_stage_only":
        build_and_stage_packages()
        return 0

    if cmd in ("start", "restart"):
        restart_kurocat_desktop()
        time.sleep(0.8)
        mcp_call("trigger_action", {"action": "wake", "source": "爱湫 · AIQ", "text": "爱湫上线待命！🤖💚", "ttlMs": 4500, "sound": True})
        return 0

    if cmd == "stop":
        subprocess.run(["systemctl", "--user", "stop", "kurocat.service"], check=False)
        subprocess.run(["pkill", "-TERM", "-x", "KuroCat"], check=False)
        print("[AiQiu] Stopped desktop pet.")
        return 0

    if cmd in ("rebuild", "install"):
        build_and_stage_packages()
        restart_kurocat_desktop()
        time.sleep(1.0)
        cleanup_imported_dropin_duplicates()
        # Apply low-overhead 30 FPS eco frame cap & fullscreen yield by default
        mcp_call("update_settings", {"fpsCap": 30, "yieldOnFullscreen": True})
        mcp_call(
            "trigger_action",
            {
                "action": "happy",
                "source": "爱湫 · AIQ",
                "text": "嗨！我是爱湫，轻量化节能版已就位 🤖💚",
                "ttlMs": 4500,
                "sound": False,
            },
        )
        return 0

    if cmd == "eco":
        sub = (argv[2] if len(argv) > 2 else "on").lower()
        if sub == "off":
            mcp_call("update_settings", {"fpsCap": 0, "soundEnabled": True, "soundMuted": False})
            print("[AiQiu] Eco mode OFF (60 FPS + sound enabled)")
        elif sub == "2d":
            mcp_call(
                "update_settings",
                {"catBreed": "aiqiu-2d", "renderMode": "2d", "fpsCap": 30, "yieldOnFullscreen": True, "soundEnabled": False, "soundMuted": True},
            )
            print("[AiQiu] Ultra-Eco 2D mode ON (Zero WebGL + 30 FPS + silent)")
        else:
            mcp_call(
                "update_settings",
                {"fpsCap": 30, "yieldOnFullscreen": True, "soundEnabled": False, "soundMuted": True},
            )
            print("[AiQiu] Eco mode ON (30 FPS + fullscreen yield + silent audio thread saving)")
        return 0

    if cmd == "3d":
        mcp_call("update_settings", {"catBreed": "aiqiu-3d", "renderMode": "3d"})
        mcp_call("trigger_action", {"action": "happy", "source": "爱湫 · AIQ", "text": "已切换至 爱湫 3D 机甲模式 🤖", "ttlMs": 3500})
        print("[AiQiu] Switched to aiqiu-3d (3D Skinned IK Mode)")
        return 0

    if cmd == "2d":
        mcp_call("update_settings", {"catBreed": "aiqiu-2d", "renderMode": "2d"})
        mcp_call("trigger_action", {"action": "happy", "source": "爱湫 · AIQ", "text": "已切换至 爱湫 2D 灵动表情模式 ✨", "ttlMs": 3500})
        print("[AiQiu] Switched to aiqiu-2d (2D Multi-Expression Mode)")
        return 0

    if cmd == "dance":
        run_dance_combo()
        return 0

    action_presets = {
        "greet":   ("happy",   extra_msg or "嗨！我是爱湫，今天一起搞定实验吧 🤖✨"),
        "happy":   ("happy",   extra_msg or "开心能量满格！💚"),
        "pat":     ("pet",     extra_msg or "嘿嘿，摸头充电 +100% ☺️"),
        "boop":    ("boop",    extra_msg or "呜哇！眉骨传感器被戳啦 >_<"),
        "curious": ("curious", extra_msg or "嗯？屏幕上有新发现？👀"),
        "dizzy":   ("dizzy",   extra_msg or "IMU 陀螺仪有点晕乎乎 @_@"),
        "angry":   ("angry",   extra_msg or "哼，波浪眉警告！😤"),
        "sleep":   ("sleep",   extra_msg or "进入低功耗打盹待机… 💤"),
        "wake":    ("wake",    extra_msg or "传感器唤醒，爱湫随时待命！⚡"),
    }
    if cmd in action_presets:
        act, msg = action_presets[cmd]
        mcp_call("trigger_action", {"action": act, "source": "爱湫 · AIQ", "text": msg, "ttlMs": 4500, "sound": act in ("happy", "wake")})
        print(f"[AiQiu] Triggered '{act}': {msg}")
        return 0

    companion_presets = {
        "think": ("thinking", False, extra_msg or "爱湫正在托腮思考方案… 🤔"),
        "work":  ("working",  True,  extra_msg or "爱湫双臂高速执行任务中 ⚡"),
        "done":  ("done",     False, extra_msg or "任务圆满完成！🎉"),
        "idle":  ("idle",     False, ""),
    }
    if cmd in companion_presets:
        st, auto_type, msg = companion_presets[cmd]
        args: Dict[str, Any] = {"status": st, "source": "爱湫 · AIQ", "autoType": auto_type, "ttlMs": 30000 if st in ("thinking", "working") else 5000}
        if msg:
            args["text"] = msg
        mcp_call("set_agent_status", args)
        print(f"[AiQiu] Companion status -> {st}: {msg}")
        return 0

    if cmd == "status":
        h = check_health()
        print("Health:", json.dumps(h, ensure_ascii=False))
        if h and h.get("ok"):
            res = mcp_call("get_settings", {})
            txt = res.get("content", [{}])[0].get("text", "{}")
            s = json.loads(txt)
            print(f"Active Character: {s.get('catBreed')} | Render Mode: {s.get('renderMode')} | Scale: {s.get('scale')}")
        return 0

    print(__doc__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
