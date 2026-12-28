"""
原子文件写入、旧版 2D 残留皮肤彻底清除与纯内存 3D 多装扮 Drop-in 资产包生成器.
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

from ..theme import AIQIU_3D_VARIANTS, SILENT_ECO_DEFAULTS, make_kurocat_skin_theme

CONFIG_DIR = Path.home() / ".config" / "kuro-cat-pet"
SETTINGS_FILE = CONFIG_DIR / "settings.json"
CATS_FILE = CONFIG_DIR / "cats.json"
WARDROBE_FILE = CONFIG_DIR / "wardrobe.json"
DROPIN_DIR = CONFIG_DIR / "dropin-packs"
WARDROBE_SKINS_DIR = CONFIG_DIR / "wardrobe-skins"
WARDROBE_THUMBS_DIR = CONFIG_DIR / "wardrobe-thumbs"

LEGACY_2D_ID = "aiqiu-2d"
OBSOLETE_SKIN_IDS = (LEGACY_2D_ID, "aiqiu-angler", "aiqiu-explorer", "aiqiu-champion")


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


def purge_legacy_2d_skin() -> None:
    """彻底清除历史 2D 爱湫 (aiqiu-2d) 及非规范旧 ID 在衣橱、缩略图、猫列表与设置中的所有磁盘残留."""
    for f in (
        DROPIN_DIR / "01-aiqiu-2d.json",
        DROPIN_DIR / "01-aiqiu-2d.json.imported",
    ):
        f.unlink(missing_ok=True)
    for obs_id in OBSOLETE_SKIN_IDS:
        for f in (
            WARDROBE_SKINS_DIR / f"{obs_id}.json",
            WARDROBE_THUMBS_DIR / f"cat-2d-{obs_id}.thumb",
            WARDROBE_THUMBS_DIR / f"cat-3d-{obs_id}.thumb",
        ):
            f.unlink(missing_ok=True)

    if CATS_FILE.is_file():
        try:
            cats = json.loads(CATS_FILE.read_text(encoding="utf-8"))
            if isinstance(cats, list):
                filtered = [c for c in cats if not (isinstance(c, dict) and c.get("id") in OBSOLETE_SKIN_IDS)]
                if len(filtered) != len(cats):
                    atomic_write_text(CATS_FILE, json.dumps(filtered, ensure_ascii=False, indent=2) + "\n")
        except Exception:
            pass

    if WARDROBE_FILE.is_file():
        try:
            wd = json.loads(WARDROBE_FILE.read_text(encoding="utf-8"))
            if isinstance(wd, dict):
                changed = False
                skins = wd.get("importedSkins")
                if isinstance(skins, list):
                    new_skins = [s for s in skins if not (isinstance(s, dict) and s.get("id") in OBSOLETE_SKIN_IDS)]
                    if len(new_skins) != len(skins):
                        wd["importedSkins"] = new_skins
                        changed = True
                if wd.get("activeAssetSkinId") in OBSOLETE_SKIN_IDS:
                    wd["activeAssetSkinId"] = "aiqiu-3d"
                    changed = True
                if changed:
                    atomic_write_text(WARDROBE_FILE, json.dumps(wd, ensure_ascii=False, indent=2) + "\n")
        except Exception:
            pass


def preset_silent_settings(preferred_breed: str | None = None) -> None:
    """原子合并写入纯 3D + 无声 + 30 FPS + 全屏退让配置，并淘汰旧 aiqiu-2d 选中项."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    purge_legacy_2d_skin()

    data: Dict[str, Any] = {}
    if SETTINGS_FILE.is_file():
        try:
            loaded = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}

    data.update(SILENT_ECO_DEFAULTS)
    if preferred_breed and preferred_breed in AIQIU_3D_VARIANTS:
        data["catBreed"] = preferred_breed
    elif data.get("catBreed") in (None, "", *OBSOLETE_SKIN_IDS):
        data["catBreed"] = "aiqiu-3d"

    atomic_write_text(SETTINGS_FILE, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def stage_packages_in_memory(entry_script: Path | None = None) -> Dict[str, int]:
    """在内存中即时生成全部 4 款纯 3D 爱湫主题资产包，并原子写入 KuroCat dropin-packs 目录."""
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
    except ImportError:
        sys_py = Path("/usr/bin/python3")
        if entry_script is not None and sys_py.is_file() and Path(sys.executable).resolve() != sys_py.resolve():
            subprocess.run([str(sys_py), "-B", str(entry_script.resolve()), "_stage"], check=True)
            return {}
        raise RuntimeError("缺少 numpy 或 Pillow，请安装 python3-numpy python3-pil。")

    from ..model3d import build_aiqiu_variant_bundle

    DROPIN_DIR.mkdir(parents=True, exist_ok=True)
    for old_file in DROPIN_DIR.glob("*"):
        if old_file.is_file():
            old_file.unlink(missing_ok=True)

    empty_acc = {"headTop": None, "face": None, "neck": None, "headset": False}
    stats: Dict[str, int] = {}

    # KuroCat ingest_dropin_packs 按文件名升序导入，每次 pinnedFirst=True 会头插到 imported_skins[0]
    # 并更新 active_asset_skin_id；逆序编号可确保最终衣橱置顶顺序恰好为: 标准 -> 海钓 -> 探索 -> 金冠，且默认激活标准版!
    ordered_variants = list(reversed(list(AIQIU_3D_VARIANTS.items())))
    for idx, (variant_id, meta) in enumerate(ordered_variants, start=1):
        glb_bytes, thumb_bytes = build_aiqiu_variant_bundle(variant_id=variant_id)
        glb_url = "data:model/gltf-binary;base64," + base64.b64encode(glb_bytes).decode("ascii")
        thumb_url = "data:image/png;base64," + base64.b64encode(thumb_bytes).decode("ascii")

        # 关键修复: PlazaGlb3DAdapter 内部已将模型高度自动归一化至 1.68 单位并对齐包围盒底面 y=0；
        # 采用 scale=1.12, offsetY=-0.02 既赋予桌面饱满灵动的存在感，又让双脚稳踏 3D 帆船甲板 (零穿模、零截腿)!
        pkg_3d = {
            "schemaVersion": 1,
            "kind": "kurocat_skin_package",
            "characterKind": "glb_3d",
            "characterType": "mascot",
            "shortCode": meta["shortCode"],
            "id": variant_id,
            "title": meta["title"],
            "author": "AIQ Local Studio",
            "description": meta["description"],
            "dimensions": ["3d"],
            "preferredMode": "3d",
            "pinnedFirst": True,
            "activateOnImport": bool(meta.get("activateOnImport", False)),
            "thumbnail": thumb_url,
            "skin": make_kurocat_skin_theme(
                skin_id=variant_id,
                name=meta["title"],
                emoji=meta["emoji"],
                accent_color=meta["accentColor"],
                accent_side_color=meta["accentSideColor"],
            ),
            "accessories": empty_acc,
            "glb3d": {
                "assetId": f"{variant_id}-rig-v3",
                "dataUrl": glb_url,
                "scale": 1.12,
                "offsetY": -0.02,
                "facingYaw": 0.0,
                "showKuroKeyboard": True,
            },
        }
        raw_json = json.dumps(pkg_3d, ensure_ascii=False, separators=(",", ":"))
        pack_path = DROPIN_DIR / f"{idx:02d}-{variant_id}.json"
        atomic_write_text(pack_path, raw_json)
        stats[f"{variant_id}_glb_bytes"] = len(glb_bytes)
        stats[f"{variant_id}_pkg_bytes"] = len(raw_json.encode("utf-8"))

    return stats
