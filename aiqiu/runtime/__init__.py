"""爱湫 (AiQiu) 纯 3D 运行时调度、原子打包、多场景垂钓、MCP 通信与免 sudo 升级模块."""

from .activities import (
    SCENE_LABELS,
    SKIN_ALIASES,
    configure_fishing,
    get_fishing_summary,
    run_cheer_routine,
    run_dance_routine,
    run_fortune_draw,
    run_patrol_routine,
    run_pomodoro_focus,
    switch_3d_variant,
)
from .mcp_client import HEALTH_URL, MCP_URL, McpOfflineError, check_health, mcp_call, set_companion, trigger
from .packager import (
    CONFIG_DIR,
    DROPIN_DIR,
    SETTINGS_FILE,
    atomic_write_text,
    preset_silent_settings,
    purge_legacy_2d_skin,
    stage_packages_in_memory,
)
from .service import detect_ecore_l2_cluster, restart_service, stop_service, write_runtime_configs
from .upgrader import upgrade_kurocat_binary

__all__ = [
    "CONFIG_DIR",
    "DROPIN_DIR",
    "HEALTH_URL",
    "MCP_URL",
    "McpOfflineError",
    "SCENE_LABELS",
    "SETTINGS_FILE",
    "SKIN_ALIASES",
    "atomic_write_text",
    "check_health",
    "configure_fishing",
    "detect_ecore_l2_cluster",
    "get_fishing_summary",
    "mcp_call",
    "preset_silent_settings",
    "purge_legacy_2d_skin",
    "restart_service",
    "run_cheer_routine",
    "run_dance_routine",
    "run_fortune_draw",
    "run_patrol_routine",
    "run_pomodoro_focus",
    "set_companion",
    "stage_packages_in_memory",
    "stop_service",
    "switch_3d_variant",
    "trigger",
    "upgrade_kurocat_binary",
    "write_runtime_configs",
]
