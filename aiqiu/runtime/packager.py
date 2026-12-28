"""
原子文件写入、无声配置预置与纯内存 Drop-in 资产包生成器.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict

from ..theme import SILENT_ECO_DEFAULTS, make_kurocat_skin_theme

CONFIG_DIR = Path.home() / ".config" / "kuro-cat-pet"
SETTINGS_FILE = CONFIG_DIR / "settings.json"
DROPIN_DIR = CONFIG_DIR / "dropin-packs"


def atomic_write_bytes(path: Path, data: bytes, mode: int = 0o644) -> None:
    """同目录临时文件 + fsync + os.replace 原子落盘，杜绝半截损坏文件与孤儿临时文件."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=str(path.parent),
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as f:
            tmp_path = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def atomic_write_text(path: Path, content: str, mode: int = 0o644) -> None:
    atomic_write_bytes(path, content.encode("utf-8"), mode=mode)


def preset_silent_settings() -> None:
    """原子合并写入无声 + 30 FPS + 全屏退让默认设置 (需在 KuroCat 进程完全退出后调用以防退出回写覆盖)."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    data: Dict[str, Any] = {}
    if SETTINGS_FILE.is_file():
        try:
            loaded = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}
    data.update(SILENT_ECO_DEFAULTS)
    atomic_write_text(SETTINGS_FILE, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def stage_packages_in_memory(entry_script: Path | None = None) -> Dict[str, int]:
    """在内存中即时生成 3D GLB 与 2D 图层，并原子写入 KuroCat dropin-packs 热导入目录."""
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
    except ImportError:
        sys_py = Path("/usr/bin/python3")
        if entry_script is not None and sys_py.is_file() and Path(sys.executable).resolve() != sys_py.resolve():
            subprocess.run([str(sys_py), "-B", str(entry_script.resolve()), "_stage"], check=True)
            return {}
        raise RuntimeError("缺少 numpy 或 Pillow，请安装 python3-numpy python3-pil。")

    from ..model3d import build_aiqiu_glb
    from ..sprite2d import build_all_2d_layers, to_data_url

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
        "skin": make_kurocat_skin_theme("aiqiu-2d", "爱湫 · 2D灵动"),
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
        "skin": make_kurocat_skin_theme("aiqiu-3d", "爱湫 · 3D机甲"),
        "accessories": empty_acc,
        "glb3d": {
            "assetId": "aiqiu-3d-rig-v2",
            "dataUrl": glb_url,
            "scale": 1.66,
            "offsetY": -0.68,
            "facingYaw": 0.0,
            "showKuroKeyboard": True,
        },
    }

    DROPIN_DIR.mkdir(parents=True, exist_ok=True)
    for stale in DROPIN_DIR.glob("*.imported"):
        stale.unlink(missing_ok=True)

    raw_2d = json.dumps(pkg_2d, ensure_ascii=False, separators=(",", ":"))
    raw_3d = json.dumps(pkg_3d, ensure_ascii=False, separators=(",", ":"))
    atomic_write_text(DROPIN_DIR / "01-aiqiu-2d.json", raw_2d)
    atomic_write_text(DROPIN_DIR / "02-aiqiu-3d.json", raw_3d)
    return {
        "glb_bytes": len(glb_bytes),
        "thumb_bytes": len(thumb_bytes),
        "pkg_2d_bytes": len(raw_2d.encode("utf-8")),
        "pkg_3d_bytes": len(raw_3d.encode("utf-8")),
    }
