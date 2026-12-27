#!/usr/bin/env bash
# ==============================================================================
# One-Command Deploy from Mac to Your Alibaba Cloud / Tencent Cloud Linux Server
#
# Usage:
#   ./cloud_deploy/deploy_from_mac.sh root@<你的服务器IP> [https://studio.yourdomain.com] [你的6-8位PIN]
#
# What it syncs:
#   - studio_app/ (Web Console + PWA)
#   - ops_center/ (Collectors, Notifier, QR Re-Login, SQLite ops_data.db!)
#   - publisher/chrome_session.py (Cross-platform Chrome manager)
#   - projects/*/publish_bundle.json (Metadata only — skips large video/PNG files)
#   - cloud_deploy/setup_server.sh
# ==============================================================================
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "用法：$0 root@<你的服务器公网IP> [对外访问URL(可选)] [手机访问强口令PIN(可选)]"
  echo "示例（备案期间先用IP）：$0 root@1.2.3.4 http://1.2.3.4:8765 882026"
  echo "示例（备案后绑域名）：  $0 root@1.2.3.4 https://studio.yourdomain.com 882026"
  exit 1
fi

REMOTE="$1"
PUBLIC_URL="${2:-}"
MOBILE_PIN="${3:-}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
STUDIO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
REMOTE_DIR="/opt/publish-studio"

echo ">>> [1/3] 在服务器创建目录 ${REMOTE_DIR} ..."
ssh "${REMOTE}" "mkdir -p ${REMOTE_DIR}/studio_app ${REMOTE_DIR}/ops_center ${REMOTE_DIR}/publisher ${REMOTE_DIR}/cloud_deploy ${REMOTE_DIR}/projects"

echo ">>> [2/3] 增量上传程序代码与本地 SQLite 历史数据 ..."
rsync -avz --delete \
  --exclude 'studio.log' \
  --exclude '__pycache__' \
  --exclude '*.pyc' \
  "${STUDIO_ROOT}/studio_app/" "${REMOTE}:${REMOTE_DIR}/studio_app/"

rsync -avz \
  --exclude '__pycache__' \
  --exclude '*.pyc' \
  --exclude 'qr_live' \
  --exclude 'auto_sync.log' \
  "${STUDIO_ROOT}/ops_center/" "${REMOTE}:${REMOTE_DIR}/ops_center/"

rsync -avz \
  "${STUDIO_ROOT}/publisher/chrome_session.py" "${REMOTE}:${REMOTE_DIR}/publisher/"

rsync -avz \
  "${STUDIO_ROOT}/cloud_deploy/" "${REMOTE}:${REMOTE_DIR}/cloud_deploy/"

# Sync lightweight project JSONs only (skip giant video/cover exports to keep VPS disk tidy)
rsync -avz --include '*/' --include 'publish_bundle.json' --exclude '*' \
  "${STUDIO_ROOT}/projects/" "${REMOTE}:${REMOTE_DIR}/projects/"

echo ">>> [3/3] 在服务器上执行环境初始化与 24h 服务启动 ..."
ssh "${REMOTE}" "chmod +x ${REMOTE_DIR}/cloud_deploy/setup_server.sh && APP_DIR='${REMOTE_DIR}' PUBLIC_URL='${PUBLIC_URL}' MOBILE_PIN='${MOBILE_PIN}' bash ${REMOTE_DIR}/cloud_deploy/setup_server.sh"

echo ""
echo "🎉 云端同步与启动全部完成！"
if [ -n "${PUBLIC_URL}" ]; then
  echo "   手机访问地址：${PUBLIC_URL}"
fi
echo "   ⚠️ 如需通过公网 IP 直接访问 8765 端口，请确认已在阿里云安全组放行 TCP 8765（备案后切到 Nginx 443 可关闭 8765）。"
