"""
Linux 系统资源隔离、单 E-Core L2 缓存簇亲和性探测与无竞态 systemd 服务生命周期管理.

核心系统级优化:
1. 单 4 核能效核 L2 缓存簇绑定 (如 i9-14900K 的 CPU 28-31):
   - 使 sched_getaffinity() 返回 4 而非 16/32，将 Rust Tokio / WebKit 线程池规模自动缩减 4x；
   - KuroCat <-> WebKitWebProcess 之间的 Cairo SHM 像素缓冲共享命中同一块 4MB L2 Cache，消除跨簇总线监听；
   - 100% 释放全部 P 核 (0-15) 与其余 75% E 核 (16-27) 给机器人控制/仿真负载。
2. JavaScriptCore 禁用重型第 4 层 B3 FTL JIT 编译器 (JSC_useFTLJIT=false) + 单 DFG/GC 标记线程:
   - 保留高速 Baseline/DFG JIT 满足 30 FPS 骨骼动画，削减 WebKitWebProcess 脏堆内存与后台编译线程。
3. 修复两项关键 Bug:
   - 修复停止服务时 KuroCat 退出钩子回写旧内存配置覆盖 settings.json 的竞态 Bug (改为先停止并轮询确认进程退出，再原子落盘配置)；
   - 修复 GDM DISPLAY=:1 环境下开机自启回退到 :0 导致窗口不可见及 .desktop 混用非标准自启字段的 Bug。
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Dict, List

from .mcp_client import check_health
from .packager import DROPIN_DIR, atomic_write_text, preset_silent_settings


def _parse_cpu_list(spec: str) -> List[int]:
    cpus: List[int] = []
    for part in spec.strip().split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, hi = part.split("-", 1)
            cpus.extend(range(int(lo), int(hi) + 1))
        else:
            cpus.append(int(part))
    return sorted(set(cpus))


def detect_ecore_l2_cluster() -> List[int]:
    """
    自动探测混合架构 CPU 中编号最高的一组单 L2 缓存共享能效核簇 (通常为 4 核，如 i9-14900K 的 [28, 29, 30, 31]).
    对于同构 CPU 返回空列表 (不限制核心掩码)。
    """
    sys_cpu = Path("/sys/devices/system/cpu")
    freqs: Dict[int, int] = {}
    if sys_cpu.is_dir():
        for p in sys_cpu.glob("cpu[0-9]*/cpufreq/cpuinfo_max_freq"):
            name = p.parent.parent.name
            if name[3:].isdigit():
                try:
                    freqs[int(name[3:])] = int(p.read_text(encoding="utf-8").strip())
                except Exception:
                    continue

    if not freqs:
        try:
            out = subprocess.check_output(["lscpu", "-e=CPU,MAXMHZ"], text=True, stderr=subprocess.DEVNULL)
            for line in out.splitlines()[1:]:
                parts = line.split()
                if len(parts) >= 2:
                    freqs[int(parts[0])] = int(float(parts[1]) * 1000)
        except Exception:
            return []

    if not freqs:
        return []

    max_freq = max(freqs.values())
    ecores = sorted(cpu for cpu, freq in freqs.items() if freq < max_freq * 0.90)
    if len(ecores) < 2:
        return []

    # 优先选择编号最末端的能效核所在的共享 L2 簇 (远离 CPU0 系统中断处理核心)
    anchor = ecores[-1]
    l2_file = sys_cpu / f"cpu{anchor}" / "cache" / "index2" / "shared_cpu_list"
    if l2_file.is_file():
        try:
            l2_cpus = [c for c in _parse_cpu_list(l2_file.read_text(encoding="utf-8")) if c in ecores]
            if len(l2_cpus) >= 2:
                return l2_cpus
        except Exception:
            pass

    return ecores[-4:] if len(ecores) >= 4 else ecores


def write_runtime_configs(project_dir: Path) -> List[int]:
    """原子生成/刷新 ~/.local/bin/KuroCat 包装层、systemd 服务单元、规范化桌面入口与全局 aiqiu 软链."""
    home = Path.home()
    bin_dir = home / ".local" / "bin"
    app_dir = home / ".local" / "share" / "applications"
    autostart_dir = home / ".config" / "autostart"
    systemd_dir = home / ".config" / "systemd" / "user"
    for d in (bin_dir, app_dir, autostart_dir, systemd_dir):
        d.mkdir(parents=True, exist_ok=True)

    wrapper_path = bin_dir / "KuroCat"
    wrapper_script = """#!/usr/bin/env bash
# AiQiu Silent Low-Footprint Wrapper for KuroCat (NVIDIA X11 + JSC/Skia Tuned)
if [ -z "${DISPLAY:-}" ] || [ -z "${XAUTHORITY:-}" ]; then
  while IFS='=' read -r k v; do
    case "${k}" in
      DISPLAY|XAUTHORITY|WAYLAND_DISPLAY|DBUS_SESSION_BUS_ADDRESS)
        [ -z "${!k:-}" ] && export "${k}=${v}"
        ;;
    esac
  done < <(systemctl --user show-environment 2>/dev/null || true)
fi
if [ -z "${DISPLAY:-}" ]; then
  for sock in /tmp/.X11-unix/X*; do
    if [ -S "${sock}" ]; then
      export DISPLAY=":${sock##*/X}"
      break
    fi
  done
  export DISPLAY="${DISPLAY:-:0}"
fi
if [ -z "${XAUTHORITY:-}" ]; then
  if [ -r "/run/user/$(id -u)/gdm/Xauthority" ]; then
    export XAUTHORITY="/run/user/$(id -u)/gdm/Xauthority"
  elif [ -r "${HOME}/.Xauthority" ]; then
    export XAUTHORITY="${HOME}/.Xauthority"
  fi
fi

export WEBKIT_DISABLE_DMABUF_RENDERER="${WEBKIT_DISABLE_DMABUF_RENDERER:-1}"
export WEBKIT_SKIA_CPU_PAINTING_THREADS="${WEBKIT_SKIA_CPU_PAINTING_THREADS:-2}"
export WEBKIT_SKIA_GPU_PAINTING_THREADS="${WEBKIT_SKIA_GPU_PAINTING_THREADS:-1}"
export WEBKIT_SKIA_MSAA_SAMPLE_COUNT="${WEBKIT_SKIA_MSAA_SAMPLE_COUNT:-0}"
export JSC_useFTLJIT="${JSC_useFTLJIT:-false}"
export JSC_numberOfDFGCompilerThreads="${JSC_numberOfDFGCompilerThreads:-1}"
export JSC_numberOfGCMarkers="${JSC_numberOfGCMarkers:-1}"
export MALLOC_ARENA_MAX="${MALLOC_ARENA_MAX:-2}"

exec "${HOME}/.local/lib/kurocat/KuroCat" "$@"
"""
    atomic_write_text(wrapper_path, wrapper_script, mode=0o755)

    lower_link = bin_dir / "kurocat"
    if lower_link.is_symlink() or lower_link.exists():
        lower_link.unlink(missing_ok=True)
    lower_link.symlink_to(wrapper_path)

    ctl_path = (project_dir / "aiqiu_ctl.py").resolve()
    if ctl_path.is_file():
        os.chmod(ctl_path, 0o755)
        aiqiu_link = bin_dir / "aiqiu"
        if aiqiu_link.is_symlink() or aiqiu_link.exists():
            aiqiu_link.unlink(missing_ok=True)
        aiqiu_link.symlink_to(ctl_path)

    cluster = detect_ecore_l2_cluster()
    affinity_line = f"CPUAffinity={' '.join(str(c) for c in cluster)}\n" if cluster else ""
    service_unit = f"""[Unit]
Description=KuroCat Desktop Pet (AiQiu Silent L2-Cluster Isolated Edition)
After=graphical-session.target

[Service]
Type=simple
ExecStart={wrapper_path}
Nice=10
CPUWeight=20
CPUQuota=30%
IOSchedulingClass=idle
MemoryHigh=320M
MemoryMax=520M
{affinity_line}Restart=on-failure
RestartSec=2

[Install]
WantedBy=graphical-session.target
"""
    atomic_write_text(systemd_dir / "kurocat.service", service_unit)

    start_cmd = (
        "/bin/sh -c 'systemctl --user import-environment DISPLAY XAUTHORITY WAYLAND_DISPLAY "
        "DBUS_SESSION_BUS_ADDRESS >/dev/null 2>&1 || true; exec systemctl --user start kurocat.service'"
    )
    base_desktop = f"""[Desktop Entry]
Type=Application
Name=KuroCat
Comment=AiQiu Desktop Pet (Silent Edition)
Exec={start_cmd}
StartupWMClass=KuroCat
Icon=KuroCat
Categories=Utility;
Terminal=false
"""
    atomic_write_text(app_dir / "KuroCat.desktop", base_desktop)
    atomic_write_text(autostart_dir / "kurocat.desktop", base_desktop + "X-GNOME-Autostart-enabled=true\n")

    subprocess.run(["update-desktop-database", str(app_dir)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return cluster


def _is_kurocat_running() -> bool:
    uid = str(os.getuid())
    res = subprocess.run(
        ["pgrep", "-u", uid, "-x", "KuroCat"],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return res.returncode == 0


def stop_service(timeout: float = 4.0) -> None:
    """停止 systemd 服务并轮询等待 KuroCat 主进程彻底退出，防止退出回写与新配置产生竞态."""
    subprocess.run(["systemctl", "--user", "stop", "kurocat.service"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["pkill", "-TERM", "-u", str(os.getuid()), "-x", "KuroCat"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _is_kurocat_running():
            return
        time.sleep(0.08)

    subprocess.run(["pkill", "-KILL", "-u", str(os.getuid()), "-x", "KuroCat"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.1)


def restart_service(project_dir: Path | None = None, preferred_breed: str | None = None) -> None:
    """无竞态重启: 刷新运行配置 -> 彻底停止旧进程 -> 清除旧 2D 残留并原子写入配置 -> 启动并等待 /health 就绪."""
    if project_dir is not None:
        write_runtime_configs(project_dir)

    stop_service()
    preset_silent_settings(preferred_breed=preferred_breed)

    subprocess.run(
        ["systemctl", "--user", "import-environment", "DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["systemctl", "--user", "reset-failed", "kurocat.service"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["systemctl", "--user", "start", "kurocat.service"], check=True)

    for _ in range(25):
        time.sleep(0.32)
        h = check_health()
        if h and h.get("ok"):
            for f in DROPIN_DIR.glob("*.imported"):
                f.unlink(missing_ok=True)
            return
    raise RuntimeError("KuroCat 启动超时 (http://127.0.0.1:27420/health 未响应)")
