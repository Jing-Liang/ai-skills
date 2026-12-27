#!/usr/bin/env bash
# Convenient 1-line launcher for creator-publish-studio Phase 2 Publisher
set -euo pipefail
STUDIO_DIR="$(cd "$(dirname "$0")" && pwd)"
exec "$STUDIO_DIR/.venv/bin/python" "$STUDIO_DIR/publisher/publish_cli.py" "$@"
