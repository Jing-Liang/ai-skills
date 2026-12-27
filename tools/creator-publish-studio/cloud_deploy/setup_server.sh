#!/usr/bin/env bash
# ==============================================================================
# Creator Publish Studio · 24/7 Linux Cloud Server One-Click Bootstrap
# Supports: Ubuntu 22.04/24.04, Debian 12, Alibaba Cloud Linux 3, CentOS/Rocky 9
# Safe & Idempotent: installs into /opt/publish-studio without touching other sites.
# ==============================================================================
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/publish-studio}"
PUBLIC_URL="${PUBLIC_URL:-}"
STUDIO_PORT="${STUDIO_PORT:-8765}"
MOBILE_PIN="${MOBILE_PIN:-}"

echo "=== [1/6] Checking Swap (protects 2GB RAM servers when running Chromium) ==="
TOTAL_RAM_MB=$(free -m | awk '/^Mem:/ {print $2}')
TOTAL_SWAP_MB=$(free -m | awk '/^Swap:/ {print $2}')
if [ "${TOTAL_RAM_MB:-0}" -lt 3500 ] && [ "${TOTAL_SWAP_MB:-0}" -lt 1024 ]; then
  if [ ! -f /swapfile ]; then
    echo "Creating 2GB /swapfile..."
    fallocate -l 2G /swapfile 2>/dev/null || dd if=/dev/zero of=/swapfile bs=1M count=2048
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  fi
else
  echo "Memory/Swap already sufficient (RAM=${TOTAL_RAM_MB}MB, Swap=${TOTAL_SWAP_MB}MB)."
fi

echo "=== [2/6] Installing Python 3, Chinese CJK fonts & base packages ==="
if command -v apt-get >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -y
  apt-get install -y python3 python3-venv python3-pip curl fonts-noto-cjk nginx
elif command -v dnf >/dev/null 2>&1; then
  dnf install -y python3 python3-pip curl nginx google-noto-sans-cjk-sc-fonts || dnf install -y python3 python3-pip curl nginx
elif command -v yum >/dev/null 2>&1; then
  yum install -y python3 python3-pip curl nginx
fi

echo "=== [3/6] Setting up Python venv + Playwright Chromium ==="
mkdir -p "${APP_DIR}"
if [ ! -x "${APP_DIR}/.venv/bin/python" ]; then
  python3 -m venv "${APP_DIR}/.venv"
fi
"${APP_DIR}/.venv/bin/pip" install --upgrade pip -q
"${APP_DIR}/.venv/bin/pip" install playwright pillow -q
"${APP_DIR}/.venv/bin/playwright" install chromium
"${APP_DIR}/.venv/bin/playwright" install-deps chromium || true

echo "=== [4/6] Initializing SQLite database & optional PIN update ==="
"${APP_DIR}/.venv/bin/python" - <<PY
import sys
sys.path.insert(0, "${APP_DIR}/ops_center")
from db import init_db, get_settings, update_settings
init_db()
pin = "${MOBILE_PIN}".strip()
if pin:
    update_settings({"mobile_pin": pin})
    print("Updated cloud mobile PIN.")
s = get_settings()
if s.get("mobile_pin") == "2026":
    print("⚠️  提醒：当前仍在使用默认口令 2026，建议尽快在网页设置里改成 6~8 位自定义口令！")
PY

echo "=== [5/6] Installing 24/7 systemd Web Service & Daytime Auto-Sync Timer ==="
cat >/etc/systemd/system/publish-studio.service <<EOF
[Unit]
Description=Creator Publish Studio Web Console (24/7 Cloud)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=${APP_DIR}
Environment=PYTHONUNBUFFERED=1
Environment=STUDIO_HOST=0.0.0.0
Environment=STUDIO_PORT=${STUDIO_PORT}
Environment=STUDIO_REQUIRE_AUTH=1
Environment=STUDIO_HEADLESS=1
Environment=STUDIO_PUBLIC_URL=${PUBLIC_URL}
Environment=STUDIO_CHROME_PROFILE=${APP_DIR}/.chrome-profile
ExecStart=${APP_DIR}/.venv/bin/python ${APP_DIR}/studio_app/server.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

cat >/etc/systemd/system/publish-studio-sync.service <<EOF
[Unit]
Description=Creator Publish Studio Low-Frequency Read-Only Creator Sync
After=network-online.target publish-studio.service

[Service]
Type=oneshot
WorkingDirectory=${APP_DIR}
Environment=PYTHONUNBUFFERED=1
Environment=STUDIO_HEADLESS=1
Environment=STUDIO_PUBLIC_URL=${PUBLIC_URL}
Environment=STUDIO_CHROME_PROFILE=${APP_DIR}/.chrome-profile
ExecStart=${APP_DIR}/.venv/bin/python ${APP_DIR}/ops_center/sync_cli.py --notify --quiet-login
EOF

cat >/etc/systemd/system/publish-studio-sync.timer <<EOF
[Unit]
Description=Run Publish Studio Creator Sync 5x daily (low-frequency human cadence)

[Timer]
OnCalendar=*-*-* 08:30:00
OnCalendar=*-*-* 12:30:00
OnCalendar=*-*-* 16:30:00
OnCalendar=*-*-* 20:30:00
OnCalendar=*-*-* 23:30:00
RandomizedDelaySec=180
Persistent=true

[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable --now publish-studio.service
systemctl enable --now publish-studio-sync.timer

echo "=== [6/6] Verifying health ==="
sleep 2
curl -sf "http://127.0.0.1:${STUDIO_PORT}/api/health" && echo ""
systemctl status publish-studio.service --no-pager | head -n 12
echo ""
echo "✅ Publish Studio 云端部署完成！"
echo "   定时任务状态：systemctl list-timers publish-studio-sync.timer"
echo "   实时日志查看：journalctl -u publish-studio -f"
