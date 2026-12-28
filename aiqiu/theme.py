"""
爱湫 (AiQiu) 统一视觉主题、骨骼布局与静音低占运行时常量 (Single Source of Truth).
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

# KuroCat 全局无声 + 低功耗默认配置
SILENT_ECO_DEFAULTS: Dict[str, Any] = {
    "fpsCap": 30,
    "yieldOnFullscreen": True,
    "soundEnabled": False,
    "soundMuted": True,
    "idlePurrEnabled": False,
    "typingSoundEnabled": False,
}

# RGBA 2D/贴图调色板 (严格对齐爱湫吉祥物设定)
C_OUTLINE = (54, 70, 32, 255)
C_WHITE = (239, 243, 234, 255)
C_WHITE_SHADE = (216, 224, 208, 255)
C_MATCHA = (124, 156, 69, 255)
C_MATCHA_DARK = (96, 128, 48, 255)
C_SAGE = (160, 188, 102, 255)
C_BROW = (104, 138, 52, 255)
C_BLUSH = (238, 126, 86, 210)
C_BLUSH_HOT = (246, 112, 78, 240)
C_DARK_JOINT = (52, 70, 34, 255)
C_COBALT = (38, 50, 152, 255)
C_NAVY_SOLE = (24, 32, 107, 255)
C_SCLERA = (247, 250, 243, 255)

# 3D 贴图图集 UV 采样点与关节刻度盘坐标
SWATCH_CENTERS: Dict[str, Tuple[float, float]] = {
    "white_armor": (0.0714, 0.625),
    "matcha_main": (0.2143, 0.625),
    "sage_light":  (0.3571, 0.625),
    "brow_green":  (0.5000, 0.625),
    "dark_joint":  (0.6429, 0.625),
    "cobalt_blue": (0.7857, 0.625),
    "navy_sole":   (0.9286, 0.625),
}
SWATCH_COLORS: List[Tuple[int, int, int, int]] = [
    (238, 242, 232, 255),  # white_armor
    (125, 157, 70, 255),   # matcha_main
    (159, 185, 101, 255),  # sage_light
    (102, 136, 52, 255),   # brow_green
    (52, 70, 34, 255),     # dark_joint
    (38, 50, 152, 255),    # cobalt_blue
    (24, 32, 107, 255),    # navy_sole
]
DIAL_UV_CENTER = (0.25, 0.875)
DIAL_UV_RADIUS = 0.095

# 20 骨骼 Humanoid Rig (面朝 +Z; +X 为解剖学左侧 / 屏幕右侧; head 枢轴校准于颅心 y=1.42)
HUMANOID_BONES: List[Tuple[str, int, Tuple[float, float, float]]] = [
    ("root",          -1, (0.00, 0.00,  0.00)),
    ("hips",           0, (0.00, 0.64,  0.00)),
    ("spine",          1, (0.00, 0.78,  0.00)),
    ("chest",          2, (0.00, 0.96,  0.00)),
    ("neck",           3, (0.00, 1.18,  0.01)),
    ("head",           4, (0.00, 1.42,  0.02)),
    ("leftShoulder",   3, (0.19, 1.06,  0.00)),
    ("leftUpperArm",   6, (0.29, 1.03,  0.00)),
    ("leftLowerArm",   7, (0.37, 0.68, -0.04)),
    ("leftHand",       8, (0.25, 0.61,  0.34)),
    ("rightShoulder",  3, (-0.19, 1.06, 0.00)),
    ("rightUpperArm", 10, (-0.29, 1.03, 0.00)),
    ("rightLowerArm", 11, (-0.37, 0.68, -0.04)),
    ("rightHand",     12, (-0.25, 0.61, 0.34)),
    ("leftUpperLeg",   1, (0.16, 0.62,  0.00)),
    ("leftLowerLeg",  14, (0.17, 0.38, -0.01)),
    ("leftFoot",      15, (0.17, 0.10,  0.01)),
    ("rightUpperLeg",  1, (-0.16, 0.62, 0.00)),
    ("rightLowerLeg", 17, (-0.17, 0.38, -0.01)),
    ("rightFoot",     18, (-0.17, 0.10, 0.01)),
]


def make_kurocat_skin_theme(skin_id: str, name: str) -> Dict[str, Any]:
    """生成 KuroCat 皮肤配色元数据（同步驱动 3D 机械键盘与鼠标的抹茶绿+钴蓝背光）."""
    return {
        "id": skin_id,
        "name": name,
        "emoji": "🤖",
        "builtin": False,
        "furColor": "#EEF2E8",
        "furSecondaryColor": "#7D9D46",
        "outlineColor": "#364622",
        "maskColor": "#789843",
        "earOuterColor": "#9FB965",
        "earInnerColor": "#7D9D46",
        "eyeColorTop": "#3D2C73",
        "eyeColorBottom": "#7B63BD",
        "pupilColor": "#140E2A",
        "eyeCatchlight": True,
        "blushColor": "#EC7E56",
        "blushAlways": True,
        "armColor": "#EEF2E8",
        "pawColor": "#364622",
        "tailColor": "#668834",
        "tailHidden": True,
        "accentColor": "#94C846",
        "accentSideColor": "#3446D0",
        "pattern": "bicolor",
    }
