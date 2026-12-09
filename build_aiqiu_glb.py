#!/usr/bin/env python3
"""
Procedural 3D Skinned Humanoid GLB Builder for 爱湫 (AiQiu) Desktop Pet.

Generates a smooth-shaded, single-draw-call UV-textured 19-bone humanoid .glb
compatible with KuroCat's PlazaGlb3DAdapter & TwoBoneIKSolver:
- Live 3D head cursor-gaze tracking (`head` bone)
- Live 2-bone arm IK for mechanical keyboard typing & 3D mouse gripping/clicking
- Live AI-Companion right-hand chin-rest thinking pose
- Breathing squash-and-stretch, tap/boop bounce, scruff-drag pendulum swing, edge-peek
"""

from __future__ import annotations

import json
import math
import struct
from io import BytesIO
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


# ---------------------------------------------------------------------------
# 1. Procedural 1024x1024 RGBA Texture Atlas for 爱湫 (AiQiu)
# ---------------------------------------------------------------------------
# UV Convention (glTF 2.0): (0, 0) = Top-Left of image, (1, 1) = Bottom-Right.
# - [0.00..0.50, 0.00..0.50]: Helmet & Visor Face front-projection map (512x512)
# - [0.50..1.00, 0.00..0.50]: Starry Violet-Galaxy Anime Eye map (512x512)
# - [0.00..1.00, 0.50..1.00]: 4x2 grid of 8 clean material & joint-dial swatches

SWATCH_CENTERS: Dict[str, Tuple[float, float]] = {
    "white_armor": (0.0625, 0.625),   # Pearl-white helmet/limbs (#EEF2E8)
    "matcha_main": (0.1875, 0.625),   # Matcha-olive torso & lower ear (#7D9D46)
    "sage_light":  (0.3125, 0.625),   # Light sage ear-horns & calf (#9FB965)
    "brow_green":  (0.4375, 0.625),   # Deep matcha wavy brow & pads (#668834)
    "dark_joint":  (0.5625, 0.625),   # Dark forest-green waist/palms (#344622)
    "cobalt_blue": (0.6875, 0.625),   # Royal cobalt-blue rings & shoes (#263298)
    "navy_sole":   (0.8125, 0.625),   # Deep navy shoe sole (#18206B)
    " blush_glow": (0.9375, 0.625),   # Coral-peach accent (#EB825A)
}
# Joint dial circular UV region: center=(0.25, 0.875), radius=0.10 in UV space
DIAL_UV_CENTER = (0.25, 0.875)
DIAL_UV_RADIUS = 0.095
# Ear-horn vertical gradient UV strip: u in [0.55..0.95], v in [0.76..0.98]


def build_texture_atlas(size: int = 1024) -> bytes:
    """Renders 爱湫's 1024x1024 RGBA texture atlas and returns PNG bytes."""
    img = Image.new("RGBA", (size, size), (238, 242, 232, 255))
    draw = ImageDraw.Draw(img)
    half = size // 2  # 512

    # --- A. Top-Left 512x512: Helmet & Recessed Matcha-Yellow Visor Face ---
    yy, xx = np.mgrid[0:half, 0:half].astype(np.float32)
    # Normalized [-1, 1] across front hemisphere (+X right, +Y down in image)
    nx = (xx - half * 0.5) / (half * 0.5)
    ny = (yy - half * 0.5) / (half * 0.5)

    # Base pearl-white helmet with subtle warm top highlight & soft sage lower-rim shading
    r = np.full_like(nx, 238.0)
    g = np.full_like(nx, 242.0)
    b = np.full_like(nx, 232.0)

    rim_dist = np.clip(np.sqrt(nx * nx + ny * ny), 0.0, 1.4)
    shade = np.clip((rim_dist - 0.55) / 0.65, 0.0, 1.0)
    r -= shade * 16.0
    g -= shade * 11.0
    b -= shade * 18.0

    # Visor mask superellipse region: centered slightly below middle (ny in [-0.20, +0.48])
    vx = nx / 0.62
    vy = (ny - 0.13) / 0.34
    # Slight cute dip at top-center (M-arch following the wavy eyebrow) and rounded cheeks
    top_arch = 0.08 * np.cos(np.clip(nx / 0.58, -1.0, 1.0) * math.pi)
    vy_arched = (ny - (0.14 + top_arch * 0.45)) / 0.33
    sdist = (np.abs(vx) ** 2.6 + np.abs(vy_arched) ** 2.4) ** (1.0 / 2.5)

    # Outer recessed bevel border around visor
    visor_outer = np.clip((1.06 - sdist) / 0.07, 0.0, 1.0)
    visor_inner = np.clip((0.99 - sdist) / 0.06, 0.0, 1.0)

    # Vertical color gradient inside visor:
    # Upper visor (eye surround): rich matcha-olive (#759640 -> 117, 150, 64)
    # Lower face / cheeks: warm sunny yellow-green (#D2D76D -> 210, 215, 109)
    # Chin bottom edge: warm golden-olive shadow (#9E9545 -> 158, 149, 69)
    vt = np.clip((ny - (-0.12)) / 0.52, 0.0, 1.0)
    vr = np.where(vt < 0.62, 115.0 + (vt / 0.62) * 98.0, 213.0 - ((vt - 0.62) / 0.38) * 38.0)
    vg = np.where(vt < 0.62, 149.0 + (vt / 0.62) * 68.0, 217.0 - ((vt - 0.62) / 0.38) * 42.0)
    vb = np.where(vt < 0.62, 63.0 + (vt / 0.62) * 48.0, 111.0 - ((vt - 0.62) / 0.38) * 34.0)

    # Coral-peach glowing cheek blushes (#EC7E56 -> 236, 126, 86)
    blush_l = np.exp(-(((nx + 0.33) / 0.145) ** 2 + ((ny - 0.29) / 0.078) ** 2))
    blush_r = np.exp(-(((nx - 0.33) / 0.145) ** 2 + ((ny - 0.29) / 0.078) ** 2))
    blush = np.clip(blush_l + blush_r, 0.0, 1.0) * 0.78
    vr = vr * (1.0 - blush) + 238.0 * blush
    vg = vg * (1.0 - blush) + 124.0 * blush
    vb = vb * (1.0 - blush) + 84.0 * blush

    # Composite outer bevel (#5D7C2F) then inner visor gradient
    r = r * (1.0 - visor_outer) + 93.0 * visor_outer
    g = g * (1.0 - visor_outer) + 124.0 * visor_outer
    b = b * (1.0 - visor_outer) + 47.0 * visor_outer

    r = r * (1.0 - visor_inner) + vr * visor_inner
    g = g * (1.0 - visor_inner) + vg * visor_inner
    b = b * (1.0 - visor_inner) + vb * visor_inner

    face_arr = np.stack(
        [
            np.clip(r, 0, 255).astype(np.uint8),
            np.clip(g, 0, 255).astype(np.uint8),
            np.clip(b, 0, 255).astype(np.uint8),
            np.full_like(r, 255, dtype=np.uint8),
        ],
        axis=-1,
    )
    face_img = Image.fromarray(face_arr, mode="RGBA")
    fdraw = ImageDraw.Draw(face_img)

    # Forehead tiny sensor pinhole dot (matches reference photo!)
    cx_f = half // 2
    fdraw.ellipse((cx_f - 4, int(half * 0.19) - 4, cx_f + 4, int(half * 0.19) + 4), fill=(52, 68, 34, 255))

    # Cute gentle robot smile arc in lower-center yellow-green face
    mouth_y = int(half * 0.655)
    fdraw.arc(
        (cx_f - 26, mouth_y - 16, cx_f + 26, mouth_y + 12),
        start=20,
        end=160,
        fill=(72, 90, 38, 235),
        width=4,
    )
    img.paste(face_img, (0, 0))

    # --- B. Top-Right 512x512: Starry Deep-Cosmos Galaxy Anime Eye ---
    ey, ex = np.mgrid[0:half, 0:half].astype(np.float32)
    enx = (ex - half * 0.5) / (half * 0.5)
    eny = (ey - half * 0.5) / (half * 0.5)

    # Warm crisp sclera background (#F5F8F0) with soft subtle top lid shadow
    er = np.full_like(enx, 245.0) - np.clip((-eny + 0.3) * 14.0, 0.0, 18.0)
    eg = np.full_like(enx, 248.0) - np.clip((-eny + 0.3) * 12.0, 0.0, 16.0)
    eb = np.full_like(enx, 240.0) - np.clip((-eny + 0.3) * 10.0, 0.0, 14.0)

    # Large vertical-oval galaxy iris occupying ~76% of the eye lens
    ix = enx / 0.72
    iy = (eny - 0.02) / 0.80
    irad = np.sqrt(ix * ix + iy * iy)
    iris_mask = np.clip((1.0 - irad) / 0.045, 0.0, 1.0)

    # Rich vertical + radial cosmos gradient inside iris:
    # Top: deep midnight indigo (#191233) -> Mid: cosmic purple (#3D2C73) -> Bottom glow: violet-lilac (#7B63BD)
    igy = np.clip((iy + 0.85) / 1.75, 0.0, 1.0)
    ir_c = 24.0 + (igy ** 1.35) * 106.0
    ig_c = 18.0 + (igy ** 1.40) * 84.0
    ib_c = 52.0 + (igy ** 1.20) * 146.0

    # Dark limbal outer ring
    limbal = np.clip((irad - 0.82) / 0.16, 0.0, 1.0)
    ir_c = ir_c * (1.0 - limbal * 0.65) + 18.0 * (limbal * 0.65)
    ig_c = ig_c * (1.0 - limbal * 0.65) + 13.0 * (limbal * 0.65)
    ib_c = ib_c * (1.0 - limbal * 0.65) + 38.0 * (limbal * 0.65)

    # Deep velvety pupil core
    prad = np.sqrt((ix / 0.44) ** 2 + ((iy + 0.02) / 0.46) ** 2)
    pupil = np.clip((1.0 - prad) / 0.18, 0.0, 1.0) * 0.82
    ir_c = ir_c * (1.0 - pupil) + 14.0 * pupil
    ig_c = ig_c * (1.0 - pupil) + 10.0 * pupil
    ib_c = ib_c * (1.0 - pupil) + 30.0 * pupil

    er = er * (1.0 - iris_mask) + ir_c * iris_mask
    eg = eg * (1.0 - iris_mask) + ig_c * iris_mask
    eb = eb * (1.0 - iris_mask) + ib_c * iris_mask

    # Upper dark eyelash / visor shadow frame around edge of eye dome
    outer_eye = np.sqrt((enx / 0.96) ** 2 + (eny / 0.96) ** 2)
    lash_top = np.clip((outer_eye - 0.88) / 0.08, 0.0, 1.0) * np.clip((-eny + 0.25) / 0.5, 0.0, 1.0)
    er = er * (1.0 - lash_top) + 38.0 * lash_top
    eg = eg * (1.0 - lash_top) + 48.0 * lash_top
    eb = eb * (1.0 - lash_top) + 24.0 * lash_top

    eye_arr = np.stack(
        [
            np.clip(er, 0, 255).astype(np.uint8),
            np.clip(eg, 0, 255).astype(np.uint8),
            np.clip(eb, 0, 255).astype(np.uint8),
            np.full_like(er, 255, dtype=np.uint8),
        ],
        axis=-1,
    )
    eye_img = Image.fromarray(eye_arr, mode="RGBA")
    edraw = ImageDraw.Draw(eye_img)

    # Starry galaxy flecks inside iris (deterministic golden-angle spiral)
    rng = np.random.default_rng(20261209)
    for _ in range(34):
        ang = float(rng.uniform(0, math.tau))
        rr = float(rng.uniform(0.22, 0.64))
        sx = int(half * (0.5 + rr * 0.34 * math.cos(ang)))
        sy = int(half * (0.51 + rr * 0.38 * math.sin(ang)))
        sr = int(rng.choice([2, 2, 3, 4]))
        alpha = int(rng.integers(140, 245))
        edraw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(235, 228, 255, alpha))

    # Lower lavender crescent shimmer highlight
    shimmer = Image.new("RGBA", (half, half), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shimmer)
    sdraw.arc(
        (int(half * 0.24), int(half * 0.22), int(half * 0.76), int(half * 0.80)),
        start=35,
        end=145,
        fill=(186, 166, 255, 135),
        width=14,
    )
    shimmer = shimmer.filter(ImageFilter.GaussianBlur(radius=6))
    eye_img = Image.alpha_composite(eye_img, shimmer)
    edraw = ImageDraw.Draw(eye_img)

    # Primary oversized glossy top-left catchlight + crisp bottom-right secondary catchlight
    edraw.ellipse(
        (int(half * 0.27), int(half * 0.21), int(half * 0.46), int(half * 0.41)),
        fill=(255, 255, 255, 250),
    )
    edraw.ellipse(
        (int(half * 0.58), int(half * 0.61), int(half * 0.68), int(half * 0.71)),
        fill=(255, 255, 255, 235),
    )
    edraw.ellipse(
        (int(half * 0.23), int(half * 0.44), int(half * 0.29), int(half * 0.50)),
        fill=(255, 255, 255, 195),
    )
    img.paste(eye_img, (half, 0))

    # --- C. Bottom Half: Solid Swatches, Joint Tick-Mark Dial & Ear Gradient ---
    swatch_colors = [
        (238, 242, 232, 255),  # white_armor
        (125, 157, 70, 255),   # matcha_main
        (159, 185, 101, 255),  # sage_light
        (102, 136, 52, 255),   # brow_green
        (52, 70, 34, 255),     # dark_joint
        (38, 50, 152, 255),    # cobalt_blue
        (24, 32, 107, 255),    # navy_sole
        (235, 130, 90, 255),   # blush_glow
    ]
    sw_w = size // 8
    for idx, col in enumerate(swatch_colors):
        x0 = idx * sw_w
        draw.rectangle((x0, half, x0 + sw_w, int(size * 0.75)), fill=col)

    # Bottom-left [0..512, 768..1024]: Joint Cap Dial with crisp white alignment tick-mark!
    draw.rectangle((0, int(size * 0.75), half, size), fill=(224, 230, 217, 255))
    dcx = int(size * DIAL_UV_CENTER[0])
    dcy = int(size * DIAL_UV_CENTER[1])
    dr = int(size * DIAL_UV_RADIUS)
    draw.ellipse((dcx - dr, dcy - dr, dcx + dr, dcy + dr), fill=(215, 222, 207, 255), outline=(182, 191, 173, 255), width=6)
    # Crisp white indicator tick-mark from mid-radius to outer rim (matches 爱湫's elbow/knee dials!)
    draw.rounded_rectangle(
        (dcx - 5, dcy + int(dr * 0.18), dcx + 5, dcy + int(dr * 0.84)),
        radius=4,
        fill=(252, 254, 250, 255),
    )

    # Bottom-right [512..1024, 768..1024]: Smooth sage-to-cream gradient for ear-horn pods
    gh = size - int(size * 0.75)
    gy = np.linspace(0.0, 1.0, gh, dtype=np.float32)[:, None]
    gr = np.broadcast_to((122.0 + gy * 58.0).astype(np.uint8), (gh, half))
    gg = np.broadcast_to((154.0 + gy * 52.0).astype(np.uint8), (gh, half))
    gb = np.broadcast_to((68.0 + gy * 54.0).astype(np.uint8), (gh, half))
    ga = np.full((gh, half), 255, dtype=np.uint8)
    grad_img = Image.fromarray(np.stack([gr, gg, gb, ga], axis=-1), mode="RGBA")
    img.paste(grad_img, (half, int(size * 0.75)))

    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 2. Mesh Builder Utilities (Watertight Smooth Normals + Bone Skinning)
# ---------------------------------------------------------------------------

class SkinnedMeshBuilder:
    def __init__(self) -> None:
        self.positions: List[np.ndarray] = []
        self.normals: List[np.ndarray] = []
        self.uvs: List[np.ndarray] = []
        self.joints: List[np.ndarray] = []
        self.weights: List[np.ndarray] = []
        self.indices: List[np.ndarray] = []
        self.vert_count = 0

    def add_part(
        self,
        pos: np.ndarray,
        norm: np.ndarray,
        uv: np.ndarray,
        idx: np.ndarray,
        bone_idx: int,
        joints_override: np.ndarray | None = None,
        weights_override: np.ndarray | None = None,
    ) -> None:
        n = len(pos)
        pos = np.asarray(pos, dtype=np.float32)
        norm = np.asarray(norm, dtype=np.float32)
        nlen = np.linalg.norm(norm, axis=1, keepdims=True)
        norm = np.where(nlen > 1e-6, norm / np.maximum(nlen, 1e-6), np.array([[0.0, 1.0, 0.0]], dtype=np.float32))
        uv = np.asarray(uv, dtype=np.float32)
        idx = np.asarray(idx, dtype=np.uint32) + self.vert_count

        if joints_override is not None and weights_override is not None:
            j = np.asarray(joints_override, dtype=np.uint16)
            w = np.asarray(weights_override, dtype=np.float32)
        else:
            j = np.zeros((n, 4), dtype=np.uint16)
            j[:, 0] = bone_idx
            w = np.zeros((n, 4), dtype=np.float32)
            w[:, 0] = 1.0

        self.positions.append(pos)
        self.normals.append(norm)
        self.uvs.append(uv)
        self.joints.append(j)
        self.weights.append(w)
        self.indices.append(idx)
        self.vert_count += n


def rot_matrix_from_dirs(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """3x3 rotation matrix rotating unit vector a to unit vector b."""
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if c > 0.99999:
        return np.eye(3, dtype=np.float32)
    if c < -0.99999:
        ortho = np.array([1.0, 0.0, 0.0], dtype=np.float32) if abs(a[0]) < 0.9 else np.array([0.0, 0.0, 1.0], dtype=np.float32)
        axis = np.cross(a, ortho)
        axis /= np.linalg.norm(axis)
        return (2.0 * np.outer(axis, axis) - np.eye(3)).astype(np.float32)
    s = np.linalg.norm(v)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]], dtype=np.float32)
    return (np.eye(3, dtype=np.float32) + vx + (vx @ vx) * ((1.0 - c) / (s * s))).astype(np.float32)


def rot_xyz(rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> np.ndarray:
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    mx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float32)
    my = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float32)
    mz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float32)
    return mz @ my @ mx


def make_uv_ellipsoid(
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float],
    swatch: str,
    rings: int = 28,
    sectors: int = 36,
    rot: np.ndarray | None = None,
    uv_mode: str = "swatch",
    flip_x_uv: bool = False,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Generates a smooth ellipsoid with swatch, ear-gradient, or front-helmet UVs."""
    rx, ry, rz = radii
    pos_list = []
    norm_list = []
    uv_list = []

    su, sv = SWATCH_CENTERS.get(swatch, SWATCH_CENTERS["white_armor"])

    for i in range(rings + 1):
        v_frac = i / rings
        phi = v_frac * math.pi  # 0 (top +Y) -> pi (bottom -Y)
        sp, cp = math.sin(phi), math.cos(phi)
        for j in range(sectors + 1):
            u_frac = j / sectors
            theta = u_frac * math.tau  # around Y, starting +Z at theta=0
            st, ct = math.sin(theta), math.cos(theta)
            ux = sp * st
            uy = cp
            uz = sp * ct

            p = np.array([ux * rx, uy * ry, uz * rz], dtype=np.float32)
            n = np.array([ux / max(rx, 1e-4), uy / max(ry, 1e-4), uz / max(rz, 1e-4)], dtype=np.float32)

            if uv_mode == "helmet_front":
                # Map front hemisphere (uz > -0.15) smoothly onto [0..0.5, 0..0.5], back onto white helmet rim
                if uz > 0.0:
                    fu = 0.25 + np.clip(ux * 0.96, -0.96, 0.96) * 0.24
                    fv = 0.25 - np.clip(uy * 0.96, -0.96, 0.96) * 0.24
                else:
                    fu, fv = 0.03, 0.03  # pure pearl-white helmet corner
                uv_list.append([fu, fv])
            elif uv_mode == "ear_grad":
                # Vertical gradient from base (cp=-1) to tip (cp=+1) in bottom-right UV strip
                t = 0.5 * (uy + 1.0)
                uv_list.append([0.75, 0.77 + t * 0.20])
            else:
                uv_list.append([su, sv])

            if rot is not None:
                p = rot @ p
                n = rot @ n
            pos_list.append(p + np.array(center, dtype=np.float32))
            norm_list.append(n)

    indices = []
    stride = sectors + 1
    for i in range(rings):
        for j in range(sectors):
            a = i * stride + j
            b = a + stride
            c = a + 1
            d = b + 1
            # Verify CCW outward winding: ux=sp*st, uy=cp, uz=sp*ct -> (a, b, c) is outward CCW!
            indices.extend([a, b, c, c, b, d])

    return (
        np.array(pos_list, dtype=np.float32),
        np.array(norm_list, dtype=np.float32),
        np.array(uv_list, dtype=np.float32),
        np.array(indices, dtype=np.uint32),
    )


def make_eye_dome(
    head_center: Tuple[float, float, float],
    head_radii: Tuple[float, float, float],
    side: int,  # -1 for right (-X), +1 for left (+X)
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Creates a flush, curved 3D anime galaxy-eye lens sitting cleanly on the visor surface."""
    cx, cy, cz = head_center
    rx, ry, rz = head_radii
    # Eye angular center on front of helmet
    ang_x0 = side * 0.40  # ~23 deg left/right
    ang_y0 = -0.02
    w_ang = 0.285
    h_ang = 0.305

    grid = 22
    pos_list = []
    norm_list = []
    uv_list = []

    for iy in range(grid + 1):
        ty = (iy / grid) * 2.0 - 1.0  # -1 (top) .. +1 (bottom)
        for ix in range(grid + 1):
            tx = (ix / grid) * 2.0 - 1.0  # -1 (left) .. +1 (right)
            r2 = tx * tx + ty * ty
            r_clamped = min(1.0, math.sqrt(r2))
            ang = math.atan2(ty, tx)
            # Project square grid onto smooth circular/oval disc (Fernandez-Guasti squircle->disc)
            dx = r_clamped * math.cos(ang)
            dy = r_clamped * math.sin(ang)

            theta = ang_x0 + dx * w_ang
            lat = ang_y0 - dy * h_ang
            cl = math.cos(lat)
            ux = cl * math.sin(theta)
            uy = math.sin(lat)
            uz = cl * math.cos(theta)

            # Subtle outward lens dome relief (0.011 at center -> 0.002 at edge)
            bulge = 1.004 + 0.026 * max(0.0, 1.0 - r_clamped * r_clamped)
            px = cx + ux * rx * bulge
            py = cy + uy * ry * bulge
            pz = cz + uz * rz * bulge

            n = np.array([ux / rx, uy / ry, uz / rz], dtype=np.float32)
            # Map onto Top-Right [0.5..1.0, 0.0..0.5] galaxy eye texture
            u = 0.75 + dx * 0.235
            v = 0.25 + dy * 0.235

            pos_list.append([px, py, pz])
            norm_list.append(n)
            uv_list.append([u, v])

    indices = []
    stride = grid + 1
    for iy in range(grid):
        for ix in range(grid):
            a = iy * stride + ix
            b = a + stride
            c = a + 1
            d = b + 1
            indices.extend([a, b, c, c, b, d])

    return (
        np.array(pos_list, dtype=np.float32),
        np.array(norm_list, dtype=np.float32),
        np.array(uv_list, dtype=np.float32),
        np.array(indices, dtype=np.uint32),
    )


def make_swept_tube(
    curve_pts: np.ndarray,
    radii: np.ndarray,
    swatch: str,
    radial_segs: int = 16,
    cap_ends: bool = True,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Sweeps a variable-radius smooth circular cross-section along a 3D polyline."""
    m = len(curve_pts)
    su, sv = SWATCH_CENTERS[swatch]
    tangents = np.zeros_like(curve_pts)
    tangents[0] = curve_pts[1] - curve_pts[0]
    tangents[-1] = curve_pts[-1] - curve_pts[-2]
    if m > 2:
        tangents[1:-1] = curve_pts[2:] - curve_pts[:-2]
    tangents /= np.maximum(np.linalg.norm(tangents, axis=1, keepdims=True), 1e-6)

    # Parallel-transport frames along curve
    up = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    if abs(float(np.dot(tangents[0], up))) > 0.92:
        up = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    n0 = np.cross(up, tangents[0])
    n0 /= np.linalg.norm(n0)
    b0 = np.cross(tangents[0], n0)

    normals_frame = [n0]
    binormals_frame = [b0]
    for i in range(1, m):
        R = rot_matrix_from_dirs(tangents[i - 1], tangents[i])
        ni = R @ normals_frame[-1]
        ni -= tangents[i] * float(np.dot(ni, tangents[i]))
        ni /= max(float(np.linalg.norm(ni)), 1e-6)
        bi = np.cross(tangents[i], ni)
        normals_frame.append(ni)
        binormals_frame.append(bi)

    pos_list = []
    norm_list = []
    uv_list = []

    for i in range(m):
        c = curve_pts[i]
        r = float(radii[i])
        nf = normals_frame[i]
        bf = binormals_frame[i]
        for j in range(radial_segs + 1):
            ang = (j / radial_segs) * math.tau
            ca, sa = math.cos(ang), math.sin(ang)
            out_dir = ca * nf + sa * bf
            pos_list.append(c + out_dir * r)
            norm_list.append(out_dir)
            uv_list.append([su, sv])

    indices = []
    stride = radial_segs + 1
    for i in range(m - 1):
        for j in range(radial_segs):
            a = i * stride + j
            b = a + stride
            c = a + 1
            d = b + 1
            indices.extend([a, c, b, c, d, b])

    if cap_ends:
        # Rounded start & end hemisphere caps
        for end_idx, sign in [(0, -1.0), (m - 1, 1.0)]:
            base_c = curve_pts[end_idx]
            base_r = float(radii[end_idx])
            if base_r < 1e-4:
                continue
            t_dir = tangents[end_idx] * sign
            nf = normals_frame[end_idx]
            bf = binormals_frame[end_idx]
            cap_start = len(pos_list)
            cap_rings = 5
            for ir in range(cap_rings + 1):
                phi = (ir / cap_rings) * (math.pi * 0.5)
                cp, sp = math.cos(phi), math.sin(phi)
                for j in range(radial_segs + 1):
                    ang = (j / radial_segs) * math.tau
                    radial = math.cos(ang) * nf + math.sin(ang) * bf
                    out_n = cp * radial + sp * t_dir
                    pos_list.append(base_c + out_n * base_r)
                    norm_list.append(out_n)
                    uv_list.append([su, sv])
            for ir in range(cap_rings):
                for j in range(radial_segs):
                    a = cap_start + ir * stride + j
                    b = a + stride
                    c = a + 1
                    d = b + 1
                    if sign > 0:
                        indices.extend([a, c, b, c, d, b])
                    else:
                        indices.extend([a, b, c, c, b, d])

    return (
        np.array(pos_list, dtype=np.float32),
        np.array(norm_list, dtype=np.float32),
        np.array(uv_list, dtype=np.float32),
        np.array(indices, dtype=np.uint32),
    )


def make_limb_capsule(
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    r0: float,
    r1: float,
    swatch: str,
    segs: int = 12,
    radial_segs: int = 20,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    pts = np.linspace(np.array(p0, dtype=np.float32), np.array(p1, dtype=np.float32), segs)
    rads = np.linspace(r0, r1, segs, dtype=np.float32)
    return make_swept_tube(pts, rads, swatch=swatch, radial_segs=radial_segs, cap_ends=True)


def make_joint_drum_x(
    center: Tuple[float, float, float],
    half_width: float,
    radius: float,
    outer_side: int,  # +1 if outer cap faces +X, -1 if outer cap faces -X
    radial_segs: int = 24,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Creates a horizontal X-axis mechanical joint cylinder with a white tick-mark dial on the outer cap."""
    cx, cy, cz = center
    su, sv = SWATCH_CENTERS["white_armor"]
    du, dv = DIAL_UV_CENTER
    dr = DIAL_UV_RADIUS * 0.92

    pos_list = []
    norm_list = []
    uv_list = []
    indices = []

    # Cylinder barrel along X
    for ix, x_off in enumerate([-half_width, half_width]):
        for j in range(radial_segs + 1):
            ang = (j / radial_segs) * math.tau
            ny, nz = math.cos(ang), math.sin(ang)
            pos_list.append([cx + x_off, cy + ny * radius, cz + nz * radius])
            norm_list.append([0.0, ny, nz])
            uv_list.append([su, sv])
    stride = radial_segs + 1
    for j in range(radial_segs):
        a = j
        b = stride + j
        c = j + 1
        d = stride + j + 1
        indices.extend([a, c, b, c, d, b])

    # Flat circular end-caps (-X and +X)
    for cap_sign in (-1, 1):
        is_outer = cap_sign == outer_side
        cap_start = len(pos_list)
        x_cap = cx + cap_sign * half_width
        pos_list.append([x_cap, cy, cz])
        norm_list.append([float(cap_sign), 0.0, 0.0])
        uv_list.append([du, dv] if is_outer else [su, sv])

        for j in range(radial_segs + 1):
            ang = (j / radial_segs) * math.tau
            ny, nz = math.cos(ang), math.sin(ang)
            pos_list.append([x_cap, cy + ny * radius, cz + nz * radius])
            norm_list.append([float(cap_sign), 0.0, 0.0])
            if is_outer:
                # Rotate dial tick-mark slightly forward-down just like the reference image!
                rot_ang = ang - 0.35
                uv_list.append([du + math.sin(rot_ang) * dr, dv - math.cos(rot_ang) * dr])
            else:
                uv_list.append([su, sv])

        for j in range(radial_segs):
            c0 = cap_start
            p1 = cap_start + 1 + j
            p2 = cap_start + 1 + j + 1
            if cap_sign > 0:
                indices.extend([c0, p1, p2])
            else:
                indices.extend([c0, p2, p1])

    return (
        np.array(pos_list, dtype=np.float32),
        np.array(norm_list, dtype=np.float32),
        np.array(uv_list, dtype=np.float32),
        np.array(indices, dtype=np.uint32),
    )


# ---------------------------------------------------------------------------
# 3. Assemble Complete 19-Bone 爱湫 (AiQiu) Humanoid Rig & Skinned Geometry
# ---------------------------------------------------------------------------

def build_aiqiu_glb(out_path: Path, atlas_preview_path: Path | None = None) -> bytes:
    png_bytes = build_texture_atlas(1024)
    if atlas_preview_path is not None:
        atlas_preview_path.parent.mkdir(parents=True, exist_ok=True)
        atlas_preview_path.write_bytes(png_bytes)

    # Humanoid skeleton world bind positions (character faces +Z; +X = anatomical Left / viewer Right)
    # Tuned specifically for KuroCat's 3D keyboard & mouse IK reach!
    bone_defs: List[Tuple[str, int, Tuple[float, float, float]]] = [
        ("root",          -1, (0.00, 0.00,  0.00)),   # 0
        ("hips",           0, (0.00, 0.64,  0.00)),   # 1
        ("spine",          1, (0.00, 0.78,  0.00)),   # 2
        ("chest",          2, (0.00, 0.96,  0.00)),   # 3
        ("neck",           3, (0.00, 1.19,  0.01)),   # 4
        ("head",           4, (0.00, 1.25,  0.02)),   # 5
        # Anatomical Left (+X = viewer right)
        ("leftShoulder",   3, (0.19, 1.06,  0.00)),   # 6
        ("leftUpperArm",   6, (0.29, 1.03,  0.00)),   # 7
        ("leftLowerArm",   7, (0.37, 0.68, -0.04)),   # 8  (chibi plump upper arm)
        ("leftHand",       8, (0.25, 0.61,  0.34)),   # 9  (chibi forearm poised over keyboard!)
        # Anatomical Right (-X = viewer left / desk mouse side)
        ("rightShoulder",  3, (-0.19, 1.06, 0.00)),   # 10
        ("rightUpperArm", 10, (-0.29, 1.03, 0.00)),   # 11
        ("rightLowerArm", 11, (-0.37, 0.68, -0.04)),  # 12
        ("rightHand",     12, (-0.25, 0.61, 0.34)),   # 13
        # Legs
        ("leftUpperLeg",   1, (0.16, 0.62,  0.00)),   # 14
        ("leftLowerLeg",  14, (0.17, 0.38, -0.01)),   # 15
        ("leftFoot",      15, (0.17, 0.10,  0.01)),   # 16
        ("rightUpperLeg",  1, (-0.16, 0.62, 0.00)),   # 17
        ("rightLowerLeg", 17, (-0.17, 0.38, -0.01)),  # 18
        ("rightFoot",     18, (-0.17, 0.10, 0.01)),   # 19
    ]
    bidx = {name: i for i, (name, _, _) in enumerate(bone_defs)}
    bpos = {name: pos for name, _, pos in bone_defs}

    mb = SkinnedMeshBuilder()

    # ==================== HEAD (bone: head) ====================
    head_c = (0.0, 1.59, 0.04)
    head_r = (0.415, 0.380, 0.380)
    # 1. Main sculpted pearl-white helmet + front visor/cheeks/blush/smile texture
    mb.add_part(*make_uv_ellipsoid(head_c, head_r, "white_armor", rings=40, sectors=52, uv_mode="helmet_front"), bidx["head"])

    # 2. Left & right 3D curved starry-galaxy anime eye domes
    mb.add_part(*make_eye_dome(head_c, head_r, side=-1), bidx["head"])
    mb.add_part(*make_eye_dome(head_c, head_r, side=+1), bidx["head"])

    # 3. Signature 3D Wavy Matcha-Green Eyebrow Ridge ("M" gull-wing brow!)
    brow_n = 37
    brow_pts = []
    brow_rads = []
    for k in range(brow_n):
        t = (k / (brow_n - 1)) * 2.0 - 1.0  # -1 .. +1 across forehead
        bx = t * 0.322
        # M-wave curve: dips cute & low at center bridge (t=0), arches high over eyes (|t|~0.55), curls up at tips!
        arch = 0.072 * math.sin(abs(t) * math.pi * 0.92) + 0.026 * (t * t)
        by = 1.668 + arch
        # Hug the curved front surface of the helmet sphere
        rem = max(0.04, 1.0 - (bx / head_r[0]) ** 2 - ((by - head_c[1]) / head_r[1]) ** 2)
        bz = head_c[2] + math.sqrt(rem) * head_r[2] + 0.025
        brow_pts.append([bx, by, bz])
        # Plump rounded brow thickness, slightly fuller over the outer arches & center crest
        rad = 0.040 + 0.013 * math.sin(abs(t) * math.pi * 0.85)
        brow_rads.append(rad)
    mb.add_part(
        *make_swept_tube(np.array(brow_pts, dtype=np.float32), np.array(brow_rads, dtype=np.float32), "brow_green", radial_segs=16),
        bidx["head"],
    )

    # 4. Two Iconic Top Matcha-Sage Ear-Horn Pods + Two Cute Lower Olive Ear Nubs
    for side in (-1, 1):
        # Upper rounded ear-horn pod (tilted outward & slightly back)
        ear_rot = rot_xyz(rx=-0.16, ry=0.0, rz=-side * 0.68)
        mb.add_part(
            *make_uv_ellipsoid(
                (side * 0.335, 1.86, 0.00),
                (0.122, 0.192, 0.110),
                "sage_light",
                rings=22,
                sectors=28,
                rot=ear_rot,
                uv_mode="ear_grad",
            ),
            bidx["head"],
        )
        # Lower small rounded olive-green ear nub
        nub_rot = rot_xyz(rx=0.0, ry=0.0, rz=-side * 0.35)
        mb.add_part(
            *make_uv_ellipsoid(
                (side * 0.415, 1.56, -0.01),
                (0.060, 0.046, 0.050),
                "matcha_main",
                rings=14,
                sectors=18,
                rot=nub_rot,
            ),
            bidx["head"],
        )

    # 5. Neck collar actuator (bone: neck)
    mb.add_part(*make_limb_capsule((0.0, 1.15, 0.01), (0.0, 1.26, 0.02), 0.095, 0.090, "dark_joint", segs=6), bidx["neck"])

    # ==================== TORSO & BACK HANDLE (chest, spine, hips) ====================
    # Olive-matcha sculpted chest armor
    mb.add_part(*make_uv_ellipsoid((0.0, 0.99, 0.01), (0.235, 0.215, 0.185), "matcha_main", rings=26, sectors=32), bidx["chest"])
    # Subtle pearl-white upper-chest trim & side rib accents
    for side in (-1, 1):
        mb.add_part(
            *make_uv_ellipsoid((side * 0.185, 0.95, 0.02), (0.062, 0.125, 0.125), "white_armor", rings=16, sectors=20),
            bidx["chest"],
        )
        # Signature Royal Cobalt-Blue circular shoulder rings!
        ring_rot = rot_xyz(ry=side * 0.20, rz=-side * 0.12)
        mb.add_part(
            *make_uv_ellipsoid((side * 0.228, 1.03, 0.01), (0.036, 0.098, 0.098), "cobalt_blue", rings=18, sectors=24, rot=ring_rot),
            bidx["chest"],
        )

    # Cute U-shaped green carry-handle loop on upper back (matches reference photo!)
    handle_pts = []
    handle_rads = []
    for k in range(19):
        ang = (k / 18) * math.pi  # 0 .. pi
        hx = math.cos(ang) * 0.095
        hy = 1.05 + math.sin(ang) * 0.018
        hz = -0.165 - math.sin(ang) * 0.075
        handle_pts.append([hx, hy, hz])
        handle_rads.append(0.019)
    mb.add_part(
        *make_swept_tube(np.array(handle_pts, dtype=np.float32), np.array(handle_rads, dtype=np.float32), "brow_green", radial_segs=12),
        bidx["chest"],
    )

    # Dark forest-green waist actuator (bone: spine)
    mb.add_part(*make_limb_capsule((0.0, 0.72, 0.0), (0.0, 0.83, 0.0), 0.145, 0.155, "dark_joint", segs=8), bidx["spine"])

    # Pearl-white rounded robot pelvis/hip chassis (bone: hips)
    mb.add_part(*make_uv_ellipsoid((0.0, 0.66, -0.01), (0.205, 0.115, 0.165), "white_armor", rings=20, sectors=26), bidx["hips"])

    # ==================== ARMS & MECHANICAL HANDS ====================
    for side, prefix in [(+1, "left"), (-1, "right")]:
        p_sh = bpos[f"{prefix}UpperArm"]
        p_el = bpos[f"{prefix}LowerArm"]
        p_wr = bpos[f"{prefix}Hand"]

        # Olive-green shoulder pad block inside white upper-arm yoke
        mb.add_part(
            *make_uv_ellipsoid((p_sh[0], p_sh[1] + 0.012, p_sh[2]), (0.082, 0.086, 0.082), "brow_green", rings=16, sectors=20),
            bidx[f"{prefix}UpperArm"],
        )
        # Pearl-white upper arm armor segment (plump rounded end overlaps seamlessly into elbow drum)
        p_ua_start = (p_sh[0] + side * 0.012, p_sh[1] - 0.030, p_sh[2])
        mb.add_part(
            *make_limb_capsule(p_ua_start, p_el, 0.078, 0.074, "white_armor", segs=10, radial_segs=18),
            bidx[f"{prefix}UpperArm"],
        )

        # Round mechanical elbow drum with white alignment tick-mark dial on outer side!
        mb.add_part(
            *make_joint_drum_x(p_el, half_width=0.078, radius=0.078, outer_side=side, radial_segs=22),
            bidx[f"{prefix}LowerArm"],
        )

        # Sculpted tapered pearl-white forearm armor (bone: LowerArm)
        mb.add_part(
            *make_limb_capsule(p_el, p_wr, 0.076, 0.062, "white_armor", segs=10, radial_segs=18),
            bidx[f"{prefix}LowerArm"],
        )

        # Dark-green robot palm (bone: Hand)
        palm_c = (p_wr[0] - side * 0.008, p_wr[1] - 0.012, p_wr[2] + 0.042)
        mb.add_part(
            *make_uv_ellipsoid(palm_c, (0.055, 0.042, 0.058), "dark_joint", rings=14, sectors=18),
            bidx[f"{prefix}Hand"],
        )

        # 3 Cute white articulated mechanical fingers + opposable thumb poised to press keys!
        for f_idx, fx_off in enumerate([-0.030, 0.0, 0.030]):
            f_base = (palm_c[0] + fx_off, palm_c[1] - 0.004, palm_c[2] + 0.044)
            f_mid = (f_base[0], f_base[1] - 0.018, f_base[2] + 0.038)
            f_tip = (f_base[0], f_base[1] - 0.042, f_base[2] + 0.056)
            f_pts = np.array([f_base, f_mid, f_tip], dtype=np.float32)
            f_rads = np.array([0.015, 0.014, 0.012], dtype=np.float32)
            mb.add_part(*make_swept_tube(f_pts, f_rads, "white_armor", radial_segs=10), bidx[f"{prefix}Hand"])

        # Thumb on inner side of hand
        th_base = (palm_c[0] - side * 0.042, palm_c[1] - 0.008, palm_c[2] + 0.012)
        th_tip = (th_base[0] - side * 0.018, th_base[1] - 0.026, th_base[2] + 0.045)
        mb.add_part(*make_limb_capsule(th_base, th_tip, 0.016, 0.013, "white_armor", segs=5, radial_segs=10), bidx[f"{prefix}Hand"])

    # ==================== LEGS & ROYAL-BLUE ROBOT SHOES ====================
    for side, prefix in [(+1, "left"), (-1, "right")]:
        p_hip = bpos[f"{prefix}UpperLeg"]
        p_kn = bpos[f"{prefix}LowerLeg"]
        p_ft = bpos[f"{prefix}Foot"]

        # Olive-green hip joint block
        mb.add_part(
            *make_uv_ellipsoid((p_hip[0], p_hip[1] - 0.02, p_hip[2] + 0.02), (0.072, 0.068, 0.078), "brow_green", rings=14, sectors=18),
            bidx[f"{prefix}UpperLeg"],
        )
        # Pearl-white thigh
        mb.add_part(
            *make_limb_capsule(p_hip, p_kn, 0.082, 0.076, "white_armor", segs=8, radial_segs=18),
            bidx[f"{prefix}UpperLeg"],
        )
        # Knee joint drum with outer tick-mark dial
        mb.add_part(
            *make_joint_drum_x(p_kn, half_width=0.078, radius=0.076, outer_side=side, radial_segs=20),
            bidx[f"{prefix}LowerLeg"],
        )
        # Flared two-tone lower leg (pearl-white inner/front + light sage outer/calf shell)
        mb.add_part(
            *make_limb_capsule(p_kn, p_ft, 0.076, 0.096, "white_armor", segs=9, radial_segs=18),
            bidx[f"{prefix}LowerLeg"],
        )
        mb.add_part(
            *make_limb_capsule(
                (p_kn[0] + side * 0.014, p_kn[1] - 0.02, p_kn[2] - 0.008),
                (p_ft[0] + side * 0.016, p_ft[1] + 0.01, p_ft[2] - 0.008),
                0.068,
                0.088,
                "sage_light",
                segs=8,
                radial_segs=16,
            ),
            bidx[f"{prefix}LowerLeg"],
        )
        # Royal-blue sporty robot sneaker + dark navy sole (feet grounded cleanly at y = 0.0)
        mb.add_part(
            *make_uv_ellipsoid((p_ft[0], 0.062, p_ft[2] + 0.035), (0.095, 0.056, 0.135), "cobalt_blue", rings=16, sectors=22),
            bidx[f"{prefix}Foot"],
        )
        mb.add_part(
            *make_uv_ellipsoid((p_ft[0], 0.024, p_ft[2] + 0.036), (0.098, 0.024, 0.140), "navy_sole", rings=12, sectors=20),
            bidx[f"{prefix}Foot"],
        )

    # -----------------------------------------------------------------------
    # 4. Pack Binary glTF 2.0 (.glb) with Skinning & Embedded PNG Atlas
    # -----------------------------------------------------------------------
    V_pos = np.concatenate(mb.positions, axis=0).astype(np.float32)
    V_norm = np.concatenate(mb.normals, axis=0).astype(np.float32)
    V_uv = np.concatenate(mb.uvs, axis=0).astype(np.float32)
    V_joints = np.concatenate(mb.joints, axis=0).astype(np.uint16)
    V_weights = np.concatenate(mb.weights, axis=0).astype(np.float32)
    F_idx = np.concatenate(mb.indices, axis=0).astype(np.uint32)

    # Compute column-major 4x4 inverseBindMatrices: T(-bone_world_pos)
    ibm_list = []
    for _, _, (bx, by, bz) in bone_defs:
        m = np.eye(4, dtype=np.float32)
        m[0, 3] = -bx
        m[1, 3] = -by
        m[2, 3] = -bz
        # glTF expects column-major order (transpose of standard row-major numpy array when flattened)
        ibm_list.append(m.T.reshape(16))
    IBM_bytes = np.stack(ibm_list, axis=0).astype(np.float32).tobytes()

    chunks: List[bytes] = []
    buffer_views = []

    def append_chunk(raw: bytes, target: int | None = None) -> int:
        offset = sum(len(c) for c in chunks)
        pad = (4 - (len(raw) % 4)) % 4
        chunks.append(raw + (b"\x00" * pad))
        bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(raw)}
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        return len(buffer_views) - 1

    bv_pos = append_chunk(V_pos.tobytes(), 34962)
    bv_norm = append_chunk(V_norm.tobytes(), 34962)
    bv_uv = append_chunk(V_uv.tobytes(), 34962)
    bv_joints = append_chunk(V_joints.tobytes(), 34962)
    bv_weights = append_chunk(V_weights.tobytes(), 34962)
    bv_idx = append_chunk(F_idx.tobytes(), 34963)
    bv_ibm = append_chunk(IBM_bytes, None)
    bv_png = append_chunk(png_bytes, None)

    bin_blob = b"".join(chunks)

    pos_min = V_pos.min(axis=0).tolist()
    pos_max = V_pos.max(axis=0).tolist()
    v_count = int(len(V_pos))
    i_count = int(len(F_idx))

    # Build glTF nodes: 0..19 are skeleton bones, node 20 is SkinnedMesh
    nodes = []
    children_map: Dict[int, List[int]] = {i: [] for i in range(len(bone_defs))}
    for i, (_, parent_idx, _) in enumerate(bone_defs):
        if parent_idx >= 0:
            children_map[parent_idx].append(i)

    for i, (name, parent_idx, pos) in enumerate(bone_defs):
        if parent_idx >= 0:
            ppos = bone_defs[parent_idx][2]
            rel = [round(pos[0] - ppos[0], 6), round(pos[1] - ppos[1], 6), round(pos[2] - ppos[2], 6)]
        else:
            rel = [round(pos[0], 6), round(pos[1], 6), round(pos[2], 6)]
        node_obj: Dict[str, object] = {"name": name, "translation": rel}
        if children_map[i]:
            node_obj["children"] = children_map[i]
        nodes.append(node_obj)

    mesh_node_idx = len(nodes)
    nodes.append({"name": "AiQiuRobotMesh", "mesh": 0, "skin": 0})

    gltf_doc = {
        "asset": {"version": "2.0", "generator": "AiQiu-KuroCat-SecondaryDev-Builder/1.0"},
        "scene": 0,
        "scenes": [{"name": "AiQiuScene", "nodes": [0, mesh_node_idx]}],
        "nodes": nodes,
        "skins": [
            {
                "name": "AiQiuHumanoidRig",
                "skeleton": 0,
                "joints": list(range(len(bone_defs))),
                "inverseBindMatrices": 6,
            }
        ],
        "meshes": [
            {
                "name": "AiQiuBody",
                "primitives": [
                    {
                        "attributes": {
                            "POSITION": 0,
                            "NORMAL": 1,
                            "TEXCOORD_0": 2,
                            "JOINTS_0": 3,
                            "WEIGHTS_0": 4,
                        },
                        "indices": 5,
                        "material": 0,
                        "mode": 4,
                    }
                ],
            }
        ],
        "materials": [
            {
                "name": "AiQiuHeadAndArmor",
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 0},
                    "metallicFactor": 0.04,
                    "roughnessFactor": 0.72,
                },
                "doubleSided": False,
            }
        ],
        "textures": [{"sampler": 0, "source": 0}],
        "samplers": [
            {
                "magFilter": 9729,  # LINEAR
                "minFilter": 9729,  # LINEAR
                "wrapS": 33071,     # CLAMP_TO_EDGE
                "wrapT": 33071,
            }
        ],
        "images": [{"bufferView": bv_png, "mimeType": "image/png", "name": "aiqiu_atlas"}],
        "accessors": [
            {"bufferView": bv_pos, "componentType": 5126, "count": v_count, "type": "VEC3", "min": pos_min, "max": pos_max},
            {"bufferView": bv_norm, "componentType": 5126, "count": v_count, "type": "VEC3"},
            {"bufferView": bv_uv, "componentType": 5126, "count": v_count, "type": "VEC2"},
            {"bufferView": bv_joints, "componentType": 5123, "count": v_count, "type": "VEC4"},
            {"bufferView": bv_weights, "componentType": 5126, "count": v_count, "type": "VEC4"},
            {"bufferView": bv_idx, "componentType": 5125, "count": i_count, "type": "SCALAR"},
            {"bufferView": bv_ibm, "componentType": 5126, "count": len(bone_defs), "type": "MAT4"},
        ],
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_blob)}],
    }

    json_bytes = json.dumps(gltf_doc, separators=(",", ":")).encode("utf-8")
    json_pad = (4 - (len(json_bytes) % 4)) % 4
    json_chunk = json_bytes + (b" " * json_pad)

    total_len = 12 + 8 + len(json_chunk) + 8 + len(bin_blob)
    glb = bytearray()
    glb.extend(struct.pack("<4sII", b"glTF", 2, total_len))
    glb.extend(struct.pack("<I4s", len(json_chunk), b"JSON"))
    glb.extend(json_chunk)
    glb.extend(struct.pack("<I4s", len(bin_blob), b"BIN\x00"))
    glb.extend(bin_blob)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    glb_bytes = bytes(glb)
    out_path.write_bytes(glb_bytes)
    print(f"[AiQiu-3D] Built {out_path} ({len(glb_bytes) / 1024:.1f} KB, verts={v_count}, tris={i_count // 3}, bones={len(bone_defs)})")
    return glb_bytes


if __name__ == "__main__":
    root_dir = Path(__file__).resolve().parent
    build_aiqiu_glb(
        root_dir / "dist" / "aiqiu.glb",
        atlas_preview_path=root_dir / "dist" / "aiqiu_atlas_preview.png",
    )
