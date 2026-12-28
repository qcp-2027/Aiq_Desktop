"""
爱湫 (AiQiu) 多样化 3D 立体主题配饰生成器 (绑定至对应骨骼节点，随转头/呼吸自然联动).

支持装扮:
- standard: 原汁原味 AIQ11 Pro 可爱机甲本体
- angler:   3D 编织宽檐渔夫草帽 (钴蓝帽带 + 金鱼徽章，嵌于双耳舱之间) + 腰间红白迷你浮漂挂件
- explorer: 3D 头顶双叶能量竹蜻蜓旋翼 + 背部双喷口流线推进小背包
- champion: 3D 五尖宝石黄金小皇冠 + 颈部暖红针织冠军小围巾
"""

from __future__ import annotations

import math
from typing import Dict, Tuple

import numpy as np

from .primitives import SkinnedMeshBuilder, make_limb_capsule, make_swept_tube, make_uv_ellipsoid, rot_xyz


def add_variant_3d_props(
    mb: SkinnedMeshBuilder,
    preset: str,
    bidx: Dict[str, int],
    head_top_y: float,
    head_center: Tuple[float, float, float],
    neck_pos: Tuple[float, float, float],
    chest_pos: Tuple[float, float, float],
    hips_pos: Tuple[float, float, float],
) -> None:
    """根据装扮预设向 SkinnedMeshBuilder 注入深橄榄绿柔性腰套与绑定至骨骼的 3D 立体主题道具."""
    # 全款式标配: 还原爱湫官方形象中的深橄榄绿柔性腰部护套，自然衔接胸甲与银铝骨盆，消除机械骨架悬空缝隙
    waist_bot = (hips_pos[0], hips_pos[1] + 0.032, hips_pos[2] - 0.004)
    waist_top = (chest_pos[0], chest_pos[1] + 0.068, chest_pos[2] - 0.002)
    mb.add_part(
        *make_limb_capsule(waist_bot, waist_top, 0.070, 0.076, "palm_olive", segs=4, radial_segs=16),
        bidx["spine"],
    )

    if preset == "standard" or not preset:
        return

    hx, hy, hz = head_center

    if preset == "angler":
        # 1. 3D 编织宽檐渔夫草帽 (灵动微斜戴在头盔顶端双耳舱之间)
        hat_y = head_top_y - 0.032
        hat_rot = rot_xyz(rx=-0.10, rz=-0.06)
        # 宽帽檐 + 草编帽顶 + 钴蓝丝带 + 金色小鱼帽章
        mb.add_part(*make_uv_ellipsoid((hx + 0.006, hat_y, hz - 0.008), (0.175, 0.020, 0.172), "straw_gold", rings=12, sectors=24, rot=hat_rot), bidx["head"])
        mb.add_part(*make_uv_ellipsoid((hx + 0.004, hat_y + 0.038, hz - 0.010), (0.108, 0.052, 0.106), "straw_gold", rings=12, sectors=22, rot=hat_rot), bidx["head"])
        mb.add_part(*make_uv_ellipsoid((hx + 0.005, hat_y + 0.018, hz - 0.009), (0.112, 0.016, 0.110), "cobalt_blue", rings=8, sectors=20, rot=hat_rot), bidx["head"])
        mb.add_part(*make_uv_ellipsoid((hx + 0.038, hat_y + 0.022, hz + 0.098), (0.022, 0.013, 0.010), "crown_gold", rings=8, sectors=12, rot=hat_rot), bidx["head"])

        # 2. 右腰侧 3D 红白双色钓鱼小浮漂挂件
        bx, by, bz = hips_pos[0] - 0.155, hips_pos[1] - 0.025, hips_pos[2] + 0.065
        mb.add_part(*make_uv_ellipsoid((bx, by + 0.014, bz), (0.028, 0.026, 0.028), "bobber_red", rings=10, sectors=14), bidx["hips"])
        mb.add_part(*make_uv_ellipsoid((bx, by - 0.010, bz), (0.027, 0.022, 0.027), "emblem_white", rings=10, sectors=14), bidx["hips"])
        mb.add_part(*make_limb_capsule((bx, by + 0.032, bz), (bx, by + 0.064, bz), 0.005, 0.004, "crown_gold", segs=3, radial_segs=6), bidx["hips"])
        return

    if preset == "explorer":
        # 1. 头顶 3D 荧光能量竹蜻蜓 / 星际信标旋翼
        ry = head_top_y - 0.016
        mb.add_part(*make_uv_ellipsoid((hx, ry, hz - 0.005), (0.030, 0.016, 0.030), "cobalt_blue", rings=8, sectors=14), bidx["head"])
        mb.add_part(*make_limb_capsule((hx, ry + 0.010, hz - 0.005), (hx, ry + 0.068, hz - 0.005), 0.008, 0.007, "satin_aluminum", segs=3, radial_segs=8), bidx["head"])
        mb.add_part(*make_uv_ellipsoid((hx, ry + 0.072, hz - 0.005), (0.016, 0.014, 0.016), "starlight_cyan", rings=8, sectors=12), bidx["head"])
        for blade_yaw in (0.35, 0.35 + math.pi * 0.5):
            mb.add_part(
                *make_uv_ellipsoid((hx, ry + 0.072, hz - 0.005), (0.105, 0.006, 0.018), "cyber_lime", rings=8, sectors=14, rot=rot_xyz(ry=blade_yaw)),
                bidx["head"],
            )

        # 2. 背部 3D 双喷口星际推进小背包 (贴合上背部装甲，不遮挡腰腹)
        px, py, pz = chest_pos[0], chest_pos[1] + 0.155, chest_pos[2] - 0.125
        mb.add_part(*make_uv_ellipsoid((px, py, pz), (0.098, 0.102, 0.052), "white_armor", rings=12, sectors=16), bidx["chest"])
        mb.add_part(*make_uv_ellipsoid((px, py + 0.012, pz - 0.028), (0.048, 0.058, 0.028), "cyber_lime", rings=10, sectors=14), bidx["chest"])
        for side in (-1, 1):
            nx_p = px + side * 0.060
            mb.add_part(*make_limb_capsule((nx_p, py - 0.048, pz - 0.008), (nx_p, py - 0.096, pz - 0.015), 0.026, 0.031, "cobalt_blue", segs=4, radial_segs=10), bidx["chest"])
            mb.add_part(*make_uv_ellipsoid((nx_p, py - 0.096, pz - 0.015), (0.024, 0.010, 0.024), "starlight_cyan", rings=8, sectors=12), bidx["chest"])
        return

    if preset == "champion":
        # 1. 头顶微斜 3D 宝石黄金小皇冠
        cy_c = head_top_y - 0.020
        c_rot = rot_xyz(rx=-0.06, rz=-0.10)
        cx_c = hx + 0.014
        ang = np.linspace(0.0, math.tau, 25, dtype=np.float32)
        ring_r = 0.066
        ring_pts = np.column_stack([np.cos(ang) * ring_r, np.zeros_like(ang), np.sin(ang) * ring_r]) @ c_rot.T + np.array([cx_c, cy_c + 0.016, hz], dtype=np.float32)
        mb.add_part(*make_swept_tube(ring_pts.astype(np.float32), np.full(len(ang), 0.016, dtype=np.float32), "crown_gold", radial_segs=8, cap_ends=False), bidx["head"])
        mb.add_part(*make_uv_ellipsoid((cx_c, cy_c + 0.014, hz), (0.064, 0.018, 0.064), "scarf_crimson", rings=8, sectors=14, rot=c_rot), bidx["head"])

        for k in range(5):
            a_k = k * (math.tau / 5.0) + math.pi * 0.5
            p_base = np.array([math.cos(a_k) * 0.060, 0.020, math.sin(a_k) * 0.060], dtype=np.float32) @ c_rot.T + np.array([cx_c, cy_c, hz], dtype=np.float32)
            p_tip = np.array([math.cos(a_k) * 0.072, 0.076, math.sin(a_k) * 0.072], dtype=np.float32) @ c_rot.T + np.array([cx_c, cy_c, hz], dtype=np.float32)
            mb.add_part(*make_limb_capsule(tuple(p_base), tuple(p_tip), 0.015, 0.005, "crown_gold", segs=3, radial_segs=7), bidx["head"])
            gem_swatch = "starlight_cyan" if k == 0 else "scarf_crimson"
            mb.add_part(*make_uv_ellipsoid(tuple(p_tip), (0.010, 0.010, 0.010), gem_swatch, rings=6, sectors=10), bidx["head"])

        # 2. 颈部 3D 暖红针织冠军小围巾 (紧贴下巴下方深色颈环，完全不遮挡胸前 EIR 亮白徽标!)
        sy_s = neck_pos[1] + 0.076
        s_ang = np.linspace(0.0, math.tau, 25, dtype=np.float32)
        s_pts = np.column_stack([np.cos(s_ang) * 0.082, np.sin(s_ang * 2.0) * 0.005 + sy_s, np.sin(s_ang) * 0.080 + neck_pos[2] + 0.006]).astype(np.float32)
        mb.add_part(*make_swept_tube(s_pts, np.full(len(s_ang), 0.024, dtype=np.float32), "scarf_crimson", radial_segs=10, cap_ends=False), bidx["neck"])
        for tail_x, tail_len, tail_z in ((-0.068, 0.115, 0.095), (-0.096, 0.088, 0.086)):
            t_pts = np.array(
                [
                    [tail_x, sy_s - 0.008, neck_pos[2] + 0.078],
                    [tail_x - 0.006, sy_s - tail_len * 0.55, neck_pos[2] + tail_z + 0.022],
                    [tail_x - 0.010, sy_s - tail_len, neck_pos[2] + tail_z + 0.018],
                ],
                dtype=np.float32,
            )
            mb.add_part(*make_swept_tube(t_pts, np.array([0.019, 0.021, 0.020], dtype=np.float32), "scarf_crimson", radial_segs=8), bidx["chest"])
            mb.add_part(*make_uv_ellipsoid(tuple(t_pts[-1]), (0.021, 0.009, 0.014), "crown_gold", rings=6, sectors=10), bidx["chest"])
