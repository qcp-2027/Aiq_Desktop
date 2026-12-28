#!/usr/bin/env python3
"""
爱湫 (AiQiu) 纯 3D 模块化桌宠无声控制台 (多装扮 & 三场景垂钓增强版).

用法:
  aiqiu bootstrap              # 免 sudo 一键拉取内核、配置单 L2 能效核簇隔离并部署四款 3D 爱湫
  aiqiu upgrade                # 双源校验升级官方最新 KuroCat Linux 发行版并热重载爱湫
  aiqiu rebuild                # 纯内存重新构建四款 3D 爱湫资产包、清除旧 2D 残留并热重载上屏
  aiqiu extract                # 从参考目录 eir_model_editor 重新提取真实雕刻网格与贴图
  aiqiu start / stop           # 启动 / 停止桌宠服务 (kurocat.service)

  --- 多样化 3D 主题换装 ---
  aiqiu skin std               # 切换「🤖 爱湫 · 元气标准」(或 `aiqiu 3d`)
  aiqiu skin angler            # 切换「🎣 爱湫 · 海钓达人」(3D 编织渔夫草帽 + 红白浮漂腰挂)
  aiqiu skin explorer          # 切换「🚀 爱湫 · 星际探索」(3D 能量竹蜻蜓旋翼 + 双喷口背包)
  aiqiu skin champion          # 切换「👑 爱湫 · 金冠大师」(3D 宝石黄金小皇冠 + 暖红围巾)

  --- 3D 垂钓与水族箱管家 ---
  aiqiu fish [start|auto|manual] # 换上 3D 海钓草帽装并切换 自动陪伴抛收竿 / 手动控竿博弈
  aiqiu fish [casual|focus]      # 切换 休闲无限抛竿 / 防摸鱼打字攒竿 模式
  aiqiu fish [gold|classic]      # 切换 黄金鱼竿 / 经典鱼竿 装备
  aiqiu fish dex                 # 查看爱湫渔获图鉴、黄金鱼竿与水族箱珍稀鱼种统计

  --- 多样化灵动互动剧本 ---
  aiqiu dance                  # SuperMimic 机械臂节拍律动 + 招牌托腮定格连招
  aiqiu patrol                 # 实验室多传感器巡检连招
  aiqiu cheer [贺词]           # 实验突破 / 大鱼入篓欢呼庆祝连招
  aiqiu fortune                # 抽取爱湫每日科研与海钓幸运签
  aiqiu pomodoro [分钟]        # 开启纯无声番茄专注伴学计时 (默认 25 分钟)
  aiqiu greet / happy / pat / boop / curious / dizzy / angry / sleep / wake [台词]
  aiqiu think / work / done / idle [说明]
  aiqiu status                 # 查看当前运行健康度、3D 装扮、垂钓战报与 L2 能效核簇绑定
  aiqiu test                   # 运行 3D 网格拓扑、多装扮与运行时不变量自动化自检套件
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
    SKIN_ALIASES,
    check_health,
    configure_fishing,
    detect_ecore_l2_cluster,
    get_fishing_summary,
    mcp_call,
    restart_service,
    run_cheer_routine,
    run_dance_routine,
    run_fortune_draw,
    run_patrol_routine,
    run_pomodoro_focus,
    set_companion,
    stage_packages_in_memory,
    stop_service,
    switch_3d_variant,
    trigger,
    upgrade_kurocat_binary,
)
from aiqiu.theme import SILENT_ECO_DEFAULTS  # noqa: E402


def _ensure_imaging_python(args: list[str]) -> bool:
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
        return False
    except ImportError:
        sys_py = Path("/usr/bin/python3")
        if sys_py.is_file() and Path(sys.executable).resolve() != sys_py.resolve():
            res = subprocess.run([str(sys_py), "-B", str(Path(__file__).resolve()), *args], check=False)
            raise SystemExit(res.returncode)
        return False


def _run_self_tests() -> int:
    _ensure_imaging_python(["test"])
    res = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", str(PROJECT_DIR / "tests"), "-v"],
        cwd=str(PROJECT_DIR),
        check=False,
    )
    return res.returncode


def main(argv: list[str]) -> int:
    cmd = (argv[1] if len(argv) > 1 else "status").lower()
    sub = argv[2] if len(argv) > 2 else ""
    msg = " ".join(argv[2:]).strip()

    try:
        if cmd == "_stage":
            stage_packages_in_memory()
            return 0

        if cmd == "test":
            return _run_self_tests()

        if cmd == "extract":
            _ensure_imaging_python(argv[1:])
            from aiqiu.model3d import extract_from_eir_model_editor
            from aiqiu.model3d.eir_extractor import DEFAULT_EDITOR_ROOT

            editor_dir = Path(sub).expanduser().resolve() if sub else DEFAULT_EDITOR_ROOT
            stats = extract_from_eir_model_editor(editor_dir)
            print("[AiQiu-3D] 已从参考模型工程更新真实雕刻基准网格:", json.dumps(stats, ensure_ascii=False))
            return 0

        if cmd == "bootstrap":
            tag = upgrade_kurocat_binary(force_reinstall=False)
            stage_packages_in_memory(entry_script=Path(__file__))
            restart_service(project_dir=PROJECT_DIR, preferred_breed="aiqiu-3d")
            time.sleep(0.8)
            mcp_call("update_settings", SILENT_ECO_DEFAULTS)
            trigger("happy", f"嗨！全新 3D 爱湫四套装扮已就绪 (KuroCat {tag}) 🤖💚")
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
            trigger("happy", "嗨！全新可爱比例 3D 爱湫已就位待命 🤖💚")
            return 0

        if cmd in ("start", "restart"):
            restart_service(project_dir=PROJECT_DIR)
            time.sleep(0.6)
            trigger("wake", msg or "爱湫 3D 上线待命 🤖💚")
            return 0

        if cmd == "stop":
            stop_service()
            print("[AiQiu] 桌宠服务已安全停止。")
            return 0

        if cmd == "2d":
            print("[AiQiu] 2D 版爱湫已按要求移除，当前仅保留纯 3D 高精多装扮爱湫。可执行 `aiqiu skin std|angler|explorer|champion` 切换 3D 造型。")
            return 1

        if cmd == "skin":
            vid = switch_3d_variant(sub or "std")
            print(f"[AiQiu] 已切换至 3D 装扮: {vid}")
            return 0

        if cmd in SKIN_ALIASES and cmd != "fish" and cmd != "fishing":
            vid = switch_3d_variant(cmd)
            print(f"[AiQiu] 已切换至 3D 装扮: {vid}")
            return 0

        if cmd in ("fish", "fishing"):
            report = configure_fishing(sub, project_dir=PROJECT_DIR)
            print(report)
            return 0

        if cmd == "dance":
            run_dance_routine()
            return 0

        if cmd == "patrol":
            run_patrol_routine()
            return 0

        if cmd == "cheer":
            run_cheer_routine(msg)
            return 0

        if cmd == "fortune":
            print(run_fortune_draw())
            return 0

        if cmd == "pomodoro":
            print(run_pomodoro_focus(sub))
            return 0

        actions = {
            "greet":   ("happy",   msg or "嗨！我是爱湫，一起搞定实验、出海钓鱼吧 🤖✨"),
            "happy":   ("happy",   msg or "开心能量满格 💚"),
            "pat":     ("pet",     msg or "摸头充电 +100% ☺️"),
            "boop":    ("boop",    msg or "波浪眉传感器被戳啦 >_<"),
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
            print(get_fishing_summary())
            return 0

        print(__doc__)
        return 1
    except (McpOfflineError, ValueError) as exc:
        print(f"[AiQiu] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
