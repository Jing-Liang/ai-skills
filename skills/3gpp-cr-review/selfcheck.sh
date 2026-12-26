#!/usr/bin/env sh
# 拿到包先跑这个。它只做一件事：告诉你这个包现在能不能用。
# 可选参数：--install（缺依赖时自动装）、--fast（跳过三套自检）、--json <路径>
set -u
cd "$(dirname "$0")" || exit 1
PYTHONPATH="$(pwd)/scripts"
PYTHONIOENCODING=utf-8
PYTHONUTF8=1
export PYTHONPATH PYTHONIOENCODING PYTHONUTF8
if ! command -v python3 >/dev/null 2>&1 && ! command -v python >/dev/null 2>&1; then
  echo "没找到 python3/python。装 Python 3.9 或更新版本后重试。"
  exit 1
fi
if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi
"$PY" -m selfcheck "$@"
