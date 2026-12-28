"""
爱湫 (AiQiu) 纯 3D 真实雕刻网格组装器 (支持四款多样化 3D 装扮与高清 3D 缩略图).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from ..theme import AIQIU_3D_VARIANTS, HUMANOID_BONES, VISOR_V_SCALE, swatch_uv_for_mat_id
from .atlas import build_texture_atlas, render_3d_portrait_thumbnail
from .eir_extractor import DEFAULT_EDITOR_ROOT, RIG_NPZ_PATH, extract_from_eir_model_editor
from .glb_writer import pack_skinned_glb
from .primitives import SkinnedMeshBuilder
from .props import add_variant_3d_props


@lru_cache(maxsize=1)
def _load_canonical_base_rig() -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """加载便携式压缩真实雕刻基准网格；若尚未生成且本地存在 eir_model_editor 则自动提取."""
    if not RIG_NPZ_PATH.is_file():
        if DEFAULT_EDITOR_ROOT.is_dir():
            extract_from_eir_model_editor(DEFAULT_EDITOR_ROOT)
        else:
            raise FileNotFoundError(f"缺少基准 3D 网格资产: {RIG_NPZ_PATH}")

    data = np.load(RIG_NPZ_PATH)
    pos = data["pos_f16"].astype(np.float32)
    nrm = data["nrm_i8"].astype(np.float32) / 127.0
    nlen = np.linalg.norm(nrm, axis=1, keepdims=True)
    nrm = np.where(nlen > 1e-6, nrm / np.maximum(nlen, 1e-6), np.array([[0.0, 1.0, 0.0]], dtype=np.float32))

    raw_uv = data["uv_u16"].astype(np.float32) / 65535.0
    mat_ids = data["mat_u8"].astype(np.uint8)
    bone_ids = data["bone_u8"].astype(np.uint8)
    tris = data["tris_u16"].astype(np.uint32).reshape(-1, 3)
    bone_pos = data["bone_pos_f32"].astype(np.float32)

    # 将 mat_id == 0 (3D 光学曲面面罩) 映射至图集上半幅 [0, VISOR_V_SCALE]，其余材质映射至各自色板中心
    mapped_uv = np.empty_like(raw_uv)
    visor_mask = mat_ids == 0
    mapped_uv[visor_mask, 0] = raw_uv[visor_mask, 0]
    mapped_uv[visor_mask, 1] = raw_uv[visor_mask, 1] * VISOR_V_SCALE

    for mid in np.unique(mat_ids[~visor_mask]):
        su, sv = swatch_uv_for_mat_id(int(mid))
        m = mat_ids == mid
        mapped_uv[m, 0] = su
        mapped_uv[m, 1] = sv

    return pos, nrm, mapped_uv, bone_ids, tris, bone_pos


def build_aiqiu_variant_bundle(
    variant_id: str = "aiqiu-3d",
    out_path: Path | None = None,
) -> Tuple[bytes, bytes]:
    """
    构建指定 3D 爱湫主题装扮的 (glb_bytes, portrait_thumb_png_bytes).
    全程零 2D 精灵依赖，100% 基于真实雕刻网格 + 骨骼绑定 3D 主题道具。
    """
    meta = AIQIU_3D_VARIANTS.get(variant_id, AIQIU_3D_VARIANTS["aiqiu-3d"])
    expression = str(meta.get("expression", "cute"))
    prop_preset = str(meta.get("prop_preset", "standard"))

    base_pos, base_nrm, base_uv, base_bones, base_tris, bone_pos_arr = _load_canonical_base_rig()
    png_bytes = build_texture_atlas(512, expression=expression, quantize_png8=True)

    bone_defs: List[Tuple[str, int, Tuple[float, float, float]]] = [
        (name, parent_idx, (float(bone_pos_arr[i, 0]), float(bone_pos_arr[i, 1]), float(bone_pos_arr[i, 2])))
        for i, (name, parent_idx, _) in enumerate(HUMANOID_BONES)
    ]
    bidx: Dict[str, int] = {name: i for i, (name, _, _) in enumerate(bone_defs)}
    bpos: Dict[str, Tuple[float, float, float]] = {name: pos for name, _, pos in bone_defs}

    mb = SkinnedMeshBuilder()
    # 按骨骼分批注入真实雕刻本体网格
    for bid in np.unique(base_bones):
        v_mask = base_bones == bid
        v_indices = np.nonzero(v_mask)[0]
        t_mask = v_mask[base_tris[:, 0]] & v_mask[base_tris[:, 1]] & v_mask[base_tris[:, 2]]
        sub_tris = base_tris[t_mask]
        if len(sub_tris) == 0:
            continue
        remap = np.zeros(len(base_pos), dtype=np.uint32)
        remap[v_indices] = np.arange(len(v_indices), dtype=np.uint32)
        mb.add_part(
            base_pos[v_indices],
            base_nrm[v_indices],
            base_uv[v_indices],
            remap[sub_tris].ravel(),
            int(bid),
        )

    # 计算头盔中心与头顶高度以精确贴合 3D 渔夫草帽 / 星际竹蜻蜓 / 黄金小皇冠
    head_verts = base_pos[base_bones == bidx["head"]]
    head_top_y = float(head_verts[:, 1].max())
    head_cx = float(0.5 * (head_verts[:, 0].min() + head_verts[:, 0].max()))
    head_cy = float(0.5 * (head_verts[:, 1].min() + head_verts[:, 1].max()))
    head_cz = float(0.5 * (head_verts[:, 2].min() + head_verts[:, 2].max()))

    add_variant_3d_props(
        mb=mb,
        preset=prop_preset,
        bidx=bidx,
        head_top_y=head_top_y,
        head_center=(head_cx, head_cy, head_cz),
        neck_pos=bpos["neck"],
        chest_pos=bpos["chest"],
        hips_pos=bpos["hips"],
    )

    v_pos, v_norm, v_uv, v_joints, v_weights, f_idx = mb.build_welded()
    glb_bytes = pack_skinned_glb(bone_defs, v_pos, v_norm, v_uv, v_joints, v_weights, f_idx, png_bytes)
    thumb_bytes = render_3d_portrait_thumbnail(v_pos, v_norm, v_uv, f_idx, png_bytes, out_size=256)

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(glb_bytes)

    print(
        f"[AiQiu-3D] Built '{variant_id}' ({meta['title']}): "
        f"GLB={len(glb_bytes) / 1024:.1f} KB, verts={len(v_pos)}, tris={len(f_idx) // 3}, thumb={len(thumb_bytes) / 1024:.1f} KB"
    )
    return glb_bytes, thumb_bytes


def build_aiqiu_glb(
    out_path: Path | None = None,
    variant_id: str = "aiqiu-3d",
) -> bytes:
    """构建单款爱湫 3D GLB 二进制字节流 (默认元气标准版)."""
    glb_bytes, _ = build_aiqiu_variant_bundle(variant_id=variant_id, out_path=out_path)
    return glb_bytes
