#!/usr/bin/env bash
# 爱湫 (AiQiu) × KuroCat Linux 免 sudo 一键引导脚本 (统一委托至模块化 aiqiu.runtime)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

PYTHON_BIN="python3"
if ! "${PYTHON_BIN}" -c "import numpy, PIL" >/dev/null 2>&1; then
  if [ -x /usr/bin/python3 ] && /usr/bin/python3 -c "import numpy, PIL" >/dev/null 2>&1; then
    PYTHON_BIN="/usr/bin/python3"
  else
    echo "[AiQiu] ERROR: 需要安装带 numpy 与 Pillow 的 Python3 (例如: sudo apt install python3-numpy python3-pil)" >&2
    exit 1
  fi
fi

chmod +x "${SCRIPT_DIR}/aiqiu_ctl.py"
exec "${PYTHON_BIN}" -B "${SCRIPT_DIR}/aiqiu_ctl.py" bootstrap "$@"
