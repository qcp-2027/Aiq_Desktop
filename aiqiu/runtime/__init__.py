"""爱湫 (AiQiu) 运行时调度、原子打包、MCP 通信与免 sudo 升级模块."""

from .mcp_client import HEALTH_URL, MCP_URL, McpOfflineError, check_health, mcp_call, set_companion, trigger
from .packager import CONFIG_DIR, DROPIN_DIR, SETTINGS_FILE, atomic_write_text, preset_silent_settings, stage_packages_in_memory
from .service import detect_ecore_l2_cluster, restart_service, stop_service, write_runtime_configs
from .upgrader import upgrade_kurocat_binary

__all__ = [
    "CONFIG_DIR",
    "DROPIN_DIR",
    "HEALTH_URL",
    "MCP_URL",
    "McpOfflineError",
    "SETTINGS_FILE",
    "atomic_write_text",
    "check_health",
    "detect_ecore_l2_cluster",
    "mcp_call",
    "preset_silent_settings",
    "restart_service",
    "set_companion",
    "stage_packages_in_memory",
    "stop_service",
    "trigger",
    "upgrade_kurocat_binary",
    "write_runtime_configs",
]
