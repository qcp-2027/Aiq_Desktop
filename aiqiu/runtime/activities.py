"""
爱湫 (AiQiu) 3D 垂钓模式管家、四款 3D 主题换装与多样化互动编排器 (全程强制纯静音 sound=False).

支持能力:
1. 3D 出海帆船垂钓与水族箱管家 (100% 对齐 KuroCat v5.2.8 持久化契约):
   - auto / manual  (自动陪伴抛收竿 vs 手动控竿博弈)
   - casual / focus (休闲无限抛竿 vs 打字攒竿防摸鱼)
   - gold / classic (黄金鱼竿 / 经典鱼竿装备切换)
   - dex            (读取累计渔获图鉴、鱼肉零食背包与水族箱统计)
2. 四款纯 3D 爱湫主题装扮一键热切换:
   - std / 3d   -> aiqiu-3d          (🤖 爱湫 · 元气标准)
   - angler     -> aiqiu-angler-3d   (🎣 爱湫 · 海钓达人)
   - explorer   -> aiqiu-explorer-3d (🚀 爱湫 · 星际探索)
   - champion   -> aiqiu-champion-3d (👑 爱湫 · 金冠大师)
3. 多样化桌宠互动剧本:
   - dance      (SuperMimic 机械节拍律动 + 托腮定格)
   - patrol     (实验室多传感器巡检连招)
   - cheer      (实验突破/大鱼满载欢呼庆祝连招)
   - fortune    (每日科研 & 垂钓幸运签)
   - pomodoro   (纯无声番茄专注伴学计时)
"""

from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Any, Dict, Tuple

from ..theme import AIQIU_3D_VARIANTS, SILENT_ECO_DEFAULTS
from .mcp_client import check_health, mcp_call, set_companion, trigger
from .packager import CONFIG_DIR, atomic_write_text, preset_silent_settings
from .service import restart_service

FISHING_FILE = CONFIG_DIR / "fishing.json"
AQUARIUM_FILE = CONFIG_DIR / "aquarium.json"

SCENE_LABELS: Dict[str, str] = {
    "boat": "⛵ 出海帆船垂钓",
    "ice": "🌌 极光冰钓",
    "lotus": "🪷 荷塘垂钓",
}

FISH_SPECIES_ZH: Dict[str, str] = {
    "oarfish": "皇带鱼",
    "narwhal": "独角鲸",
    "manta": "鬼蝠魟",
    "arowana": "金龙鱼",
    "angler": "琵琶灯笼鱼",
    "crown": "黄金皇冠",
    "diamond_crown": "钻石皇冠",
    "salmon": "三文鱼",
    "lobster": "大龙虾",
    "koi": "锦鲤",
    "octopus": "小章鱼",
    "turtle": "小海龟",
    "crab": "大闸蟹",
    "puffer": "河豚",
    "drumstick": "香喷鸡腿",
}

SKIN_ALIASES: Dict[str, str] = {
    "3d": "aiqiu-3d",
    "std": "aiqiu-3d",
    "standard": "aiqiu-3d",
    "aiqiu-3d": "aiqiu-3d",
    "angler": "aiqiu-angler-3d",
    "fish": "aiqiu-angler-3d",
    "fishing": "aiqiu-angler-3d",
    "aiqiu-angler": "aiqiu-angler-3d",
    "aiqiu-angler-3d": "aiqiu-angler-3d",
    "explorer": "aiqiu-explorer-3d",
    "space": "aiqiu-explorer-3d",
    "aiqiu-explorer": "aiqiu-explorer-3d",
    "aiqiu-explorer-3d": "aiqiu-explorer-3d",
    "champion": "aiqiu-champion-3d",
    "crown": "aiqiu-champion-3d",
    "king": "aiqiu-champion-3d",
    "aiqiu-champion": "aiqiu-champion-3d",
    "aiqiu-champion-3d": "aiqiu-champion-3d",
}

FORTUNE_POOL: Tuple[Tuple[str, str, str], ...] = (
    ("大吉 · 一竿金冠", "happy", "今日海钓与实验运势拉满！传说级黄金皇冠与收敛曲线都在向你招手 👑✨"),
    ("大吉 · 一次收敛", "happy", "梯度稳如泰山，Reward 一路飙升，今天适合大胆推进核心实验 🚀💚"),
    ("中吉 · 锦鲤附体", "curious", "传感器读数清澈透明，去极光冰面抛一竿说不定能遇上独角鲸 🎣🌌"),
    ("中吉 · 灵感迸发", "think", "困扰已久的小 Bug 即将迎刃而解，换个角度就有惊喜 💡🤖"),
    ("小吉 · 稳扎稳打", "pet", "系统帧率与功耗都处在甜点区，保持节奏就是最快的速度 ⚡"),
    ("上上签 · 满载而归", "happy", "水族箱今日宜添新成员，代码提交一次全绿通过 🎉🐟"),
)


def switch_3d_variant(alias: str) -> str:
    """毫秒级热切换四款 3D 爱湫主题装扮."""
    key = alias.strip().lower() or "3d"
    variant_id = SKIN_ALIASES.get(key)
    if not variant_id or variant_id not in AIQIU_3D_VARIANTS:
        valid = "std (元气标准) | angler (海钓达人) | explorer (星际探索) | champion (金冠大师)"
        raise ValueError(f"未知的 3D 装扮 '{alias}'，可选: {valid}")

    meta = AIQIU_3D_VARIANTS[variant_id]
    # 顺带尝试清理可能残留在内存中的旧 2D 角色
    try:
        mcp_call("delete_cat", {"id": "aiqiu-2d"})
    except Exception:
        pass

    mcp_call("update_settings", {"catBreed": variant_id, "renderMode": "3d", **SILENT_ECO_DEFAULTS})
    trigger("happy", f"已换装：{meta['emoji']} {meta['title']}", ttl_ms=3600)
    return variant_id


def get_fishing_summary() -> str:
    """读取本地 fishing.json 与 aquarium.json，生成爱湫垂钓图鉴与水族箱战报."""
    f_data: Dict[str, Any] = {}
    aq_data: Dict[str, Any] = {}
    if FISHING_FILE.is_file():
        try:
            f_data = json.loads(FISHING_FILE.read_text(encoding="utf-8"))
        except Exception:
            f_data = {}
    if AQUARIUM_FILE.is_file():
        try:
            aq_data = json.loads(AQUARIUM_FILE.read_text(encoding="utf-8"))
        except Exception:
            aq_data = {}

    scene = SCENE_LABELS.get(str(f_data.get("sceneId", "boat")), "⛵ 出海帆船垂钓")
    play_zh = "🤖 自动陪伴垂钓" if f_data.get("playMode", "companion") == "companion" else "🎮 手动控竿博弈"
    rule = "☕ 休闲无限抛竿" if f_data.get("ruleMode", "casual") == "casual" else "⌨️ 防摸鱼打字攒竿"
    caught = int(f_data.get("caughtCount", 0))
    casts = int(f_data.get("fishingCasts", 0))
    rod = "💎 钻石鱼竿" if f_data.get("useDiamondRod") else ("🥇 黄金鱼竿" if f_data.get("useGoldRod") else "🎣 经典鱼竿")

    dex = f_data.get("dexCounts") if isinstance(f_data.get("dexCounts"), dict) else {}
    highlights = []
    for sp_id, zh_name in FISH_SPECIES_ZH.items():
        cnt = int(dex.get(sp_id, 0) or 0)
        if cnt > 0:
            highlights.append(f"{zh_name}×{cnt}")
    top_dex = "、".join(highlights[:6]) if highlights else "暂无记录"

    tank_fish = aq_data.get("tankFish") if isinstance(aq_data.get("tankFish"), list) else []
    max_slots = int(aq_data.get("maxSlots", 36))
    aq_on = "开启" if aq_data.get("enabled", True) else "关闭"

    return (
        f"[爱湫垂钓战报] 场景: {scene} | 玩法: {play_zh} | 规则: {rule} | 装备: {rod}\n"
        f"  累计钓获: {caught} 次 (备用竿数: {casts}) | 水族箱({aq_on}): {len(tank_fish)}/{max_slots} 种珍稀鱼类\n"
        f"  代表渔获: {top_dex}"
    )


def configure_fishing(sub_arg: str, project_dir: Path) -> str:
    """
    配置爱湫 3D 出海垂钓玩法、规则与鱼竿装备 (auto / manual / casual / focus / gold / classic / dex):
    - 自动为爱湫换上 3D 编织渔夫草帽海钓装 (`aiqiu-angler-3d`)；
    - 修改玩法、规则或鱼竿配置时，无竞态递增 resetGen 同步至 KuroCat 3D 垂钓内核。
    """
    arg = (sub_arg or "").strip().lower()
    if arg in ("dex", "stats", "info", "aquarium"):
        summary = get_fishing_summary()
        if check_health():
            trigger("curious", "查看爱湫水族箱与渔获图鉴 🐟✨", ttl_ms=3500)
        return summary

    target_play: str | None = None
    target_rule: str | None = None
    target_rod: str | None = None
    if arg in ("auto", "companion"):
        target_play = "companion"
    elif arg == "manual":
        target_play = "manual"
    elif arg in ("casual", "focus"):
        target_rule = arg
    elif arg in ("gold", "classic", "diamond"):
        target_rod = arg
    elif arg not in ("", "start", "ready", "boat", "sea", "sail"):
        raise ValueError("用法: aiqiu fish [start|auto|manual|casual|focus|gold|classic|dex]")

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    f_data: Dict[str, Any] = {}
    if FISHING_FILE.is_file():
        try:
            loaded = json.loads(FISHING_FILE.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                f_data = loaded
        except Exception:
            f_data = {}

    cur_play = str(f_data.get("playMode", "companion"))
    cur_rule = str(f_data.get("ruleMode", "casual"))
    next_play = target_play or cur_play
    next_rule = target_rule or cur_rule

    rod_changed = False
    if target_rod == "gold" and (f_data.get("goldRodUnlocked") or (f_data.get("dexCounts") or {}).get("crown", 0) > 0):
        rod_changed = not bool(f_data.get("useGoldRod")) or bool(f_data.get("useDiamondRod"))
        f_data["useGoldRod"] = True
        f_data["useDiamondRod"] = False
    elif target_rod == "diamond" and (f_data.get("diamondRodUnlocked") or (f_data.get("dexCounts") or {}).get("diamond_crown", 0) > 0):
        rod_changed = not bool(f_data.get("useDiamondRod"))
        f_data["useDiamondRod"] = True
        f_data["useGoldRod"] = False
    elif target_rod == "classic":
        rod_changed = bool(f_data.get("useGoldRod")) or bool(f_data.get("useDiamondRod"))
        f_data["useGoldRod"] = False
        f_data["useDiamondRod"] = False

    need_reload = (
        (target_play is not None and next_play != cur_play)
        or (target_rule is not None and next_rule != cur_rule)
        or rod_changed
    )

    if need_reload or not check_health():
        from .service import stop_service

        stop_service()
        f_data["sceneId"] = "boat"
        f_data["playMode"] = next_play
        f_data["ruleMode"] = next_rule
        f_data["typingCountEnabled"] = next_rule == "focus"
        f_data["resetGen"] = int(f_data.get("resetGen", 0) or 0) + 1
        atomic_write_text(FISHING_FILE, json.dumps(f_data, ensure_ascii=False, indent=2) + "\n")

        if AQUARIUM_FILE.is_file():
            try:
                aq = json.loads(AQUARIUM_FILE.read_text(encoding="utf-8"))
                if isinstance(aq, dict) and not aq.get("enabled", True):
                    aq["enabled"] = True
                    atomic_write_text(AQUARIUM_FILE, json.dumps(aq, ensure_ascii=False, indent=2) + "\n")
            except Exception:
                pass

        preset_silent_settings(preferred_breed="aiqiu-angler-3d")
        restart_service(project_dir=project_dir, preferred_breed="aiqiu-angler-3d")
        time.sleep(0.6)

    switch_3d_variant("aiqiu-angler-3d")
    play_label = "自动陪伴抛收竿" if next_play == "companion" else "手动控竿博弈"
    trigger("happy", f"草帽戴好啦！已就绪⛵出海帆船垂钓（{play_label}），右键我点『开始钓鱼』出发吧 🎣", ttl_ms=5200)
    return get_fishing_summary()


def run_dance_routine() -> None:
    """SuperMimic 机械臂节拍律动 + 招牌托腮定格连招."""
    trigger("curious", "SuperMimic 机械律动准备 ⚡", ttl_ms=2000)
    time.sleep(0.8)
    set_companion("working", "左右机械臂节拍律动中 🤖", auto_type=True, ttl_ms=2400)
    time.sleep(1.7)
    set_companion("thinking", "招牌托腮 Pose 定格 ✨", auto_type=False, ttl_ms=2000)
    time.sleep(1.4)
    trigger("boop")
    set_companion("done", "爱湫律动完成 💚", ttl_ms=3800)


def run_patrol_routine() -> None:
    """实验室多传感器状态巡检连招."""
    trigger("curious", "激光雷达与双目视觉自检中 👀", ttl_ms=2200)
    time.sleep(1.1)
    set_companion("working", "正在同步 IMU 与关节温度遥测… 📡", auto_type=True, ttl_ms=2400)
    time.sleep(1.6)
    set_companion("done", "全系统健康度 100%，随时待命 ✅", auto_type=False, ttl_ms=4200)


def run_cheer_routine(custom_msg: str = "") -> None:
    """大鱼入篓 / 实验收敛欢呼庆祝连招."""
    trigger("happy", custom_msg or "太棒啦！大满贯达成 🎉✨", ttl_ms=2600)
    time.sleep(1.0)
    trigger("boop")
    set_companion("done", custom_msg or "爱湫为你骄傲鼓掌 🤖💚", auto_type=False, ttl_ms=4200)


def run_fortune_draw() -> str:
    """抽取爱湫每日科研与海钓幸运签."""
    title, act, desc = random.choice(FORTUNE_POOL)
    if act == "think":
        set_companion("thinking", f"【{title}】{desc}", auto_type=False, ttl_ms=6500)
    else:
        trigger(act, f"【{title}】{desc}", ttl_ms=6500)
    return f"🔮 {title} —— {desc}"


def run_pomodoro_focus(minutes_str: str = "") -> str:
    """启动纯无声番茄专注伴学状态 (后台由 KuroCat TTL 自动接管，零额外守护进程开销!)."""
    try:
        mins = max(1, min(120, int(minutes_str.strip()))) if minutes_str.strip() else 25
    except ValueError:
        mins = 25
    ttl_ms = mins * 60 * 1000
    set_companion("working", f"🍅 爱湫陪你专注 {mins} 分钟（加油！）", auto_type=False, ttl_ms=ttl_ms)
    return f"[AiQiu] 已开启 {mins} 分钟纯无声番茄专注陪伴（可执行 `aiqiu done` 提前完成庆祝）。"
