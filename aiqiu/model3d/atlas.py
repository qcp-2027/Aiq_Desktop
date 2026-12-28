"""
爱湫 3D 高精光学面罩表情合成器、20 材质色板图集生成器与纯 3D 渲染头像缩略图生成器.

直接基于 eir_model_editor 真实面罩底图 (visor_skin_base.png) 与深紫星空虹膜贴图 (iris_starry.png)，
在精确校准的光学面罩 UV 眼眶坐标上合成 4 款灵动萌系表情:
- cute:     元气星眸甜笑 (:3 / 温柔笑弧 + 璀璨深紫星空大眼)
- angler:   海钓达人灿笑 (闪烁金星高光眼 + 开心露舌笑口 + 暖粉红晕)
- explorer: 星际科考好奇 (大圆星芒亮眼 + 好奇微张小嘴)
- champion: 金冠大师笑眼 (^_^ 弯月笑眼 + 骄傲元气笑容 + 热力腮红)
"""

from __future__ import annotations

import math
from io import BytesIO
from typing import Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from ..theme import MATERIAL_KEYS, MATERIAL_PALETTE, VISOR_V_SCALE
from .eir_extractor import IRIS_STARRY_PNG, VISOR_BASE_PNG


def _draw_four_point_star(draw: ImageDraw.ImageDraw, cx: float, cy: float, r_outer: float, r_inner: float, fill: Tuple[int, int, int, int]) -> None:
    pts = []
    for i in range(8):
        ang = i * (math.pi / 4.0) - math.pi / 2.0
        r = r_outer if (i % 2 == 0) else r_inner
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    draw.polygon(pts, fill=fill)


def _compose_visor_expression(expression: str = "cute", width: int = 512, height: int = 358) -> Image.Image:
    """在 2x 超采样画布上合成光学面罩星空眼、红晕与多款可爱表情，再抗锯齿降采样."""
    ss_w, ss_h = width * 2, height * 2
    resamp = getattr(Image, "Resampling", Image).LANCZOS

    if VISOR_BASE_PNG.is_file():
        base = Image.open(VISOR_BASE_PNG).convert("RGBA").resize((ss_w, ss_h), resamp)
    else:
        base = Image.new("RGBA", (ss_w, ss_h), (124, 152, 64, 255))

    iris_src = Image.open(IRIS_STARRY_PNG).convert("RGBA") if IRIS_STARRY_PNG.is_file() else None

    # 精确对齐 AIQ11_Projector_Visor 双眼眶与嘴部 UV 归一化坐标:
    # 将眼心适度下移至 v=0.354 并增大纵向圆润度 (eh=0.282)，避开上方 3D 雕刻浓眉遮挡，呈现无辜大眼萌感！
    eye_specs = (
        (0.272, 0.354, -1),
        (0.730, 0.354, +1),
    )

    # 1. 柔和珊瑚粉脸颊腮红增强层 (让面罩气色更加粉嫩灵动)
    blush_layer = Image.new("RGBA", (ss_w, ss_h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blush_layer)
    blush_alpha = 155 if expression in ("angler", "champion") else 125
    for bu in (0.205, 0.795):
        bx, by = int(ss_w * bu), int(ss_h * 0.665)
        brx, bry = int(ss_w * 0.092), int(ss_h * 0.068)
        bd.ellipse((bx - brx, by - bry, bx + brx, by + bry), fill=(248, 114, 82, blush_alpha))
    base.alpha_composite(blush_layer.filter(ImageFilter.GaussianBlur(radius=int(ss_w * 0.025))))

    draw = ImageDraw.Draw(base)

    # 2. 双眼绘制
    if expression == "champion":
        # 金冠大师: 超可爱 ^_^ 弯月笑眼 + 睫毛微翘
        for u_c, v_c, side in eye_specs:
            cx, cy = int(ss_w * u_c), int(ss_h * (v_c + 0.022))
            rx, ry = int(ss_w * 0.110), int(ss_h * 0.102)
            draw.arc(
                (cx - rx, cy - ry, cx + rx, cy + ry),
                start=196,
                end=344,
                fill=(44, 58, 24, 255),
                width=max(9, int(ss_w * 0.024)),
            )
            tx = cx + side * int(rx * 0.86)
            draw.ellipse((tx - 9, cy - 16, tx + 9, cy + 2), fill=(255, 236, 160, 220))
    else:
        iris_scale = 1.06 if expression == "explorer" else 1.00
        for u_c, v_c, side in eye_specs:
            cx, cy = int(ss_w * u_c), int(ss_h * v_c)
            ew, eh = int(ss_w * 0.268), int(ss_h * 0.282)

            eye_mask = Image.new("L", (ss_w, ss_h), 0)
            md = ImageDraw.Draw(eye_mask)
            md.ellipse((cx - ew // 2, cy - eh // 2, cx + ew // 2, cy + eh // 2), fill=255)
            eye_mask = eye_mask.filter(ImageFilter.GaussianBlur(radius=2))

            eye_canvas = Image.new("RGBA", (ss_w, ss_h), (0, 0, 0, 0))
            ed = ImageDraw.Draw(eye_canvas)
            ed.ellipse((cx - ew // 2, cy - eh // 2, cx + ew // 2, cy + eh // 2), fill=(250, 252, 248, 255))

            # 大号圆润深紫星空虹膜贴图 — 略向内聚营造灵动眼神接触
            iw = int(ew * 0.78 * iris_scale)
            ih = int(eh * 0.92 * iris_scale)
            icx = cx - side * int(ew * 0.042)
            icy = cy + int(eh * 0.02)

            if iris_src is not None:
                ir_resized = iris_src.resize((iw, ih), resamp)
                eye_canvas.alpha_composite(ir_resized, (icx - iw // 2, icy - ih // 2))
            else:
                ed.ellipse((icx - iw // 2, icy - ih // 2, icx + iw // 2, icy + ih // 2), fill=(36, 24, 72, 255))

            glow_layer = Image.new("RGBA", (ss_w, ss_h), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow_layer)
            gd.ellipse(
                (icx - int(iw * 0.36), icy + int(ih * 0.08), icx + int(iw * 0.36), icy + int(ih * 0.44)),
                fill=(164, 132, 252, 130),
            )
            eye_canvas.alpha_composite(glow_layer.filter(ImageFilter.GaussianBlur(radius=8)))
            ed = ImageDraw.Draw(eye_canvas)

            # 超亮大圆主眼神光 + 右下副眼神光 (正视与俯视均清晰可见!)
            hl1_r = int(iw * 0.19)
            hl1_x, hl1_y = icx - int(iw * 0.19), icy - int(ih * 0.15)
            ed.ellipse((hl1_x - hl1_r, hl1_y - hl1_r, hl1_x + hl1_r, hl1_y + hl1_r), fill=(255, 255, 255, 254))

            hl2_r = int(iw * 0.095)
            hl2_x, hl2_y = icx + int(iw * 0.22), icy + int(ih * 0.20)
            ed.ellipse((hl2_x - hl2_r, hl2_y - hl2_r, hl2_x + hl2_r, hl2_y + hl2_r), fill=(255, 255, 255, 242))

            if expression in ("angler", "explorer"):
                star_col = (255, 238, 132, 250) if expression == "angler" else (196, 244, 255, 250)
                _draw_four_point_star(ed, icx + int(iw * 0.22), icy - int(ih * 0.10), iw * 0.14, iw * 0.05, star_col)

            clipped_eye = Image.new("RGBA", (ss_w, ss_h), (0, 0, 0, 0))
            clipped_eye.paste(eye_canvas, (0, 0), mask=eye_mask)
            base.alpha_composite(clipped_eye)

            draw = ImageDraw.Draw(base)
            draw.arc(
                (cx - ew // 2 - 2, cy - eh // 2 - 2, cx + ew // 2 + 2, cy + eh // 2 + 2),
                start=192,
                end=348,
                fill=(46, 62, 24, 245),
                width=max(6, int(ss_w * 0.013)),
            )

    # 3. 灵动嘴型绘制 (中心 u=0.500, v=0.720)
    mx, my = int(ss_w * 0.500), int(ss_h * 0.720)
    if expression == "cute":
        # 软萌 W 猫咪微笑弧 (:3)
        rw, rh = int(ss_w * 0.048), int(ss_h * 0.040)
        lw = max(6, int(ss_w * 0.012))
        draw.arc((mx - rw * 2 + 3, my - rh, mx + 3, my + rh), start=12, end=162, fill=(52, 68, 26, 245), width=lw)
        draw.arc((mx - 3, my - rh, mx + rw * 2 - 3, my + rh), start=18, end=168, fill=(52, 68, 26, 245), width=lw)
    elif expression in ("angler", "champion"):
        # 开心露粉舌元气笑口 (:D)
        mw, mh = int(ss_w * 0.092), int(ss_h * 0.072)
        mouth_mask = Image.new("L", (ss_w, ss_h), 0)
        ImageDraw.Draw(mouth_mask).chord((mx - mw, my - mh // 2, mx + mw, my + mh), start=0, end=180, fill=255)
        mouth_fill = Image.new("RGBA", (ss_w, ss_h), (0, 0, 0, 0))
        mfd = ImageDraw.Draw(mouth_fill)
        mfd.rectangle((mx - mw, my - mh, mx + mw, my + mh), fill=(42, 28, 32, 255))
        mfd.ellipse((mx - int(mw * 0.72), my + int(mh * 0.08), mx + int(mw * 0.72), my + int(mh * 1.15)), fill=(244, 118, 134, 255))
        clipped_m = Image.new("RGBA", (ss_w, ss_h), (0, 0, 0, 0))
        clipped_m.paste(mouth_fill, (0, 0), mask=mouth_mask)
        base.alpha_composite(clipped_m)
        draw = ImageDraw.Draw(base)
        draw.chord(
            (mx - mw, my - mh // 2, mx + mw, my + mh),
            start=0,
            end=180,
            outline=(48, 62, 24, 255),
            width=max(5, int(ss_w * 0.010)),
        )
    else:
        # 星际好奇: 可爱微张小圆叹号嘴 + 微笑酒窝
        mr_x, mr_y = int(ss_w * 0.036), int(ss_h * 0.036)
        draw.ellipse((mx - mr_x, my - mr_y + 4, mx + mr_x, my + mr_y + 4), fill=(238, 118, 128, 255), outline=(48, 62, 24, 255), width=max(5, int(ss_w * 0.010)))

    return base.resize((width, height), resamp)


def build_texture_atlas(
    size: int = 512,
    expression: str = "cute",
    quantize_png8: bool = True,
) -> bytes:
    """生成 512x512 紧凑贴图图集 (上半 70% 高精表情面罩 + 下半 28% 20 格真实材质纯色块)."""
    visor_h = int(round(size * VISOR_V_SCALE))
    guard_y1 = int(round(size * 0.72))

    img = Image.new("RGBA", (size, size), (124, 152, 64, 255))
    visor_img = _compose_visor_expression(expression=expression, width=size, height=visor_h)
    img.paste(visor_img, (0, 0))

    draw = ImageDraw.Draw(img)
    draw.rectangle((0, visor_h, size, guard_y1), fill=(124, 152, 64, 255))

    # 绘制 2 行 x 10 列共 20 格纯色材质色块
    row_h = (size - guard_y1) / 2.0
    col_w = size / 10.0
    for idx, key in enumerate(MATERIAL_KEYS):
        if idx >= 20:
            break
        r, c = idx // 10, idx % 10
        x0 = int(round(c * col_w))
        x1 = int(round((c + 1) * col_w))
        y0 = int(round(guard_y1 + r * row_h))
        y1 = int(round(guard_y1 + (r + 1) * row_h))
        draw.rectangle((x0, y0, x1, y1), fill=MATERIAL_PALETTE[key])

    q_ns = getattr(Image, "Quantize", Image)
    d_ns = getattr(Image, "Dither", Image)
    out_img: Image.Image = (
        img.convert("RGB").quantize(colors=256, method=q_ns.FASTOCTREE, dither=d_ns.NONE)
        if quantize_png8
        else img
    )
    buf = BytesIO()
    out_img.save(buf, format="PNG", optimize=True, compress_level=9)
    return buf.getvalue()


def render_3d_portrait_thumbnail(
    v_pos: np.ndarray,
    v_norm: np.ndarray,
    v_uv: np.ndarray,
    f_idx_u16: np.ndarray,
    atlas_png_bytes: bytes,
    out_size: int = 256,
) -> bytes:
    """直接基于真实 3D 网格与贴图图集执行 2x 超采样胸像光栅化，生成零 2D 依赖的高清 3D 衣橱缩略图."""
    ss = out_size * 2
    atlas_rgb = np.array(Image.open(BytesIO(atlas_png_bytes)).convert("RGB"), dtype=np.float32)
    ah, aw = atlas_rgb.shape[:2]

    # 轻微微侧仰视角度 (-14° yaw, +5° pitch)，展现立体波浪眉、耳舱、星空眼、胸前 EIR 装甲与头顶 3D 配饰
    yaw, pitch = -0.24, 0.08
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    rot_y = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float32)
    rot_x = np.array([[1.0, 0.0, 0.0], [0.0, cp, -sp], [0.0, sp, cp]], dtype=np.float32)
    rot = rot_x @ rot_y

    vp = v_pos @ rot.T
    vn = v_norm @ rot.T
    tris = f_idx_u16.reshape(-1, 3).astype(np.int32)

    # 聚焦上半身与头顶配饰 (y >= 0.50 * max_y)
    max_y = float(v_pos[:, 1].max())
    min_focus_y = max_y * 0.44
    tri_pts = vp[tris]
    in_frame = tri_pts[:, :, 1].max(axis=1) >= min_focus_y
    tris = tris[in_frame]
    tri_pts = tri_pts[in_frame]

    v0, v1, v2 = tri_pts[:, 0], tri_pts[:, 1], tri_pts[:, 2]
    cross_z = (v1[:, 0] - v0[:, 0]) * (v2[:, 1] - v0[:, 1]) - (v1[:, 1] - v0[:, 1]) * (v2[:, 0] - v0[:, 0])
    front = cross_z > 0.0
    tris = tris[front]
    tri_pts = tri_pts[front]

    # 采样每个三角形质心的贴图图集颜色 + 半球动漫柔光
    tri_uv = np.clip(v_uv[tris].mean(axis=1), 0.0, 0.9999)
    px = (tri_uv[:, 0] * aw).astype(np.int32)
    py = (tri_uv[:, 1] * ah).astype(np.int32)
    base_cols = atlas_rgb[py, px]

    tri_n = vn[tris].mean(axis=1)
    tri_n /= np.maximum(np.linalg.norm(tri_n, axis=1, keepdims=True), 1e-6)
    light = np.array([0.34, 0.52, 0.78], dtype=np.float32)
    shade = 0.52 + 0.50 * np.clip(tri_n @ light, 0.0, 1.0)
    shaded_cols = np.clip(base_cols * shade[:, None], 0.0, 255.0).astype(np.uint8)

    # 计算居中框景缩放
    top_y = max_y + 0.04
    span = max(0.50, top_y - min_focus_y)
    scale = (ss * 0.88) / span
    cx_px = ss * 0.50
    cy_top = ss * 0.06

    canvas = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    # 柔和圆形浅抹茶科技光晕底衬
    draw.ellipse((int(ss * 0.08), int(ss * 0.08), int(ss * 0.92), int(ss * 0.92)), fill=(148, 200, 70, 38), outline=(148, 200, 70, 95), width=4)

    z_order = np.argsort(tri_pts[:, :, 2].mean(axis=1))
    for ti in z_order:
        pts_t = tri_pts[ti]
        poly = [(float(cx_px + p[0] * scale), float(cy_top + (top_y - p[1]) * scale)) for p in pts_t]
        c = shaded_cols[ti]
        draw.polygon(poly, fill=(int(c[0]), int(c[1]), int(c[2]), 255))

    resamp = getattr(Image, "Resampling", Image).LANCZOS
    out = canvas.resize((out_size, out_size), resamp)
    arr = np.array(out, dtype=np.uint8)
    arr[arr[..., 3] == 0] = 0
    buf = BytesIO()
    Image.fromarray(arr, mode="RGBA").save(buf, format="PNG", optimize=True, compress_level=9)
    return buf.getvalue()
