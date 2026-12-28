"""
爱湫 (AiQiu) 12 图层互动 2D 精灵生成器 (2x 精确整数超采样 640->320 + NumPy 向量化渐变).

优化要点:
1. 画布由 1024x1024 (3.2x 非整数比) 降至 640x640 (2.0x 精确整数超采样 -> 320x320)，
   消除非整数重采样亚像素振铃，峰值 RGBA 像素内存降低 61%，构建速度提升 ~3x；
2. 头盔面罩黄绿渐变由 256 次 Python ImageDraw 逐行循环改为单次 NumPy 向量化广播；
3. 导出前自动清零全透明像素 (alpha == 0) 的冗余 RGB 脏数据并启用 compress_level=9，无损缩减 PNG 与 IPC Base64 体积。
"""

from __future__ import annotations

import base64
import math
from io import BytesIO
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from ..theme import (
    C_BLUSH,
    C_BLUSH_HOT,
    C_BROW,
    C_COBALT,
    C_DARK_JOINT,
    C_MATCHA,
    C_MATCHA_DARK,
    C_OUTLINE,
    C_SAGE,
    C_SCLERA,
    C_WHITE,
    C_WHITE_SHADE,
)

OUT_SZ = 320  # 匹配 KuroCat 2D 最大视口 (268px) 并预留余量，较 512px 节省 61% 解码 RGBA 显存
SS = 640      # 严格 2.0x 整数超采样画布 (1024 设计坐标系按 S=0.625 等比映射)
_S = SS / 1024.0


def _sc(v: float) -> int:
    """将 1024 设计空间坐标映射至当前超采样画布."""
    return int(round(v * _S))


def _lw(v: float) -> int:
    """将 1024 设计空间线宽/半径映射至当前超采样画布 (至少 1px)."""
    return max(1, int(round(v * _S)))


def _box(x0: float, y0: float, x1: float, y1: float) -> Tuple[int, int, int, int]:
    return (_sc(x0), _sc(y0), _sc(x1), _sc(y1))


def new_canvas() -> Image.Image:
    return Image.new("RGBA", (SS, SS), (0, 0, 0, 0))


def downsample_png_bytes(img: Image.Image, size: int = OUT_SZ) -> bytes:
    resampling = getattr(Image, "Resampling", Image).LANCZOS
    out = img.resize((size, size), resampling)
    arr = np.array(out, dtype=np.uint8)
    arr[arr[..., 3] == 0] = 0
    clean = Image.fromarray(arr, mode="RGBA")
    buf = BytesIO()
    clean.save(buf, format="PNG", optimize=True, compress_level=9)
    return buf.getvalue()


def to_data_url(png_bytes: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")


def draw_rotated_ellipse(
    base: Image.Image,
    center: Tuple[float, float],
    size: Tuple[float, float],
    angle_deg: float,
    fill: Tuple[int, int, int, int],
    outline: Tuple[int, int, int, int] | None = None,
    width: float = 8,
    highlight_color: Tuple[int, int, int, int] | None = None,
) -> None:
    cx, cy = _sc(center[0]), _sc(center[1])
    w, h = _lw(size[0]), _lw(size[1])
    pad = max(w, h) + _lw(40)
    tmp = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    bbox = (pad - w // 2, pad - h // 2, pad + w // 2, pad + h // 2)
    d.ellipse(bbox, fill=fill, outline=outline, width=_lw(width) if outline else 0)
    if highlight_color:
        hw, hh = int(w * 0.55), int(h * 0.42)
        hy0 = pad - h // 2 + int(h * 0.10)
        d.ellipse((pad - hw // 2, hy0, pad + hw // 2, hy0 + hh), fill=highlight_color)
    rot = tmp.rotate(angle_deg, resample=getattr(Image, "Resampling", Image).BICUBIC, expand=False)
    base.alpha_composite(rot, (cx - pad, cy - pad))


def build_tail_layer() -> Image.Image:
    """背部抹茶绿 U 型小提手."""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(_box(645, 595, 765, 725), radius=_lw(52), outline=C_BROW, width=_lw(28))
    d.rounded_rectangle(_box(645, 595, 765, 725), radius=_lw(52), outline=C_OUTLINE, width=_lw(7))
    return img


def build_base_layer() -> Image.Image:
    """Q 版爱湫躯干、钴蓝肩环、珍珠白头盔、双耳舱、黄绿渐变面罩与波浪 M 浓眉."""
    img = new_canvas()
    d = ImageDraw.Draw(img)

    # 1. 躯干与腰部底座
    d.rounded_rectangle(_box(390, 770, 634, 900), radius=_lw(55), fill=C_DARK_JOINT, outline=C_OUTLINE, width=_lw(9))
    d.rounded_rectangle(_box(336, 578, 688, 835), radius=_lw(128), fill=C_MATCHA, outline=C_OUTLINE, width=_lw(10))
    d.pieslice(_box(320, 625, 420, 790), start=-75, end=75, fill=C_WHITE, outline=C_OUTLINE, width=_lw(7))
    d.pieslice(_box(604, 625, 704, 790), start=105, end=255, fill=C_WHITE, outline=C_OUTLINE, width=_lw(7))

    draw_rotated_ellipse(img, (348, 654), (72, 126), 14, fill=C_COBALT, outline=C_OUTLINE, width=8)
    draw_rotated_ellipse(img, (676, 654), (72, 126), -14, fill=C_COBALT, outline=C_OUTLINE, width=8)
    draw_rotated_ellipse(img, (334, 660), (52, 92), 14, fill=C_BROW, outline=C_OUTLINE, width=6)
    draw_rotated_ellipse(img, (690, 660), (52, 92), -14, fill=C_BROW, outline=C_OUTLINE, width=6)

    d.rounded_rectangle(_box(444, 540, 580, 602), radius=_lw(24), fill=C_DARK_JOINT, outline=C_OUTLINE, width=_lw(8))

    # 2. 顶部双耳舱与侧耳豆
    draw_rotated_ellipse(img, (272, 224), (156, 228), 36, fill=C_SAGE, outline=C_OUTLINE, width=10, highlight_color=(196, 220, 140, 150))
    draw_rotated_ellipse(img, (752, 224), (156, 228), -36, fill=C_SAGE, outline=C_OUTLINE, width=10, highlight_color=(196, 220, 140, 150))
    draw_rotated_ellipse(img, (218, 396), (86, 66), 18, fill=C_MATCHA, outline=C_OUTLINE, width=9)
    draw_rotated_ellipse(img, (806, 396), (86, 66), -18, fill=C_MATCHA, outline=C_OUTLINE, width=9)

    # 3. 珍珠白圆润头盔 + 顶部柔光高光
    d.ellipse(_box(232, 152, 792, 578), fill=C_WHITE, outline=C_OUTLINE, width=_lw(11))
    helm_hl = new_canvas()
    ImageDraw.Draw(helm_hl).ellipse(_box(345, 174, 679, 258), fill=(255, 255, 255, 165))
    img.alpha_composite(helm_hl.filter(ImageFilter.GaussianBlur(radius=_lw(10))))
    d = ImageDraw.Draw(img)
    d.ellipse(_box(506, 222, 518, 234), fill=C_DARK_JOINT)

    # 4. 向量化抹茶->暖黄绿渐变面罩与腮红
    vx0, vy0, vx1, vy1 = _box(296, 294, 728, 542)
    vw, vh = vx1 - vx0, vy1 - vy0
    visor_mask = Image.new("L", (vw, vh), 0)
    ImageDraw.Draw(visor_mask).rounded_rectangle((0, 0, vw - 1, vh - 1), radius=_lw(108), fill=255)

    t = np.linspace(0.0, 1.0, vh, dtype=np.float32)[:, None]
    r_ch = np.where(t < 0.60, 116.0 + (t / 0.60) * 96.0, 212.0 - ((t - 0.60) / 0.40) * 26.0)
    g_ch = np.where(t < 0.60, 150.0 + (t / 0.60) * 68.0, 218.0 - ((t - 0.60) / 0.40) * 30.0)
    b_ch = np.where(t < 0.60, 63.0 + (t / 0.60) * 47.0, 110.0 - ((t - 0.60) / 0.40) * 24.0)
    grad_arr = np.stack(
        [
            np.broadcast_to(r_ch.astype(np.uint8), (vh, vw)),
            np.broadcast_to(g_ch.astype(np.uint8), (vh, vw)),
            np.broadcast_to(b_ch.astype(np.uint8), (vh, vw)),
            np.full((vh, vw), 255, dtype=np.uint8),
        ],
        axis=-1,
    )
    grad_patch = Image.fromarray(grad_arr, mode="RGBA")

    blush_patch = Image.new("RGBA", (vw, vh), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blush_patch)
    bd.ellipse((_sc(318) - vx0, _sc(444) - vy0, _sc(434) - vx0, _sc(504) - vy0), fill=C_BLUSH)
    bd.ellipse((_sc(590) - vx0, _sc(444) - vy0, _sc(706) - vx0, _sc(504) - vy0), fill=C_BLUSH)
    grad_patch.alpha_composite(blush_patch.filter(ImageFilter.GaussianBlur(radius=_lw(16))))

    visor_comp = new_canvas()
    visor_comp.paste(grad_patch, (vx0, vy0), mask=visor_mask)
    img.alpha_composite(visor_comp)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((vx0, vy0, vx1, vy1), radius=_lw(108), outline=C_MATCHA_DARK, width=_lw(9))
    d.arc(_box(482, 474, 542, 508), start=18, end=162, fill=C_OUTLINE, width=_lw(7))

    # 5. 双眼巩膜底框
    for ex0, ex1 in ((332, 478), (546, 692)):
        d.ellipse(_box(ex0, 326, ex1, 466), fill=C_SCLERA, outline=C_OUTLINE, width=_lw(8))

    # 6. 标志性抹茶绿立体波浪 M 浓眉
    brow_layer = new_canvas()
    brd = ImageDraw.Draw(brow_layer)
    pts = []
    for k in range(41):
        tk = (k / 40.0) * 2.0 - 1.0
        bx = _sc(512 + tk * 232)
        by = _sc(316 - 50 * math.sin(abs(tk) * math.pi * 0.90) - 10 * (tk * tk))
        pts.append((bx, by))

    pad_outline = _lw(6)
    for idx_p in range(len(pts) - 1):
        x0, y0 = pts[idx_p]
        x1, y1 = pts[idx_p + 1]
        t_abs = abs((idx_p / 40.0) * 2.0 - 1.0)
        ro = _lw(28 + 8 * math.sin(t_abs * math.pi * 0.85)) + pad_outline
        brd.ellipse((x0 - ro, y0 - ro, x0 + ro, y0 + ro), fill=C_OUTLINE)
        brd.line([(x0, y0), (x1, y1)], fill=C_OUTLINE, width=ro * 2)

    for idx_p in range(len(pts) - 1):
        x0, y0 = pts[idx_p]
        x1, y1 = pts[idx_p + 1]
        t_abs = abs((idx_p / 40.0) * 2.0 - 1.0)
        rf = _lw(28 + 8 * math.sin(t_abs * math.pi * 0.85))
        brd.ellipse((x0 - rf, y0 - rf, x0 + rf, y0 + rf), fill=C_BROW)
        brd.line([(x0, y0), (x1, y1)], fill=C_BROW, width=rf * 2)

    sh_rx, sh_y0, sh_y1 = _lw(10), _lw(18), _lw(4)
    for idx_p in range(3, len(pts) - 3):
        x0, y0 = pts[idx_p]
        brd.ellipse((x0 - sh_rx, y0 - sh_y0, x0 + sh_rx, y0 - sh_y1), fill=C_SAGE)

    img.alpha_composite(brow_layer)
    return img


def build_eyes_layer() -> Image.Image:
    """光标追随深紫星空虹膜 + 双高光点."""
    img = new_canvas()
    d = ImageDraw.Draw(img)

    for cx_design in (407, 617):
        cx, cy = _sc(cx_design), _sc(398)
        rx, ry = _lw(54), _lw(60)
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(30, 22, 58, 255))
        d.ellipse((cx - rx + _lw(6), cy - ry + _lw(14), cx + rx - _lw(6), cy + ry - _lw(4)), fill=(68, 50, 124, 255))
        d.ellipse((cx - rx + _lw(14), cy - _lw(4), cx + rx - _lw(14), cy + ry - _lw(8)), fill=(116, 92, 188, 255))
        d.ellipse((cx - _lw(26), cy - _lw(28), cx + _lw(26), cy + _lw(28)), fill=(18, 12, 38, 255))

        for dx, dy, sr in ((-28, 16, 4), (24, -18, 4), (30, 14, 3), (-16, 34, 3), (8, 38, 4), (-34, -8, 3)):
            px, py, pr = cx + _sc(dx), cy + _sc(dy), _lw(sr)
            d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(235, 226, 255, 225))

        d.ellipse((cx - _lw(34), cy - _lw(42), cx - _lw(6), cy - _lw(14)), fill=(255, 255, 255, 252))
        d.ellipse((cx + _lw(14), cy + _lw(16), cx + _lw(30), cy + _lw(32)), fill=(255, 255, 255, 240))

    return img


def _build_visor_eye_patch() -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    img = new_canvas()
    d = ImageDraw.Draw(img)
    for ex0, ex1 in ((324, 486), (538, 700)):
        d.ellipse(_box(ex0, 318, ex1, 474), fill=(138, 169, 76, 255))
    return img, d


def build_blink_layer() -> Image.Image:
    """自然闭合抹茶眼睑."""
    img, d = _build_visor_eye_patch()
    for cx in (405, 619):
        d.arc(_box(cx - 66, 366, cx + 66, 434), start=12, end=168, fill=C_OUTLINE, width=_lw(13))
    return img


def build_happy_layer() -> Image.Image:
    """摸头互动反馈: ^_^ 弯月笑眼 + 珊瑚粉热力红晕 + 悬浮小爱心."""
    img, _ = _build_visor_eye_patch()
    blush = new_canvas()
    bd = ImageDraw.Draw(blush)
    bd.ellipse(_box(308, 436, 444, 510), fill=C_BLUSH_HOT)
    bd.ellipse(_box(580, 436, 716, 510), fill=C_BLUSH_HOT)
    img.alpha_composite(blush.filter(ImageFilter.GaussianBlur(radius=_lw(14))))
    d = ImageDraw.Draw(img)

    for cx in (405, 619):
        d.arc(_box(cx - 62, 356, cx + 62, 444), start=195, end=345, fill=C_OUTLINE, width=_lw(15))
    d.chord(_box(474, 466, 550, 520), start=0, end=180, fill=(236, 118, 96, 255), outline=C_OUTLINE, width=_lw(8))

    hx, hy = 804, 180
    d.ellipse(_box(hx - 24, hy - 18, hx + 2, hy + 10), fill=(248, 108, 118, 245))
    d.ellipse(_box(hx - 2, hy - 18, hx + 24, hy + 10), fill=(248, 108, 118, 245))
    d.polygon([(_sc(hx - 24), _sc(hy - 1)), (_sc(hx + 24), _sc(hy - 1)), (_sc(hx), _sc(hy + 30))], fill=(248, 108, 118, 245))
    return img


def build_sleep_layer() -> Image.Image:
    """低功耗打盹表情 + 悬浮 Zzz."""
    img, d = _build_visor_eye_patch()
    for cx in (405, 619):
        d.arc(_box(cx - 60, 376, cx + 60, 438), start=15, end=165, fill=C_OUTLINE, width=_lw(12))
    for zx, zy, sz in ((770, 145, 34), (826, 98, 46)):
        d.line(
            [(_sc(zx), _sc(zy)), (_sc(zx + sz), _sc(zy)), (_sc(zx), _sc(zy + sz)), (_sc(zx + sz), _sc(zy + sz))],
            fill=(132, 186, 255, 240),
            width=_lw(10),
        )
    return img


def build_privacy_layer() -> Image.Image:
    """密码输入防窥模式: 荧光抹茶全息战术护目镜."""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(_box(306, 334, 718, 462), radius=_lw(52), fill=(32, 54, 28, 242), outline=(156, 238, 92, 255), width=_lw(10))
    for sy in (364, 398, 432):
        d.line([(_sc(336), _sc(sy)), (_sc(688), _sc(sy))], fill=(152, 240, 96, 85), width=_lw(5))
    d.arc(_box(492, 358, 532, 400), start=180, end=360, fill=(182, 252, 120, 255), width=_lw(8))
    d.rounded_rectangle(_box(484, 384, 540, 432), radius=_lw(10), fill=(166, 245, 104, 255))
    return img


def build_robot_paw(side: int, down: bool = False, mouse_grip: bool = False) -> Image.Image:
    """珍珠白机械前臂 + 白色刻度肘关节盘 + 深绿手掌与三指机械爪."""
    img = new_canvas()
    d = ImageDraw.Draw(img)

    cx = 512 + side * (215 if not mouse_grip else 235)
    y_top = 695 if not down else 722
    y_palm = 835 if not down else 872
    if mouse_grip:
        cx -= 55
        y_palm += 12

    arm_x0 = cx - side * 26
    d.line([(_sc(arm_x0), _sc(y_top)), (_sc(cx), _sc(y_palm))], fill=C_OUTLINE, width=_lw(96))
    d.line([(_sc(arm_x0), _sc(y_top)), (_sc(cx), _sc(y_palm))], fill=C_WHITE, width=_lw(78))

    d.ellipse(_box(arm_x0 - 44, y_top - 44, arm_x0 + 44, y_top + 44), fill=C_WHITE_SHADE, outline=C_OUTLINE, width=_lw(8))
    d.line([(_sc(arm_x0), _sc(y_top + 6)), (_sc(arm_x0 + side * 14), _sc(y_top + 28))], fill=(255, 255, 255, 255), width=_lw(8))

    d.ellipse(_box(cx - 52, y_palm - 40, cx + 52, y_palm + 42), fill=C_DARK_JOINT, outline=C_OUTLINE, width=_lw(9))

    finger_drop = 28 if down else 20
    for f_off in (-28, 0, 28):
        fx = cx + f_off
        fy0 = y_palm + 14
        fy1 = fy0 + finger_drop
        d.rounded_rectangle(_box(fx - 13, fy0 - 8, fx + 13, fy1 + 14), radius=_lw(12), fill=C_WHITE, outline=C_OUTLINE, width=_lw(6))

    return img


def build_all_2d_layers(out_dir: Path | None = None) -> Tuple[Dict[str, str], bytes]:
    """构建全部 12 个 2D 互动图层 DataURL 与 256x256 组合头像缩略图."""
    raw_imgs: Dict[str, Image.Image] = {
        "tail": build_tail_layer(),
        "base": build_base_layer(),
        "eyes": build_eyes_layer(),
        "blink": build_blink_layer(),
        "happy": build_happy_layer(),
        "sleep": build_sleep_layer(),
        "privacy": build_privacy_layer(),
        "leftPaw": build_robot_paw(side=-1, down=False),
        "leftPawDown": build_robot_paw(side=-1, down=True),
        "leftPawMouse": build_robot_paw(side=-1, down=False, mouse_grip=True),
        "rightPaw": build_robot_paw(side=+1, down=False),
        "rightPawDown": build_robot_paw(side=+1, down=True),
    }

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)

    data_urls: Dict[str, str] = {}
    total_png_bytes = 0
    for key, im in raw_imgs.items():
        pbytes = downsample_png_bytes(im, OUT_SZ)
        total_png_bytes += len(pbytes)
        data_urls[key] = to_data_url(pbytes)
        if out_dir is not None:
            (out_dir / f"layer_{key}.png").write_bytes(pbytes)

    comp = new_canvas()
    for k in ("tail", "base", "eyes", "leftPaw", "rightPaw"):
        comp.alpha_composite(raw_imgs[k])
    thumb_bytes = downsample_png_bytes(comp, 256)
    if out_dir is not None:
        (out_dir / "aiqiu_thumb.png").write_bytes(thumb_bytes)

    print(
        f"[AiQiu-2D] Built {len(data_urls)} layers ({OUT_SZ}x{OUT_SZ}, {total_png_bytes / 1024:.1f} KB total) "
        f"+ thumbnail ({len(thumb_bytes) / 1024:.1f} KB)"
    )
    return data_urls, thumb_bytes
