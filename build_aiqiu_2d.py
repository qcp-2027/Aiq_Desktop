#!/usr/bin/env python3
"""
Procedural 12-Layer Interactive 2D Chibi Rig Builder for 爱湫 (AiQiu) Desktop Pet.

Renders at 2x supersampling (1024x1024 -> 512x512 LANCZOS) for crisp anti-aliased edges,
producing all interactive layers supported by KuroCat's PlazaSprite2DRenderer:
- tail:         Back green carry-handle + mini status antenna gently swaying
- base:         Chibi 爱湫 helmet, ear-horn pods, wavy M-eyebrows, visor mask, olive chest & cobalt rings
- eyes:         Cursor-tracking starry purple-indigo galaxy irises & dual white catchlights
- blink:        Smooth matcha-green closed eyelids + cute lash arcs
- happy:        Petting/scratching reaction — happy ^_^ crescent eyes, bright coral blush & floating hearts
- sleep:        Peaceful napping closed eyes + soft floating Zzz
- privacy:      Password-typing holographic matcha cyber-visor shield ("PRIVACY 🔒")
- leftPaw / leftPawDown / leftPawMouse: Viewer-left robot arm & mechanical hand for keys & mouse grip
- rightPaw / rightPawDown: Viewer-right robot arm & mechanical hand for keys & AI-Thinking chin pose
"""

from __future__ import annotations

import base64
import math
from io import BytesIO
from pathlib import Path
from typing import Dict, Tuple

from PIL import Image, ImageDraw, ImageFilter


SS = 1024  # 3.2x supersampled drawing canvas
OUT_SZ = 320  # Matches KuroCat 2D max boxSize (268px) with headroom; saves 61% decoded RGBA RAM vs 512px

# Palette faithful to 爱湫 mascot artwork
C_OUTLINE = (54, 70, 32, 255)
C_WHITE = (239, 243, 234, 255)
C_WHITE_SHADE = (216, 224, 208, 255)
C_MATCHA = (124, 156, 69, 255)
C_MATCHA_DARK = (96, 128, 48, 255)
C_SAGE = (160, 188, 102, 255)
C_SAGE_BRIGHT = (185, 210, 126, 255)
C_BROW = (104, 138, 52, 255)
C_VISOR_TOP = (118, 151, 64, 255)
C_VISOR_YELLOW = (211, 217, 108, 255)
C_BLUSH = (238, 126, 86, 210)
C_BLUSH_HOT = (246, 112, 78, 240)
C_DARK_JOINT = (52, 70, 34, 255)
C_COBALT = (38, 50, 152, 255)
C_SCLERA = (247, 250, 243, 255)


def new_canvas() -> Image.Image:
    return Image.new("RGBA", (SS, SS), (0, 0, 0, 0))


def downsample_png_bytes(img: Image.Image, size: int = OUT_SZ) -> bytes:
    out = img.resize((size, size), getattr(Image, "Resampling", Image).LANCZOS)
    buf = BytesIO()
    out.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def to_data_url(png_bytes: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")


def draw_rotated_ellipse(
    base: Image.Image,
    center: Tuple[int, int],
    size: Tuple[int, int],
    angle_deg: float,
    fill: Tuple[int, int, int, int],
    outline: Tuple[int, int, int, int] | None = None,
    width: int = 8,
    highlight_color: Tuple[int, int, int, int] | None = None,
) -> None:
    w, h = size
    pad = max(w, h) + 40
    tmp = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    bbox = (pad - w // 2, pad - h // 2, pad + w // 2, pad + h // 2)
    d.ellipse(bbox, fill=fill, outline=outline, width=width if outline else 0)
    if highlight_color:
        hw, hh = int(w * 0.55), int(h * 0.42)
        d.ellipse(
            (pad - hw // 2, pad - h // 2 + int(h * 0.10), pad + hw // 2, pad - h // 2 + int(h * 0.10) + hh),
            fill=highlight_color,
        )
    rot = tmp.rotate(angle_deg, resample=getattr(Image, "Resampling", Image).BICUBIC, expand=False)
    base.alpha_composite(rot, (center[0] - pad, center[1] - pad))


def build_tail_layer() -> Image.Image:
    """Back green carry-handle loop & mini signal loop peeking cutely behind torso."""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    # Green U-handle peeking behind right-back shoulder
    d.rounded_rectangle((645, 595, 765, 725), radius=52, outline=C_BROW, width=28)
    d.rounded_rectangle((645, 595, 765, 725), radius=52, outline=C_OUTLINE, width=7)
    return img


def build_base_layer(include_sclera: bool = True) -> Image.Image:
    """Chibi 爱湫 torso, cobalt shoulder rings, helmet, ear-horn pods, visor face & wavy M-brow."""
    img = new_canvas()
    d = ImageDraw.Draw(img)

    # 1. Torso & Waist (tucks cleanly behind KuroCat's 2D mechanical keyboard around y=780..930)
    # Dark forest-green waist base
    d.rounded_rectangle((390, 770, 634, 900), radius=55, fill=C_DARK_JOINT, outline=C_OUTLINE, width=9)
    # Olive-matcha main chest armor
    d.rounded_rectangle((336, 578, 688, 835), radius=128, fill=C_MATCHA, outline=C_OUTLINE, width=10)
    # Pearl-white side rib accents
    d.pieslice((320, 625, 420, 790), start=-75, end=75, fill=C_WHITE, outline=C_OUTLINE, width=7)
    d.pieslice((604, 625, 704, 790), start=105, end=255, fill=C_WHITE, outline=C_OUTLINE, width=7)

    # Cobalt-blue shoulder joint rings
    draw_rotated_ellipse(img, (348, 654), (72, 126), 14, fill=C_COBALT, outline=C_OUTLINE, width=8)
    draw_rotated_ellipse(img, (676, 654), (72, 126), -14, fill=C_COBALT, outline=C_OUTLINE, width=8)
    # Olive shoulder pads inside rings
    draw_rotated_ellipse(img, (334, 660), (52, 92), 14, fill=C_BROW, outline=C_OUTLINE, width=6)
    draw_rotated_ellipse(img, (690, 660), (52, 92), -14, fill=C_BROW, outline=C_OUTLINE, width=6)

    # Dark-green neck collar
    d.rounded_rectangle((444, 540, 580, 602), radius=24, fill=C_DARK_JOINT, outline=C_OUTLINE, width=8)

    # 2. Top Matcha-Sage Ear-Horn Pods & Lower Olive Ear Nubs (behind/flanking helmet)
    draw_rotated_ellipse(
        img, (272, 224), (156, 228), 36, fill=C_SAGE, outline=C_OUTLINE, width=10, highlight_color=(196, 220, 140, 150)
    )
    draw_rotated_ellipse(
        img, (752, 224), (156, 228), -36, fill=C_SAGE, outline=C_OUTLINE, width=10, highlight_color=(196, 220, 140, 150)
    )
    # Lower side ear nubs
    draw_rotated_ellipse(img, (218, 396), (86, 66), 18, fill=C_MATCHA, outline=C_OUTLINE, width=9)
    draw_rotated_ellipse(img, (806, 396), (86, 66), -18, fill=C_MATCHA, outline=C_OUTLINE, width=9)

    # 3. Main Pearl-White Rounded Helmet
    helm_box = (232, 152, 792, 578)
    d.ellipse(helm_box, fill=C_WHITE, outline=C_OUTLINE, width=11)
    # Soft inner lower-helmet shading crescent + top glossy highlight
    helm_hl = new_canvas()
    hd = ImageDraw.Draw(helm_hl)
    hd.ellipse((345, 174, 679, 258), fill=(255, 255, 255, 165))
    helm_hl = helm_hl.filter(ImageFilter.GaussianBlur(radius=10))
    img.alpha_composite(helm_hl)
    d = ImageDraw.Draw(img)

    # Tiny forehead pinhole sensor dot
    d.ellipse((506, 222, 518, 234), fill=C_DARK_JOINT)

    # 4. Recessed Matcha -> Warm Yellow-Green Visor Face Mask
    visor_mask = Image.new("L", (SS, SS), 0)
    vd = ImageDraw.Draw(visor_mask)
    vd.rounded_rectangle((296, 294, 728, 542), radius=108, fill=255)

    # Vertical gradient image for visor (matcha olive top -> sunny yellow-green cheeks)
    grad = new_canvas()
    gd = ImageDraw.Draw(grad)
    for y in range(290, 546):
        t = max(0.0, min(1.0, (y - 294) / 244.0))
        if t < 0.60:
            u = t / 0.60
            col = (
                int(116 + u * 96),
                int(150 + u * 68),
                int(63 + u * 47),
                255,
            )
        else:
            u = (t - 0.60) / 0.40
            col = (
                int(212 - u * 26),
                int(218 - u * 30),
                int(110 - u * 24),
                255,
            )
        gd.line([(290, y), (734, y)], fill=col)

    # Soft coral-peach cheek blushes inside visor
    blush_layer = new_canvas()
    bd = ImageDraw.Draw(blush_layer)
    bd.ellipse((318, 444, 434, 504), fill=C_BLUSH)
    bd.ellipse((590, 444, 706, 504), fill=C_BLUSH)
    blush_layer = blush_layer.filter(ImageFilter.GaussianBlur(radius=16))
    grad.alpha_composite(blush_layer)

    visor_comp = new_canvas()
    visor_comp.paste(grad, (0, 0), mask=visor_mask)
    img.alpha_composite(visor_comp)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((296, 294, 728, 542), radius=108, outline=C_MATCHA_DARK, width=9)

    # Cute subtle robot smile
    d.arc((482, 474, 542, 508), start=18, end=162, fill=C_OUTLINE, width=7)

    # 5. Eye Sockets (Crisp Sclera Bases)
    if include_sclera:
        for ex0, ex1 in [(332, 478), (546, 692)]:
            d.ellipse((ex0, 326, ex1, 466), fill=C_SCLERA, outline=C_OUTLINE, width=8)

    # 6. Signature Thick Wavy Matcha-Green Eyebrow Ridge ("M" Gull-Wing Brow!)
    brow_layer = new_canvas()
    brd = ImageDraw.Draw(brow_layer)
    pts = []
    for k in range(41):
        t = (k / 40.0) * 2.0 - 1.0
        bx = 512 + t * 232
        # Cute dip at center bridge (y=316), arched high over eyes (y=268), curled rounded tips
        by = 316 - 50 * math.sin(abs(t) * math.pi * 0.90) - 10 * (t * t)
        pts.append((bx, by))

    # Draw dark outline pass then plump green fill pass + soft top sheen
    for idx_p in range(len(pts) - 1):
        x0, y0 = pts[idx_p]
        x1, y1 = pts[idx_p + 1]
        t_abs = abs((idx_p / 40.0) * 2.0 - 1.0)
        r_thick = int(28 + 8 * math.sin(t_abs * math.pi * 0.85))
        brd.ellipse((x0 - r_thick - 6, y0 - r_thick - 6, x0 + r_thick + 6, y0 + r_thick + 6), fill=C_OUTLINE)
        brd.line([(x0, y0), (x1, y1)], fill=C_OUTLINE, width=(r_thick + 6) * 2)

    for idx_p in range(len(pts) - 1):
        x0, y0 = pts[idx_p]
        x1, y1 = pts[idx_p + 1]
        t_abs = abs((idx_p / 40.0) * 2.0 - 1.0)
        r_thick = int(28 + 8 * math.sin(t_abs * math.pi * 0.85))
        brd.ellipse((x0 - r_thick, y0 - r_thick, x0 + r_thick, y0 + r_thick), fill=C_BROW)
        brd.line([(x0, y0), (x1, y1)], fill=C_BROW, width=r_thick * 2)

    for idx_p in range(3, len(pts) - 3):
        x0, y0 = pts[idx_p]
        brd.ellipse((x0 - 10, y0 - 18, x0 + 10, y0 - 4), fill=C_SAGE)

    img.alpha_composite(brow_layer)
    return img


def build_eyes_layer() -> Image.Image:
    """Cursor-tracking starry deep-cosmos purple irises + dual glossy white catchlights."""
    img = new_canvas()
    d = ImageDraw.Draw(img)

    for cx in (407, 617):
        cy = 398
        rx, ry = 54, 60
        # Deep indigo outer iris
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(30, 22, 58, 255))
        # Mid nebula purple
        d.ellipse((cx - rx + 6, cy - ry + 14, cx + rx - 6, cy + ry - 4), fill=(68, 50, 124, 255))
        # Lower glowing violet crescent
        d.ellipse((cx - rx + 14, cy - 4, cx + rx - 14, cy + ry - 8), fill=(116, 92, 188, 255))
        # Deep pupil center
        d.ellipse((cx - 26, cy - 28, cx + 26, cy + 28), fill=(18, 12, 38, 255))

        # Twinkling galaxy starlight dots
        for dx, dy, sr in [(-28, 16, 4), (24, -18, 4), (30, 14, 3), (-16, 34, 3), (8, 38, 4), (-34, -8, 3)]:
            d.ellipse((cx + dx - sr, cy + dy - sr, cx + dx + sr, cy + dy + sr), fill=(235, 226, 255, 225))

        # Big glossy top-left catchlight + secondary bottom-right catchlight
        d.ellipse((cx - 34, cy - 42, cx - 6, cy - 14), fill=(255, 255, 255, 252))
        d.ellipse((cx + 14, cy + 16, cx + 30, cy + 32), fill=(255, 255, 255, 240))

    return img


def build_visor_eye_patch() -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    """Covers base sclera/eyes cleanly with the exact visor green-yellow background for expression states."""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    for ex0, ex1 in [(324, 486), (538, 700)]:
        d.ellipse((ex0, 318, ex1, 474), fill=(138, 169, 76, 255))
    return img, d


def build_blink_layer() -> Image.Image:
    """Natural matcha-green closed eyelids."""
    img, d = build_visor_eye_patch()
    for cx in (405, 619):
        d.arc((cx - 66, 366, cx + 66, 434), start=12, end=168, fill=C_OUTLINE, width=13)
    return img


def build_happy_layer() -> Image.Image:
    """Petting reaction: happy ^_^ crescent eyes, bright coral blush & floating hearts/sparkles!"""
    img, d = build_visor_eye_patch()

    # Extra-rosy glowing cheek blushes
    blush = new_canvas()
    bd = ImageDraw.Draw(blush)
    bd.ellipse((308, 436, 444, 510), fill=C_BLUSH_HOT)
    bd.ellipse((580, 436, 716, 510), fill=C_BLUSH_HOT)
    blush = blush.filter(ImageFilter.GaussianBlur(radius=14))
    img.alpha_composite(blush)
    d = ImageDraw.Draw(img)

    # Happy ^_^ upward-curved crescent smile eyes
    for cx in (405, 619):
        d.arc((cx - 62, 356, cx + 62, 444), start=195, end=345, fill=C_OUTLINE, width=15)

    # Cheerful wider open robot smile
    d.chord((474, 466, 550, 520), start=0, end=180, fill=(236, 118, 96, 255), outline=C_OUTLINE, width=8)

    # Cute floating matcha-gold sparkles & coral heart near helmet
    hx, hy = 804, 180
    d.ellipse((hx - 24, hy - 18, hx + 2, hy + 10), fill=(248, 108, 118, 245))
    d.ellipse((hx - 2, hy - 18, hx + 24, hy + 10), fill=(248, 108, 118, 245))
    d.polygon([(hx - 24, hy - 1), (hx + 24, hy - 1), (hx, hy + 30)], fill=(248, 108, 118, 245))
    return img


def build_sleep_layer() -> Image.Image:
    """Sleeping mode: relaxed closed eyes + cute floating pastel Zzz."""
    img, d = build_visor_eye_patch()
    for cx in (405, 619):
        d.arc((cx - 60, 376, cx + 60, 438), start=15, end=165, fill=C_OUTLINE, width=12)

    # Floating "Z z" sleep letters above right ear-horn
    for zx, zy, sz in [(770, 145, 34), (826, 98, 46)]:
        d.line([(zx, zy), (zx + sz, zy), (zx, zy + sz), (zx + sz, zy + sz)], fill=(132, 186, 255, 240), width=10)
    return img


def build_privacy_layer() -> Image.Image:
    """Password-typing privacy shield: glowing cyber-matcha holographic tactical visor across eyes!"""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    # Sleek translucent emerald-cyber visor bar across both eyes
    d.rounded_rectangle((306, 334, 718, 462), radius=52, fill=(32, 54, 28, 242), outline=(156, 238, 92, 255), width=10)
    # Glowing holographic scanlines & lock emblem in center
    for sy in (364, 398, 432):
        d.line([(336, sy), (688, sy)], fill=(152, 240, 96, 85), width=5)
    # Cute padlock icon in center of visor
    d.arc((492, 358, 532, 400), start=180, end=360, fill=(182, 252, 120, 255), width=8)
    d.rounded_rectangle((484, 384, 540, 432), radius=10, fill=(166, 245, 104, 255))
    return img


def build_robot_paw(side: int, down: bool = False, mouse_grip: bool = False) -> Image.Image:
    """
    Articulated pearl-white forearm + elbow dial + dark-green palm & white mechanical fingers.
    side = -1 for viewer-left (leftPaw), +1 for viewer-right (rightPaw).
    """
    img = new_canvas()
    d = ImageDraw.Draw(img)

    cx = 512 + side * (215 if not mouse_grip else 235)
    y_top = 695 if not down else 722
    y_palm = 835 if not down else 872
    if mouse_grip:
        cx -= 55
        y_palm += 12

    # Forearm pearl-white capsule
    arm_x0 = cx - side * 26
    d.line([(arm_x0, y_top), (cx, y_palm)], fill=C_OUTLINE, width=96)
    d.line([(arm_x0, y_top), (cx, y_palm)], fill=C_WHITE, width=78)

    # Mechanical elbow joint dial with crisp white tick-mark at top of forearm
    d.ellipse((arm_x0 - 44, y_top - 44, arm_x0 + 44, y_top + 44), fill=C_WHITE_SHADE, outline=C_OUTLINE, width=8)
    d.line([(arm_x0, y_top + 6), (arm_x0 + side * 14, y_top + 28)], fill=(255, 255, 255, 255), width=8)

    # Dark olive-green robot palm
    d.ellipse((cx - 52, y_palm - 40, cx + 52, y_palm + 42), fill=C_DARK_JOINT, outline=C_OUTLINE, width=9)

    # 3 Cute white mechanical fingers curved onto the keycaps / mouse buttons!
    finger_drop = 28 if down else 20
    for f_off in (-28, 0, 28):
        fx = cx + f_off
        fy0 = y_palm + 14
        fy1 = fy0 + finger_drop
        d.rounded_rectangle((fx - 13, fy0 - 8, fx + 13, fy1 + 14), radius=12, fill=C_WHITE, outline=C_OUTLINE, width=6)

    return img


def build_all_2d_layers(out_dir: Path | None = None) -> Tuple[Dict[str, str], bytes]:
    """Builds all 12 dataUrl layers and returns (layers_data_urls, composite_thumbnail_png)."""
    raw_imgs: Dict[str, Image.Image] = {
        "tail": build_tail_layer(),
        "base": build_base_layer(include_sclera=True),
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
    for key, im in raw_imgs.items():
        pbytes = downsample_png_bytes(im, OUT_SZ)
        data_urls[key] = to_data_url(pbytes)
        if out_dir is not None:
            (out_dir / f"layer_{key}.png").write_bytes(pbytes)

    # Build crisp 256x256 portrait thumbnail for KuroCat menu & wardrobe card
    comp = new_canvas()
    for k in ("tail", "base", "eyes", "leftPaw", "rightPaw"):
        comp.alpha_composite(raw_imgs[k])
    thumb_bytes = downsample_png_bytes(comp, 256)
    if out_dir is not None:
        (out_dir / "aiqiu_thumb.png").write_bytes(thumb_bytes)

    print(f"[AiQiu-2D] Built {len(data_urls)} anti-aliased interactive layers ({OUT_SZ}x{OUT_SZ}) + thumbnail ({len(thumb_bytes) / 1024:.1f} KB)")
    return data_urls, thumb_bytes


if __name__ == "__main__":
    root_dir = Path(__file__).resolve().parent
    build_all_2d_layers(root_dir / "dist" / "layers_2d")
