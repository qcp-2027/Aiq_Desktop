"""
爱湫 (AiQiu) 20 骨骼 3D 机甲模型组装器.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from ..theme import HUMANOID_BONES
from .atlas import build_texture_atlas
from .glb_writer import pack_skinned_glb
from .primitives import (
    SkinnedMeshBuilder,
    make_eye_dome,
    make_joint_drum_x,
    make_limb_capsule,
    make_swept_tube,
    make_uv_ellipsoid,
    rot_xyz,
)


def build_aiqiu_glb(out_path: Path | None = None, atlas_preview_path: Path | None = None) -> bytes:
    """内存组装爱湫 20 骨骼蒙皮 GLB 模型（自动顶点去重焊接 + 零退化面 + 紧凑二进制编码）."""
    png_bytes = build_texture_atlas(512, quantize_png8=True)
    if atlas_preview_path is not None:
        atlas_preview_path.parent.mkdir(parents=True, exist_ok=True)
        atlas_preview_path.write_bytes(png_bytes)

    bidx = {name: i for i, (name, _, _) in enumerate(HUMANOID_BONES)}
    bpos = {name: pos for name, _, pos in HUMANOID_BONES}
    mb = SkinnedMeshBuilder()

    # 1. 头部: 珍珠白头盔 + 星空紫曲面大眼 + 3D 波浪 M 浓眉 + 双耳舱与侧耳豆
    head_c, head_r = (0.0, 1.59, 0.04), (0.415, 0.380, 0.380)
    mb.add_part(*make_uv_ellipsoid(head_c, head_r, "white_armor", rings=26, sectors=36, uv_mode="helmet_front"), bidx["head"])
    mb.add_part(*make_eye_dome(head_c, head_r, side=-1, grid=14), bidx["head"])
    mb.add_part(*make_eye_dome(head_c, head_r, side=+1, grid=14), bidx["head"])

    t_brow = np.linspace(-1.0, 1.0, 25, dtype=np.float32)
    bx = t_brow * 0.322
    by = 1.668 + 0.072 * np.sin(np.abs(t_brow) * math.pi * 0.92) + 0.026 * (t_brow * t_brow)
    rem = np.maximum(0.04, 1.0 - (bx / head_r[0]) ** 2 - ((by - head_c[1]) / head_r[1]) ** 2)
    bz = head_c[2] + np.sqrt(rem) * head_r[2] + 0.025
    brow_rads = (0.040 + 0.013 * np.sin(np.abs(t_brow) * math.pi * 0.85)).astype(np.float32)
    mb.add_part(*make_swept_tube(np.column_stack([bx, by, bz]).astype(np.float32), brow_rads, "brow_green", radial_segs=10), bidx["head"])

    for side in (-1, 1):
        mb.add_part(
            *make_uv_ellipsoid(
                (side * 0.335, 1.86, 0.00),
                (0.122, 0.192, 0.110),
                "sage_light",
                rings=14,
                sectors=18,
                rot=rot_xyz(rx=-0.16, rz=-side * 0.68),
                uv_mode="ear_grad",
            ),
            bidx["head"],
        )
        mb.add_part(
            *make_uv_ellipsoid(
                (side * 0.415, 1.56, -0.01),
                (0.060, 0.046, 0.050),
                "matcha_main",
                rings=8,
                sectors=12,
                rot=rot_xyz(rz=-side * 0.35),
            ),
            bidx["head"],
        )

    # 2. 颈环、躯干、钴蓝肩环、背部 U 型小提手、腰部执行器与骨盆
    mb.add_part(*make_limb_capsule((0.0, 1.15, 0.01), (0.0, 1.26, 0.02), 0.095, 0.090, "dark_joint", segs=3, radial_segs=10, cap_ends=False), bidx["neck"])
    mb.add_part(*make_uv_ellipsoid((0.0, 0.99, 0.01), (0.235, 0.215, 0.185), "matcha_main", rings=16, sectors=22), bidx["chest"])
    for side in (-1, 1):
        mb.add_part(*make_uv_ellipsoid((side * 0.185, 0.95, 0.02), (0.062, 0.125, 0.125), "white_armor", rings=10, sectors=14), bidx["chest"])
        mb.add_part(
            *make_uv_ellipsoid((side * 0.228, 1.03, 0.01), (0.036, 0.098, 0.098), "cobalt_blue", rings=12, sectors=16, rot=rot_xyz(ry=side * 0.20, rz=-side * 0.12)),
            bidx["chest"],
        )

    ang_h = np.linspace(0.0, math.pi, 13, dtype=np.float32)
    h_pts = np.column_stack([np.cos(ang_h) * 0.095, 1.05 + np.sin(ang_h) * 0.018, -0.165 - np.sin(ang_h) * 0.075]).astype(np.float32)
    mb.add_part(*make_swept_tube(h_pts, np.full(13, 0.019, dtype=np.float32), "brow_green", radial_segs=8, cap_ends=False), bidx["chest"])
    mb.add_part(*make_limb_capsule((0.0, 0.72, 0.0), (0.0, 0.83, 0.0), 0.145, 0.155, "dark_joint", segs=4, radial_segs=12, cap_ends=False), bidx["spine"])
    mb.add_part(*make_uv_ellipsoid((0.0, 0.66, -0.01), (0.205, 0.115, 0.165), "white_armor", rings=12, sectors=16), bidx["hips"])

    # 3. 双臂、带白色对准刻度线的肘关节盘与三指机械手
    for side, prefix in ((+1, "left"), (-1, "right")):
        p_sh, p_el, p_wr = bpos[f"{prefix}UpperArm"], bpos[f"{prefix}LowerArm"], bpos[f"{prefix}Hand"]
        mb.add_part(*make_uv_ellipsoid((p_sh[0], p_sh[1] + 0.012, p_sh[2]), (0.082, 0.086, 0.082), "brow_green", rings=10, sectors=14), bidx[f"{prefix}UpperArm"])
        mb.add_part(*make_limb_capsule((p_sh[0] + side * 0.012, p_sh[1] - 0.030, p_sh[2]), p_el, 0.078, 0.074, "white_armor", segs=5, radial_segs=12, cap_ends=False), bidx[f"{prefix}UpperArm"])
        mb.add_part(*make_joint_drum_x(p_el, half_width=0.078, radius=0.078, outer_side=side, radial_segs=14), bidx[f"{prefix}LowerArm"])
        mb.add_part(*make_limb_capsule(p_el, p_wr, 0.076, 0.062, "white_armor", segs=5, radial_segs=12, cap_ends=False), bidx[f"{prefix}LowerArm"])

        palm_c = (p_wr[0] - side * 0.008, p_wr[1] - 0.012, p_wr[2] + 0.042)
        mb.add_part(*make_uv_ellipsoid(palm_c, (0.055, 0.042, 0.058), "dark_joint", rings=10, sectors=12), bidx[f"{prefix}Hand"])
        for fx_off in (-0.030, 0.0, 0.030):
            f_pts = np.array(
                [
                    [palm_c[0] + fx_off, palm_c[1] - 0.004, palm_c[2] + 0.044],
                    [palm_c[0] + fx_off, palm_c[1] - 0.022, palm_c[2] + 0.082],
                    [palm_c[0] + fx_off, palm_c[1] - 0.046, palm_c[2] + 0.100],
                ],
                dtype=np.float32,
            )
            mb.add_part(*make_swept_tube(f_pts, np.array([0.015, 0.014, 0.012], dtype=np.float32), "white_armor", radial_segs=6), bidx[f"{prefix}Hand"])

        th_base = (palm_c[0] - side * 0.042, palm_c[1] - 0.008, palm_c[2] + 0.012)
        mb.add_part(*make_limb_capsule(th_base, (th_base[0] - side * 0.018, th_base[1] - 0.026, th_base[2] + 0.045), 0.016, 0.013, "white_armor", segs=3, radial_segs=6), bidx[f"{prefix}Hand"])

    # 4. 双腿、膝关节刻度盘与钴蓝运动机甲鞋
    for side, prefix in ((+1, "left"), (-1, "right")):
        p_hip, p_kn, p_ft = bpos[f"{prefix}UpperLeg"], bpos[f"{prefix}LowerLeg"], bpos[f"{prefix}Foot"]
        mb.add_part(*make_uv_ellipsoid((p_hip[0], p_hip[1] - 0.02, p_hip[2] + 0.02), (0.072, 0.068, 0.078), "brow_green", rings=8, sectors=12), bidx[f"{prefix}UpperLeg"])
        mb.add_part(*make_limb_capsule(p_hip, p_kn, 0.082, 0.076, "white_armor", segs=4, radial_segs=12, cap_ends=False), bidx[f"{prefix}UpperLeg"])
        mb.add_part(*make_joint_drum_x(p_kn, half_width=0.078, radius=0.076, outer_side=side, radial_segs=14), bidx[f"{prefix}LowerLeg"])
        mb.add_part(*make_limb_capsule(p_kn, p_ft, 0.076, 0.096, "white_armor", segs=4, radial_segs=12, cap_ends=False), bidx[f"{prefix}LowerLeg"])
        mb.add_part(
            *make_limb_capsule((p_kn[0] + side * 0.014, p_kn[1] - 0.02, p_kn[2] - 0.008), (p_ft[0] + side * 0.016, p_ft[1] + 0.01, p_ft[2] - 0.008), 0.068, 0.088, "sage_light", segs=4, radial_segs=10, cap_ends=False),
            bidx[f"{prefix}LowerLeg"],
        )
        mb.add_part(*make_uv_ellipsoid((p_ft[0], 0.062, p_ft[2] + 0.035), (0.095, 0.056, 0.135), "cobalt_blue", rings=10, sectors=14), bidx[f"{prefix}Foot"])
        mb.add_part(*make_uv_ellipsoid((p_ft[0], 0.024, p_ft[2] + 0.036), (0.098, 0.024, 0.140), "navy_sole", rings=8, sectors=12), bidx[f"{prefix}Foot"])

    v_pos, v_norm, v_uv, v_joints, v_weights, f_idx = mb.build_welded()
    glb_bytes = pack_skinned_glb(HUMANOID_BONES, v_pos, v_norm, v_uv, v_joints, v_weights, f_idx, png_bytes)

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(glb_bytes)
    print(f"[AiQiu-3D] Built compact GLB ({len(glb_bytes) / 1024:.1f} KB, welded_verts={len(v_pos)}, tris={len(f_idx) // 3}, 0 degenerate tris)")
    return glb_bytes
