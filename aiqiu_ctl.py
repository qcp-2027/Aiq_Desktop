#!/usr/bin/env python3
"""
爱湫 (AiQiu) 模块化桌宠无声控制台.

用法:
  aiqiu bootstrap          # 首次免 sudo 一键拉取内核、配置单 L2 能效核簇隔离并上屏
  aiqiu upgrade            # 校验升级官方最新 KuroCat Linux 发行版并热重载爱湫
  aiqiu rebuild            # 纯内存构建 3D/2D 资产包、刷新运行配置并热重载上屏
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
  aiqiu status             # 查看当前运行健康度、角色模式与能效核簇绑定
  aiqiu test               # 运行 3D/2D/运行时完整性自动化自检套件
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

PROJECT_DIR = Path(__file__).resolve().parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from aiqiu.runtime import (  # noqa: E402
    McpOfflineError,
    check_health,
    detect_ecore_l2_cluster,
    mcp_call,
    restart_service,
    set_companion,
    stage_packages_in_memory,
    stop_service,
    trigger,
    upgrade_kurocat_binary,
)
from aiqiu.theme import SILENT_ECO_DEFAULTS  # noqa: E402


def _run_self_tests() -> int:
    py_exe = sys.executable
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
    except ImportError:
        if Path("/usr/bin/python3").is_file():
            py_exe = "/usr/bin/python3"
    res = subprocess.run(
        [py_exe, "-B", "-m", "unittest", "discover", "-s", str(PROJECT_DIR / "tests"), "-v"],
        cwd=str(PROJECT_DIR),
        check=False,
    )
    return res.returncode


def main(argv: list[str]) -> int:
    cmd = (argv[1] if len(argv) > 1 else "status").lower()
    msg = " ".join(argv[2:]).strip()

    try:
        if cmd == "_stage":
            stage_packages_in_memory()
            return 0

        if cmd == "test":
            return _run_self_tests()

        if cmd == "bootstrap":
            tag = upgrade_kurocat_binary(force_reinstall=False)
            stage_packages_in_memory(entry_script=Path(__file__))
            restart_service(project_dir=PROJECT_DIR)
            time.sleep(0.8)
            mcp_call("update_settings", SILENT_ECO_DEFAULTS)
            trigger("happy", f"嗨！爱湫已部署就绪 (KuroCat {tag}) 🤖💚")
            return 0

        if cmd == "upgrade":
            tag = upgrade_kurocat_binary(force_reinstall=False)
            stage_packages_in_memory(entry_script=Path(__file__))
            restart_service(project_dir=PROJECT_DIR)
            time.sleep(0.8)
            mcp_call("update_settings", SILENT_ECO_DEFAULTS)
            trigger("happy", f"已同步升级至 KuroCat {tag} 🤖💚")
            return 0

        if cmd in ("rebuild", "install"):
            stage_packages_in_memory(entry_script=Path(__file__))
            restart_service(project_dir=PROJECT_DIR)
            time.sleep(0.8)
            mcp_call("update_settings", SILENT_ECO_DEFAULTS)
            trigger("happy", "嗨！我是爱湫，已就位待命 🤖💚")
            return 0

        if cmd in ("start", "restart"):
            restart_service(project_dir=PROJECT_DIR)
            time.sleep(0.6)
            trigger("wake", msg or "爱湫上线待命 🤖💚")
            return 0

        if cmd == "stop":
            stop_service()
            print("[AiQiu] 桌宠服务已安全停止。")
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
            cluster = detect_ecore_l2_cluster()
            print("Health:", json.dumps(h, ensure_ascii=False))
            print("E-Core L2 Cluster:", " ".join(str(c) for c in cluster) if cluster else "auto (uniform CPU)")
            if h and h.get("ok"):
                s = json.loads(mcp_call("get_settings", {}).get("content", [{}])[0].get("text", "{}"))
                print(
                    f"Character: {s.get('catBreed')} | Mode: {s.get('renderMode')} | "
                    f"FPS: {s.get('fpsCap')} | Sound: {'off' if not s.get('soundEnabled') else 'on'}"
                )
            return 0

        print(__doc__)
        return 1
    except McpOfflineError as exc:
        print(f"[AiQiu] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
