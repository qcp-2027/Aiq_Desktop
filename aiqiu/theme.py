"""
爱湫 (AiQiu) 纯 3D 模块化视觉主题、骨骼定义、材质色板与多装扮元数据 (Single Source of Truth).
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

# KuroCat 全局纯静音 + 3D 低功耗默认配置 (彻底移除 2D 模式与一切音频开销)
SILENT_ECO_DEFAULTS: Dict[str, Any] = {
    "renderMode": "3d",
    "fpsCap": 30,
    "yieldOnFullscreen": True,
    "soundEnabled": False,
    "soundMuted": True,
    "idlePurrEnabled": False,
    "typingSoundEnabled": False,
}

# 512x512 贴图图集布局:
# - 上半幅 v in [0.00, 0.70]: 高精 3D 光学曲面面罩 UV 区 (含星空紫虹膜与多款灵动表情)
# - 隔离带 v in [0.70, 0.72]: 橄榄绿防渗色安全隔离带
# - 下半幅 v in [0.72, 1.00]: 2 行 x 10 列共 20 格纯色材质色块 (每格 51x71 px)
VISOR_V_SCALE = 0.70

MATERIAL_PALETTE: Dict[str, Tuple[int, int, int, int]] = {
    "visor_face":      (124, 152, 64, 255),   # 0: 光学面罩 UV (独立映射上半幅)
    "white_armor":     (236, 237, 231, 255),  # 1: 珍珠暖白装甲
    "emblem_white":    (248, 250, 245, 255),  # 2: 胸前立体 EIR 亮白徽标
    "torso_olive":     (124, 148, 61, 255),   # 3: 抹茶橄榄绿主胸甲
    "belly_pistachio": (157, 173, 102, 255),  # 4: 前胸开心果浅绿双色嵌板
    "head_green_trim": (138, 164, 74, 255),   # 5: 波浪 M 浓眉 / 耳舱 / 肩章 / 护胫标
    "cobalt_blue":     (50, 68, 150, 255),    # 6: 皇家钴蓝肩环与运动机甲鞋
    "satin_aluminum":  (202, 207, 213, 255),  # 7: 喷砂银铝骨盆与关节环
    "forearm_stone":   (204, 203, 196, 255),  # 8: 暖石白前臂壳
    "porcelain_hand":  (239, 238, 233, 255),  # 9: 细腻瓷白机械手指
    "palm_olive":      (93, 115, 48, 255),    # 10: 橄榄绿防滑手掌
    "fingertip_mint":  (152, 174, 134, 255),  # 11: 薄荷绿硅胶指尖
    "carbon_dark":     (38, 42, 49, 255),     # 12: 深碳黑关节与橡胶鞋底
    "straw_gold":      (236, 201, 120, 255),  # 13: 海钓达人编织草帽主色
    "straw_band":      (198, 154, 76, 255),   # 14: 编织草帽纹理深金
    "bobber_red":      (236, 78, 66, 255),    # 15: 垂钓红白浮漂亮红
    "scarf_crimson":   (210, 48, 60, 255),    # 16: 金冠大师暖红围巾与红宝石
    "crown_gold":      (252, 206, 58, 255),   # 17: 黄金小皇冠与金鱼徽章
    "cyber_lime":      (156, 232, 84, 255),   # 18: 星际探索能量旋翼荧光绿
    "starlight_cyan":  (98, 206, 248, 255),   # 19: 星际推进器与蓝宝石高光
}

MATERIAL_KEYS: Tuple[str, ...] = tuple(MATERIAL_PALETTE.keys())
MAT_INDEX: Dict[str, int] = {k: i for i, k in enumerate(MATERIAL_KEYS)}


def swatch_uv_for_mat_id(mat_id: int) -> Tuple[float, float]:
    """返回第 mat_id (1..19) 号纯色材质在贴图图集下半幅格点中心的 UV 坐标."""
    slot = max(0, min(19, int(mat_id)))
    row = slot // 10
    col = slot % 10
    u = (col + 0.5) / 10.0
    v = 0.72 + (row + 0.5) * 0.14
    return (round(u, 5), round(v, 5))


SWATCH_CENTERS: Dict[str, Tuple[float, float]] = {
    k: swatch_uv_for_mat_id(idx) for idx, k in enumerate(MATERIAL_KEYS)
}
DIAL_UV_CENTER = SWATCH_CENTERS["satin_aluminum"]
DIAL_UV_RADIUS = 0.01

# 20 骨骼 Humanoid Rig 拓扑 (面朝 +Z; +X 为解剖学左侧 / 屏幕右侧; 精确世界坐标由真实模型关节覆盖)
HUMANOID_BONES: List[Tuple[str, int, Tuple[float, float, float]]] = [
    ("root",          -1, (0.00, 0.00,  0.00)),
    ("hips",           0, (0.00, 0.58,  0.00)),
    ("spine",          1, (0.00, 0.62,  0.00)),
    ("chest",          2, (0.00, 0.66,  0.00)),
    ("neck",           3, (0.00, 0.89,  0.00)),
    ("head",           4, (0.00, 0.99,  0.01)),
    ("leftShoulder",   3, (0.14, 0.90,  0.00)),
    ("leftUpperArm",   6, (0.20, 0.91,  0.00)),
    ("leftLowerArm",   7, (0.23, 0.74,  0.05)),
    ("leftHand",       8, (0.18, 0.62,  0.22)),
    ("rightShoulder",  3, (-0.14, 0.90, 0.00)),
    ("rightUpperArm", 10, (-0.20, 0.91, 0.00)),
    ("rightLowerArm", 11, (-0.23, 0.74, 0.05)),
    ("rightHand",     12, (-0.18, 0.62, 0.22)),
    ("leftUpperLeg",   1, (0.15, 0.53,  0.00)),
    ("leftLowerLeg",  14, (0.15, 0.29,  0.00)),
    ("leftFoot",      15, (0.15, 0.04,  0.01)),
    ("rightUpperLeg",  1, (-0.15, 0.53, 0.00)),
    ("rightLowerLeg", 17, (-0.15, 0.29, 0.00)),
    ("rightFoot",     18, (-0.15, 0.04, 0.01)),
]

# 四款纯 3D 多样化主题装扮定义 (ID 严格对齐 KuroCat wardrobe.rs `<base>-3d` 规范化契约)
AIQIU_3D_VARIANTS: Dict[str, Dict[str, Any]] = {
    "aiqiu-3d": {
        "shortCode": "KC3D-AIQIU3",
        "title": "爱湫 · 元气标准",
        "emoji": "🤖",
        "description": "基于 AIQ11 Pro 真实雕刻网格重塑的均衡可爱比例 3D 爱湫（元气星空眼）",
        "expression": "cute",
        "prop_preset": "standard",
        "activateOnImport": True,
        "accentColor": "#94C846",
        "accentSideColor": "#3446D0",
    },
    "aiqiu-angler-3d": {
        "shortCode": "KC3D-ANGLER",
        "title": "爱湫 · 海钓达人",
        "emoji": "🎣",
        "description": "头戴 3D 编织遮阳渔夫草帽与金鱼徽章、腰挂红白浮漂的垂钓专属爱湫（支持荷塘/出海/极光冰钓）",
        "expression": "angler",
        "prop_preset": "angler",
        "activateOnImport": False,
        "accentColor": "#38BDF8",
        "accentSideColor": "#FACC15",
    },
    "aiqiu-explorer-3d": {
        "shortCode": "KC3D-EXPLOR",
        "title": "爱湫 · 星际探索",
        "emoji": "🚀",
        "description": "头顶双叶能量竹蜻蜓旋翼、背负双喷口推进小背包的星际科考爱湫",
        "expression": "explorer",
        "prop_preset": "explorer",
        "activateOnImport": False,
        "accentColor": "#A3E635",
        "accentSideColor": "#38BDF8",
    },
    "aiqiu-champion-3d": {
        "shortCode": "KC3D-CHAMP1",
        "title": "爱湫 · 金冠大师",
        "emoji": "👑",
        "description": "佩戴 3D 宝石黄金小皇冠与暖红针织围巾、弯月笑眼的满贯冠军爱湫",
        "expression": "champion",
        "prop_preset": "champion",
        "activateOnImport": False,
        "accentColor": "#FACC15",
        "accentSideColor": "#F43F5E",
    },
}


def make_kurocat_skin_theme(
    skin_id: str,
    name: str,
    emoji: str = "🤖",
    accent_color: str = "#94C846",
    accent_side_color: str = "#3446D0",
) -> Dict[str, Any]:
    """生成 KuroCat 皮肤配色元数据（同步驱动 3D 机械键盘与鼠标的定制主题光效）."""
    return {
        "id": skin_id,
        "name": name,
        "emoji": emoji,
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
        "accentColor": accent_color,
        "accentSideColor": accent_side_color,
        "pattern": "bicolor",
    }
