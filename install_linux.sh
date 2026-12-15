#!/usr/bin/env bash
# 爱湫 (AiQiu) × KuroCat Linux 免 sudo 一键安装 / 升级与桌宠部署脚本
# - 自动拉取最新 KuroCat Linux (.deb) 官方发行包并校验 SHA-256
# - 免 root 部署至 ~/.local/lib/kurocat/ 与标准 XDG 桌面图标/菜单
# - 自动注入 NVIDIA + WebKitGTK 2.50+ 透明渲染防崩溃环境变量 (WEBKIT_DISABLE_DMABUF_RENDERER=1)
# - 自动编译并热加载「爱湫 · 3D机甲」与「爱湫 · 2D灵动」双模式桌宠

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ARCH="$(uname -m)"
case "${ARCH}" in
  x86_64|amd64) ARCH_TAG="amd64" ;;
  aarch64|arm64) ARCH_TAG="arm64" ;;
  *)
    echo "[AiQiu-Install] Unsupported Linux architecture: ${ARCH}" >&2
    exit 1
    ;;
esac

PYTHON_BIN="python3"
if ! "${PYTHON_BIN}" -c "import numpy, PIL" >/dev/null 2>&1; then
  if [ -x /usr/bin/python3 ] && /usr/bin/python3 -c "import numpy, PIL" >/dev/null 2>&1; then
    PYTHON_BIN="/usr/bin/python3"
  else
    echo "[AiQiu-Install] ERROR: Python3 with numpy and Pillow (PIL) is required." >&2
    exit 1
  fi
fi

echo "[AiQiu-Install] Fetching latest KuroCat release metadata (ARCH=${ARCH_TAG})..."
LATEST_JSON="$(curl -fsSL --connect-timeout 10 -A "KuroCat-Installer/1.1" "https://kurocat.org/releases/latest.json" \
  || curl -fsSL --connect-timeout 10 -A "KuroCat-Installer/1.1" "https://api.github.com/repos/qianyiai/KuroCat/releases/latest")"

RESOLVED="$(printf '%s' "${LATEST_JSON}" | "${PYTHON_BIN}" -c "
import json, re, sys
d = json.load(sys.stdin)
pat = re.compile(r'linux-${ARCH_TAG}\.deb$')
for a in d.get('assets', []):
    if pat.search(a.get('name', '')):
        sha = (a.get('digest') or '').replace('sha256:', '').strip()
        print(d.get('tag_name', ''), a['name'], a['browser_download_url'], sha, sep='\t')
        sys.exit(0)
sys.exit(1)
")"

IFS=$'\t' read -r TAG ASSET_NAME DL_URL EXPECTED_SHA <<< "${RESOLVED}"
TMP_WORKDIR="$(mktemp -d /tmp/aiqiu_kurocat_install.XXXXXX)"
trap 'rm -rf "${TMP_WORKDIR}"' EXIT

DEB_PATH="${TMP_WORKDIR}/${ASSET_NAME}"
echo "[AiQiu-Install] Downloading ${TAG} (${ASSET_NAME})..."
curl -fSL --retry 2 -A "KuroCat-Installer/1.1" -o "${DEB_PATH}" "${DL_URL}"

if [ -n "${EXPECTED_SHA}" ]; then
  echo "${EXPECTED_SHA}  ${DEB_PATH}" | sha256sum -c -
fi

EXTRACT_DIR="${TMP_WORKDIR}/extracted"
dpkg-deb -x "${DEB_PATH}" "${EXTRACT_DIR}"

if ldd "${EXTRACT_DIR}/usr/bin/KuroCat" | grep -q "not found"; then
  echo "[AiQiu-Install] Missing system runtime dependencies:" >&2
  ldd "${EXTRACT_DIR}/usr/bin/KuroCat" | grep "not found" >&2
  echo "Install dependencies first: sudo apt install libwebkit2gtk-4.1-0 libgtk-3-0 libayatana-appindicator3-1" >&2
  exit 1
fi

systemctl --user stop kurocat.service >/dev/null 2>&1 || true
pkill -TERM -x KuroCat >/dev/null 2>&1 || true
sleep 0.5

mkdir -p "${HOME}/.local/lib/kurocat" \
         "${HOME}/.local/bin" \
         "${HOME}/.local/share/applications" \
         "${HOME}/.local/share/icons/hicolor" \
         "${HOME}/.config/autostart" \
         "${HOME}/.config/systemd/user"

install -m 755 "${EXTRACT_DIR}/usr/bin/KuroCat" "${HOME}/.local/lib/kurocat/KuroCat"
cp -r "${EXTRACT_DIR}/usr/share/icons/hicolor/"* "${HOME}/.local/share/icons/hicolor/"

cat > "${HOME}/.local/bin/KuroCat" << 'EOF'
#!/usr/bin/env bash
# Auto-import graphical session env when launched from systemd --user
if [ -z "${DISPLAY:-}" ] || [ -z "${XAUTHORITY:-}" ]; then
  eval "$(systemctl --user show-environment 2>/dev/null | grep -E '^(DISPLAY|XAUTHORITY|WAYLAND_DISPLAY|DBUS_SESSION_BUS_ADDRESS)=' || true)"
  export DISPLAY="${DISPLAY:-:0}"
fi

# Prevent WebKitGTK 2.50+ DMABUF divide-by-zero crash on NVIDIA EGL drivers
export WEBKIT_DISABLE_DMABUF_RENDERER="${WEBKIT_DISABLE_DMABUF_RENDERER:-1}"

# Converge WebKit Skia / JSC / glibc memory & thread pools on high-core workstations
export WEBKIT_SKIA_CPU_PAINTING_THREADS="${WEBKIT_SKIA_CPU_PAINTING_THREADS:-2}"
export WEBKIT_SKIA_GPU_PAINTING_THREADS="${WEBKIT_SKIA_GPU_PAINTING_THREADS:-1}"
export WEBKIT_SKIA_MSAA_SAMPLE_COUNT="${WEBKIT_SKIA_MSAA_SAMPLE_COUNT:-0}"
export JSC_numberOfGCMarkers="${JSC_numberOfGCMarkers:-2}"
export MALLOC_ARENA_MAX="${MALLOC_ARENA_MAX:-2}"
export GST_REGISTRY_UPDATE="no"

exec "${HOME}/.local/lib/kurocat/KuroCat" "$@"
EOF
chmod 755 "${HOME}/.local/bin/KuroCat"
ln -sf "${HOME}/.local/bin/KuroCat" "${HOME}/.local/bin/kurocat"

# Auto-detect Intel Hybrid Efficiency E-cores (e.g. CPU 16-31 on i9-14900K) to keep P-cores 100% free
ECORE_AFFINITY="$("${PYTHON_BIN}" -c '
import subprocess
try:
    out = subprocess.check_output(["lscpu", "-e=CPU,MAXMHZ"], text=True).strip().splitlines()[1:]
    rows = []
    for line in out:
        p = line.split()
        if len(p) >= 2:
            rows.append((int(p[0]), float(p[1])))
    if rows:
        max_mhz = max(m for _, m in rows)
        ecores = [str(c) for c, m in rows if m < max_mhz * 0.90]
        if len(ecores) >= 4:
            print(" ".join(ecores))
except Exception:
    pass
')"

AFFINITY_LINE=""
if [ -n "${ECORE_AFFINITY}" ]; then
  echo "[AiQiu-Install] Hybrid CPU detected — pinning desktop pet to Efficiency E-cores: ${ECORE_AFFINITY}"
  AFFINITY_LINE="CPUAffinity=${ECORE_AFFINITY}"
fi

cat > "${HOME}/.config/systemd/user/kurocat.service" << EOF
[Unit]
Description=KuroCat Desktop Pet (AiQiu Low-Overhead Edition)
After=graphical-session.target

[Service]
Type=simple
ExecStart=${HOME}/.local/bin/KuroCat
Nice=10
CPUWeight=20
CPUQuota=35%
IOSchedulingClass=idle
MemoryHigh=420M
MemoryMax=600M
${AFFINITY_LINE}
Restart=on-failure
RestartSec=2

[Install]
WantedBy=graphical-session.target
EOF

systemctl --user daemon-reload >/dev/null 2>&1 || true

cat > "${HOME}/.local/share/applications/KuroCat.desktop" << EOF
[Desktop Entry]
Categories=Utility;
Comment=Minimalist desktop companion (AiQiu Edition)
Exec=systemctl --user start kurocat.service
StartupWMClass=KuroCat
Icon=KuroCat
Name=KuroCat
Terminal=false
Type=Application
EOF

cat > "${HOME}/.config/autostart/kurocat.desktop" << EOF
[Desktop Entry]
Type=Application
Name=KuroCat
Comment=Minimalist desktop companion (AiQiu Edition)
Exec=systemctl --user start kurocat.service
Icon=KuroCat
Terminal=false
X-GNOME-Autostart-enabled=true
EOF

update-desktop-database "${HOME}/.local/share/applications" >/dev/null 2>&1 || true
gtk-update-icon-cache -f -t "${HOME}/.local/share/icons/hicolor" >/dev/null 2>&1 || true

chmod +x "${SCRIPT_DIR}/aiqiu_ctl.py"
ln -sf "${SCRIPT_DIR}/aiqiu_ctl.py" "${HOME}/.local/bin/aiqiu"

echo "[AiQiu-Install] Building and hot-loading AiQiu 3D & 2D desktop pet..."
"${PYTHON_BIN}" "${SCRIPT_DIR}/aiqiu_ctl.py" rebuild
echo "[AiQiu-Install] All done! Run 'aiqiu dance' or 'aiqiu --help' anytime."
