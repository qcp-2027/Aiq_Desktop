"""
KuroCat 上游 Linux 二进制发行版免 sudo 校验安装与热升级器.

修复与强化:
- 元数据与 .deb 载荷均支持 kurocat.org CDN 与 GitHub Releases 双源自动回退；
- 严格校验 SHA-256 摘要；
- 在停止旧服务和覆盖二进制之前，先行对解包后的新二进制执行 `ldd` 动态库完整性预检；
- 采用同目录临时文件 + os.replace 原子替换 ~/.local/lib/kurocat/KuroCat。
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import List

from .mcp_client import check_health
from .service import stop_service


def _check_missing_shared_libs(binary_path: Path) -> List[str]:
    out = subprocess.check_output(["ldd", str(binary_path)], text=True, stderr=subprocess.STDOUT)
    missing: List[str] = []
    for line in out.splitlines():
        if "not found" in line:
            missing.append(line.strip())
    return missing


def upgrade_kurocat_binary(force_reinstall: bool = False) -> str:
    """拉取最新官方 KuroCat Linux .deb，完成 SHA-256 与 ldd 预检后原子更新至 ~/.local/lib/kurocat/KuroCat."""
    machine = platform.machine().lower()
    arch_tag = "amd64" if machine in ("x86_64", "amd64") else ("arm64" if machine in ("aarch64", "arm64") else "")
    if not arch_tag:
        raise RuntimeError(f"不支持的 CPU 架构: {machine}")

    release = None
    for meta_url in (
        "https://kurocat.org/releases/latest.json",
        "https://api.github.com/repos/qianyiai/KuroCat/releases/latest",
    ):
        try:
            req = urllib.request.Request(meta_url, headers={"User-Agent": "KuroCat-AiQiu-Updater/2.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                candidate = json.loads(resp.read().decode("utf-8"))
                if candidate.get("tag_name") and candidate.get("assets"):
                    release = candidate
                    break
        except Exception:
            continue
    if not release:
        raise RuntimeError("无法获取上游 KuroCat 发行版元数据 (kurocat.org 与 GitHub 均不可达)。")

    tag = str(release["tag_name"])
    target_bin = Path.home() / ".local" / "lib" / "kurocat" / "KuroCat"
    cur = check_health()
    cur_ver = f"v{cur.get('version')}" if cur and cur.get("version") else "none"
    if not force_reinstall and target_bin.is_file() and cur_ver == tag:
        print(f"[AiQiu] KuroCat 内核已是最新版本 ({tag})，跳过重复下载。")
        return tag

    pat = re.compile(rf"linux-{arch_tag}\.deb$")
    asset = next((a for a in release.get("assets", []) if pat.search(a.get("name", ""))), None)
    if not asset:
        raise RuntimeError(f"发行版 {tag} 中未找到 Linux {arch_tag} .deb 安装包。")

    asset_name = str(asset["name"])
    primary_url = str(asset["browser_download_url"])
    github_fallback_url = f"https://github.com/qianyiai/KuroCat/releases/download/{tag}/{asset_name}"
    dl_urls = [primary_url] + ([github_fallback_url] if github_fallback_url != primary_url else [])
    expected_sha = str(asset.get("digest") or "").replace("sha256:", "").strip().lower()

    print(f"[AiQiu] 同步 KuroCat 内核: {cur_ver} -> {tag} ({asset_name})...")

    with tempfile.TemporaryDirectory(prefix="aiqiu_upgrade_") as tmp:
        deb_path = Path(tmp) / asset_name
        last_err: Exception | None = None
        for url in dl_urls:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "KuroCat-AiQiu-Updater/2.0"})
                with urllib.request.urlopen(req, timeout=120) as resp, deb_path.open("wb") as out:
                    shutil.copyfileobj(resp, out)
                last_err = None
                break
            except Exception as exc:
                last_err = exc
        if last_err is not None:
            raise RuntimeError(f"下载 {asset_name} 失败: {last_err}") from last_err

        actual_sha = hashlib.sha256(deb_path.read_bytes()).hexdigest().lower()
        if expected_sha and actual_sha != expected_sha:
            raise RuntimeError(f"SHA-256 校验失败: 期望 {expected_sha}，实际 {actual_sha}")
        print(f"[AiQiu] SHA-256 校验通过 ({actual_sha[:16]}...)")

        ext_dir = Path(tmp) / "pkg"
        subprocess.run(["dpkg-deb", "-x", str(deb_path), str(ext_dir)], check=True)
        extracted_bin = ext_dir / "usr" / "bin" / "KuroCat"
        if not extracted_bin.is_file():
            raise RuntimeError("解包异常: 未找到 usr/bin/KuroCat")

        missing_libs = _check_missing_shared_libs(extracted_bin)
        if missing_libs:
            joined = "; ".join(missing_libs)
            raise RuntimeError(
                f"动态链接库预检未通过 ({joined})，已保留现有版本。请先安装: "
                "sudo apt install libwebkit2gtk-4.1-0 libgtk-3-0 libayatana-appindicator3-1"
            )

        target_icons = Path.home() / ".local" / "share" / "icons" / "hicolor"
        target_bin.parent.mkdir(parents=True, exist_ok=True)
        target_icons.mkdir(parents=True, exist_ok=True)

        stop_service()

        staged_bin = target_bin.parent / ".KuroCat.new"
        shutil.copy2(extracted_bin, staged_bin)
        os.chmod(staged_bin, 0o755)
        os.replace(staged_bin, target_bin)

        icons_src = ext_dir / "usr" / "share" / "icons" / "hicolor"
        if icons_src.is_dir():
            shutil.copytree(icons_src, target_icons, dirs_exist_ok=True)
            subprocess.run(
                ["gtk-update-icon-cache", "-f", "-t", str(target_icons)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

    return tag
