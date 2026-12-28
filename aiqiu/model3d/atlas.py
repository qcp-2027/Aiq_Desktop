"""
爱湫 3D 贴图图集生成器 (512x512 紧凑布局 + PNG8 调色板无损量化压缩).
"""

from __future__ import annotations

import math
from io import BytesIO

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from ..theme import DIAL_UV_CENTER, DIAL_UV_RADIUS, SWATCH_COLORS


def build_texture_atlas(size: int = 512, quantize_png8: bool = True) -> bytes:
    """渲染 512x512 爱湫贴图图集（头盔面罩 + 星空紫眼 + 材质色板 + 关节刻度盘）."""
    sc = size / 1024.0
    img = Image.new("RGBA", (size, size), (238, 242, 232, 255))
    draw = ImageDraw.Draw(img)
    half = size // 2

    # --- A. 左上象限: 珍珠白头盔与抹茶黄绿渐变面罩 + 珊瑚粉腮红 ---
    yy, xx = np.mgrid[0:half, 0:half].astype(np.float32)
    nx = (xx - half * 0.5) / (half * 0.5)
    ny = (yy - half * 0.5) / (half * 0.5)

    r = np.full_like(nx, 238.0)
    g = np.full_like(nx, 242.0)
    b = np.full_like(nx, 232.0)

    shade = np.clip((np.sqrt(nx * nx + ny * ny) - 0.55) / 0.65, 0.0, 1.0)
    r -= shade * 16.0
    g -= shade * 11.0
    b -= shade * 18.0

    vx = nx / 0.62
    top_arch = 0.08 * np.cos(np.clip(nx / 0.58, -1.0, 1.0) * math.pi)
    vy_arched = (ny - (0.14 + top_arch * 0.45)) / 0.33
    sdist = (np.abs(vx) ** 2.6 + np.abs(vy_arched) ** 2.4) ** (1.0 / 2.5)

    visor_outer = np.clip((1.06 - sdist) / 0.07, 0.0, 1.0)
    visor_inner = np.clip((0.99 - sdist) / 0.06, 0.0, 1.0)

    vt = np.clip((ny + 0.12) / 0.52, 0.0, 1.0)
    vr = np.where(vt < 0.62, 115.0 + (vt / 0.62) * 98.0, 213.0 - ((vt - 0.62) / 0.38) * 38.0)
    vg = np.where(vt < 0.62, 149.0 + (vt / 0.62) * 68.0, 217.0 - ((vt - 0.62) / 0.38) * 42.0)
    vb = np.where(vt < 0.62, 63.0 + (vt / 0.62) * 48.0, 111.0 - ((vt - 0.62) / 0.38) * 34.0)

    blush_l = np.exp(-(((nx + 0.33) / 0.145) ** 2 + ((ny - 0.29) / 0.078) ** 2))
    blush_r = np.exp(-(((nx - 0.33) / 0.145) ** 2 + ((ny - 0.29) / 0.078) ** 2))
    blush = np.clip(blush_l + blush_r, 0.0, 1.0) * 0.78
    vr = vr * (1.0 - blush) + 238.0 * blush
    vg = vg * (1.0 - blush) + 124.0 * blush
    vb = vb * (1.0 - blush) + 84.0 * blush

    r = (r * (1.0 - visor_outer) + 93.0 * visor_outer) * (1.0 - visor_inner) + vr * visor_inner
    g = (g * (1.0 - visor_outer) + 124.0 * visor_outer) * (1.0 - visor_inner) + vg * visor_inner
    b = (b * (1.0 - visor_outer) + 47.0 * visor_outer) * (1.0 - visor_inner) + vb * visor_inner

    face_img = Image.fromarray(
        np.stack(
            [
                np.clip(r, 0, 255).astype(np.uint8),
                np.clip(g, 0, 255).astype(np.uint8),
                np.clip(b, 0, 255).astype(np.uint8),
                np.full_like(r, 255, dtype=np.uint8),
            ],
            axis=-1,
        ),
        mode="RGBA",
    )
    fdraw = ImageDraw.Draw(face_img)
    cx_f = half // 2
    dot_r = max(2, int(round(4 * sc)))
    fdraw.ellipse((cx_f - dot_r, int(half * 0.19) - dot_r, cx_f + dot_r, int(half * 0.19) + dot_r), fill=(52, 68, 34, 255))
    mouth_y = int(half * 0.655)
    mw, mh1, mh2 = int(round(26 * sc)), int(round(16 * sc)), int(round(12 * sc))
    fdraw.arc((cx_f - mw, mouth_y - mh1, cx_f + mw, mouth_y + mh2), start=20, end=160, fill=(72, 90, 38, 235), width=max(2, int(round(4 * sc))))
    img.paste(face_img, (0, 0))

    # --- B. 右上象限: 深紫星空高光大眼 ---
    ey, ex = np.mgrid[0:half, 0:half].astype(np.float32)
    enx = (ex - half * 0.5) / (half * 0.5)
    eny = (ey - half * 0.5) / (half * 0.5)

    er = np.full_like(enx, 245.0) - np.clip((-eny + 0.3) * 14.0, 0.0, 18.0)
    eg = np.full_like(enx, 248.0) - np.clip((-eny + 0.3) * 12.0, 0.0, 16.0)
    eb = np.full_like(enx, 240.0) - np.clip((-eny + 0.3) * 10.0, 0.0, 14.0)

    ix, iy = enx / 0.72, (eny - 0.02) / 0.80
    irad = np.sqrt(ix * ix + iy * iy)
    iris_mask = np.clip((1.0 - irad) / 0.045, 0.0, 1.0)

    igy = np.clip((iy + 0.85) / 1.75, 0.0, 1.0)
    ir_c = 24.0 + (igy ** 1.35) * 106.0
    ig_c = 18.0 + (igy ** 1.40) * 84.0
    ib_c = 52.0 + (igy ** 1.20) * 146.0

    limbal = np.clip((irad - 0.82) / 0.16, 0.0, 1.0) * 0.65
    ir_c = ir_c * (1.0 - limbal) + 18.0 * limbal
    ig_c = ig_c * (1.0 - limbal) + 13.0 * limbal
    ib_c = ib_c * (1.0 - limbal) + 38.0 * limbal

    prad = np.sqrt((ix / 0.44) ** 2 + ((iy + 0.02) / 0.46) ** 2)
    pupil = np.clip((1.0 - prad) / 0.18, 0.0, 1.0) * 0.82
    ir_c = ir_c * (1.0 - pupil) + 14.0 * pupil
    ig_c = ig_c * (1.0 - pupil) + 10.0 * pupil
    ib_c = ib_c * (1.0 - pupil) + 30.0 * pupil

    er = er * (1.0 - iris_mask) + ir_c * iris_mask
    eg = eg * (1.0 - iris_mask) + ig_c * iris_mask
    eb = eb * (1.0 - iris_mask) + ib_c * iris_mask

    outer_eye = np.sqrt((enx / 0.96) ** 2 + (eny / 0.96) ** 2)
    lash_top = np.clip((outer_eye - 0.88) / 0.08, 0.0, 1.0) * np.clip((-eny + 0.25) / 0.5, 0.0, 1.0)
    er = er * (1.0 - lash_top) + 38.0 * lash_top
    eg = eg * (1.0 - lash_top) + 48.0 * lash_top
    eb = eb * (1.0 - lash_top) + 24.0 * lash_top

    eye_img = Image.fromarray(
        np.stack(
            [
                np.clip(er, 0, 255).astype(np.uint8),
                np.clip(eg, 0, 255).astype(np.uint8),
                np.clip(eb, 0, 255).astype(np.uint8),
                np.full_like(er, 255, dtype=np.uint8),
            ],
            axis=-1,
        ),
        mode="RGBA",
    )
    edraw = ImageDraw.Draw(eye_img)
    rng = np.random.default_rng(20261209)
    for _ in range(34):
        ang = float(rng.uniform(0, math.tau))
        rr = float(rng.uniform(0.22, 0.64))
        sx = int(half * (0.5 + rr * 0.34 * math.cos(ang)))
        sy = int(half * (0.51 + rr * 0.38 * math.sin(ang)))
        sr = max(1, int(round(float(rng.choice([2, 2, 3, 4])) * sc)))
        edraw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(235, 228, 255, int(rng.integers(140, 245))))

    shimmer = Image.new("RGBA", (half, half), (0, 0, 0, 0))
    ImageDraw.Draw(shimmer).arc(
        (int(half * 0.24), int(half * 0.22), int(half * 0.76), int(half * 0.80)),
        start=35,
        end=145,
        fill=(186, 166, 255, 135),
        width=max(4, int(round(14 * sc))),
    )
    eye_img = Image.alpha_composite(eye_img, shimmer.filter(ImageFilter.GaussianBlur(radius=max(2, int(round(6 * sc))))))
    edraw = ImageDraw.Draw(eye_img)
    edraw.ellipse((int(half * 0.27), int(half * 0.21), int(half * 0.46), int(half * 0.41)), fill=(255, 255, 255, 250))
    edraw.ellipse((int(half * 0.58), int(half * 0.61), int(half * 0.68), int(half * 0.71)), fill=(255, 255, 255, 235))
    edraw.ellipse((int(half * 0.23), int(half * 0.44), int(half * 0.29), int(half * 0.50)), fill=(255, 255, 255, 195))
    img.paste(eye_img, (half, 0))

    # --- C. 下半区: 7 材质纯色块 + 关节白色对准刻度盘 + 耳舱渐变条 ---
    n_sw = len(SWATCH_COLORS)
    for idx, col in enumerate(SWATCH_COLORS):
        x0 = int(round(idx * size / n_sw))
        x1 = int(round((idx + 1) * size / n_sw))
        draw.rectangle((x0, half, x1, int(size * 0.75)), fill=col)

    draw.rectangle((0, int(size * 0.75), half, size), fill=(224, 230, 217, 255))
    dcx, dcy, dr = int(size * DIAL_UV_CENTER[0]), int(size * DIAL_UV_CENTER[1]), int(size * DIAL_UV_RADIUS)
    draw.ellipse((dcx - dr, dcy - dr, dcx + dr, dcy + dr), fill=(215, 222, 207, 255), outline=(182, 191, 173, 255), width=max(2, int(round(6 * sc))))
    tick_hw = max(2, int(round(5 * sc)))
    draw.rounded_rectangle((dcx - tick_hw, dcy + int(dr * 0.18), dcx + tick_hw, dcy + int(dr * 0.84)), radius=max(2, int(round(4 * sc))), fill=(252, 254, 250, 255))

    gh = size - int(size * 0.75)
    gy = np.linspace(0.0, 1.0, gh, dtype=np.float32)[:, None]
    grad_arr = np.stack(
        [
            np.broadcast_to((122.0 + gy * 58.0).astype(np.uint8), (gh, half)),
            np.broadcast_to((154.0 + gy * 52.0).astype(np.uint8), (gh, half)),
            np.broadcast_to((68.0 + gy * 54.0).astype(np.uint8), (gh, half)),
            np.full((gh, half), 255, dtype=np.uint8),
        ],
        axis=-1,
    )
    img.paste(Image.fromarray(grad_arr, mode="RGBA"), (half, int(size * 0.75)))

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
