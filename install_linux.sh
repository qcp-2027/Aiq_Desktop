#!/usr/bin/env bash
# 爱湫 (AiQiu) × KuroCat Linux 免 sudo 极简无声部署脚本
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "$(uname -m)" in
  x86_64|amd64) ARCH_TAG="amd64" ;;
  aarch64|arm64) ARCH_TAG="arm64" ;;
  *) echo "[AiQiu] Unsupported architecture: $(uname -m)" >&2; exit 1 ;;
esac

PYTHON_BIN="python3"
if ! "${PYTHON_BIN}" -c "import numpy, PIL" >/dev/null 2>&1; then
  if [ -x /usr/bin/python3 ] && /usr/bin/python3 -c "import numpy, PIL" >/dev/null 2>&1; then
    PYTHON_BIN="/usr/bin/python3"
  else
    echo "[AiQiu] ERROR: Python3 with numpy and Pillow is required." >&2
    exit 1
  fi
fi

LATEST_JSON="$(curl -fsSL --connect-timeout 10 -A "KuroCat-Installer/1.1" "https://kurocat.org/releases/latest.json" \
  || curl -fsSL --connect-timeout 10 -A "KuroCat-Installer/1.1" "https://api.github.com/repos/qianyiai/KuroCat/releases/latest")"

IFS=$'\t' read -r TAG ASSET_NAME DL_URL EXPECTED_SHA <<< "$(printf '%s' "${LATEST_JSON}" | "${PYTHON_BIN}" -c "
import json, re, sys
d = json.load(sys.stdin)
for a in d.get('assets', []):
    if re.search(r'linux-${ARCH_TAG}\.deb$', a.get('name', '')):
        sha = (a.get('digest') or '').replace('sha256:', '').strip()
        print(d.get('tag_name', ''), a['name'], a['browser_download_url'], sha, sep='\t')
        sys.exit(0)
sys.exit(1)
")"

TMP_DIR="$(mktemp -d /tmp/aiqiu_install.XXXXXX)"
trap 'rm -rf "${TMP_DIR}"' EXIT

DEB_PATH="${TMP_DIR}/${ASSET_NAME}"
echo "[AiQiu] Downloading ${TAG} (${ASSET_NAME})..."
curl -fSL --retry 2 -A "KuroCat-Installer/1.1" -o "${DEB_PATH}" "${DL_URL}"
[ -n "${EXPECTED_SHA}" ] && echo "${EXPECTED_SHA}  ${DEB_PATH}" | sha256sum -c -

dpkg-deb -x "${DEB_PATH}" "${TMP_DIR}/pkg"
if ldd "${TMP_DIR}/pkg/usr/bin/KuroCat" | grep -q "not found"; then
  echo "[AiQiu] Missing dependencies. Run: sudo apt install libwebkit2gtk-4.1-0 libgtk-3-0 libayatana-appindicator3-1" >&2
  exit 1
fi

systemctl --user stop kurocat.service >/dev/null 2>&1 || true
pkill -TERM -x KuroCat >/dev/null 2>&1 || true

mkdir -p "${HOME}/.local/lib/kurocat" "${HOME}/.local/bin" \
         "${HOME}/.local/share/applications" "${HOME}/.local/share/icons/hicolor" \
         "${HOME}/.config/autostart" "${HOME}/.config/systemd/user"

install -m 755 "${TMP_DIR}/pkg/usr/bin/KuroCat" "${HOME}/.local/lib/kurocat/KuroCat"
cp -r "${TMP_DIR}/pkg/usr/share/icons/hicolor/"* "${HOME}/.local/share/icons/hicolor/"

cat > "${HOME}/.local/bin/KuroCat" << 'EOF'
#!/usr/bin/env bash
if [ -z "${DISPLAY:-}" ] || [ -z "${XAUTHORITY:-}" ]; then
  eval "$(systemctl --user show-environment 2>/dev/null | grep -E '^(DISPLAY|XAUTHORITY|WAYLAND_DISPLAY|DBUS_SESSION_BUS_ADDRESS)=' || true)"
  export DISPLAY="${DISPLAY:-:0}"
fi
export WEBKIT_DISABLE_DMABUF_RENDERER="${WEBKIT_DISABLE_DMABUF_RENDERER:-1}"
export WEBKIT_SKIA_CPU_PAINTING_THREADS="${WEBKIT_SKIA_CPU_PAINTING_THREADS:-2}"
export WEBKIT_SKIA_GPU_PAINTING_THREADS="${WEBKIT_SKIA_GPU_PAINTING_THREADS:-1}"
export WEBKIT_SKIA_MSAA_SAMPLE_COUNT="${WEBKIT_SKIA_MSAA_SAMPLE_COUNT:-0}"
export JSC_numberOfGCMarkers="${JSC_numberOfGCMarkers:-2}"
export MALLOC_ARENA_MAX="${MALLOC_ARENA_MAX:-2}"
exec "${HOME}/.local/lib/kurocat/KuroCat" "$@"
EOF
chmod 755 "${HOME}/.local/bin/KuroCat"
ln -sf "${HOME}/.local/bin/KuroCat" "${HOME}/.local/bin/kurocat"

ECORE_AFFINITY="$("${PYTHON_BIN}" -c '
import subprocess
try:
    rows = [(int(p[0]), float(p[1])) for l in subprocess.check_output(["lscpu", "-e=CPU,MAXMHZ"], text=True).splitlines()[1:] if len(p := l.split()) >= 2]
    mx = max((m for _, m in rows), default=0)
    ec = [str(c) for c, m in rows if m < mx * 0.90]
    if len(ec) >= 4: print("CPUAffinity=" + " ".join(ec))
except Exception:
    pass
')"

cat > "${HOME}/.config/systemd/user/kurocat.service" << EOF
[Unit]
Description=KuroCat Desktop Pet (AiQiu Silent Edition)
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
${ECORE_AFFINITY}
Restart=on-failure
RestartSec=2

[Install]
WantedBy=graphical-session.target
EOF
systemctl --user daemon-reload >/dev/null 2>&1 || true

DESKTOP_ENTRY="[Desktop Entry]
Type=Application
Name=KuroCat
Comment=AiQiu Desktop Pet
Exec=systemctl --user start kurocat.service
StartupWMClass=KuroCat
Icon=KuroCat
Categories=Utility;
Terminal=false
X-GNOME-Autostart-enabled=true"

printf '%s\n' "${DESKTOP_ENTRY}" > "${HOME}/.local/share/applications/KuroCat.desktop"
printf '%s\n' "${DESKTOP_ENTRY}" > "${HOME}/.config/autostart/kurocat.desktop"
update-desktop-database "${HOME}/.local/share/applications" >/dev/null 2>&1 || true
gtk-update-icon-cache -f -t "${HOME}/.local/share/icons/hicolor" >/dev/null 2>&1 || true

chmod +x "${SCRIPT_DIR}/aiqiu_ctl.py"
ln -sf "${SCRIPT_DIR}/aiqiu_ctl.py" "${HOME}/.local/bin/aiqiu"
"${PYTHON_BIN}" -B "${SCRIPT_DIR}/aiqiu_ctl.py" rebuild
