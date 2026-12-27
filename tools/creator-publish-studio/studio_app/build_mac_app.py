#!/usr/bin/env python3
"""
Creates a native macOS double-click app bundle `Publish Studio.app` (with a crisp
custom blue-white icon) + a fallback `打开可视化平台.command` inside Studio root.
"""
from __future__ import annotations
import os
import shutil
import stat
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
STUDIO_ROOT = HERE.parent
APP_DIR = STUDIO_ROOT / "Publish Studio.app"


def make_icns(out_icns: Path) -> None:
    iconset = HERE / "_AppIcon.iconset"
    if iconset.exists():
        shutil.rmtree(iconset)
    iconset.mkdir(parents=True)

    # Render crisp 1024x1024 rounded squircle blue-white studio icon
    size = 1024
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Gradient cobalt blue rounded square
    pad = 84
    rad = 210
    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([pad, pad, size - pad, size - pad], radius=rad, fill=255)

    grad = Image.new("RGBA", (size, size))
    gd = ImageDraw.Draw(grad)
    for y in range(size):
        t = y / (size - 1)
        r = int(28 * (1 - t) + 8 * t)
        g = int(124 * (1 - t) + 58 * t)
        b = int(255 * (1 - t) + 196 * t)
        gd.line([(0, y), (size, y)], fill=(r, g, b, 255))
    img.paste(grad, (0, 0), mask)

    # Subtle inner border highlight
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([pad + 4, pad + 4, size - pad - 4, size - pad - 4], radius=rad - 4, outline=(190, 224, 255, 110), width=10)

    # Clean geometric play + send paper-plane / broadcast mark in crisp white
    # Stylized broadcast / launch arrow
    pts = [
        (310, 315),
        (765, 512),
        (310, 709),
        (415, 512),
    ]
    d.polygon(pts, fill=(255, 255, 255, 255))
    # Accent subtle inner blue slice
    d.line([(415, 512), (710, 512)], fill=(20, 100, 238, 255), width=20)

    # Small corner signal dot
    d.ellipse([660, 240, 736, 316], fill=(120, 214, 255, 240))

    sizes = [16, 32, 64, 128, 256, 512]
    for s in sizes:
        img.resize((s, s), Image.Resampling.LANCZOS).save(iconset / f"icon_{s}x{s}.png")
        s2 = s * 2
        img.resize((s2, s2), Image.Resampling.LANCZOS).save(iconset / f"icon_{s}x{s}@2x.png")

    subprocess.check_call(["iconutil", "-c", "icns", str(iconset), "-o", str(out_icns)])
    shutil.rmtree(iconset)


def main() -> None:
    # Update in-place (avoid deleting APP_DIR so any macOS Dock icon stays linked!)
    macos_dir = APP_DIR / "Contents" / "MacOS"
    res_dir = APP_DIR / "Contents" / "Resources"
    macos_dir.mkdir(parents=True, exist_ok=True)
    res_dir.mkdir(parents=True, exist_ok=True)

    make_icns(res_dir / "AppIcon.icns")

    info_plist = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>
  <string>Publish Studio</string>
  <key>CFBundleDisplayName</key>
  <string>Publish Studio</string>
  <key>CFBundleIdentifier</key>
  <string>com.creator.publishstudio</string>
  <key>CFBundleVersion</key>
  <string>1.0.0</string>
  <key>CFBundleShortVersionString</key>
  <string>1.0</string>
  <key>CFBundleExecutable</key>
  <string>launch</string>
  <key>CFBundleIconFile</key>
  <string>AppIcon</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>LSMinimumSystemVersion</key>
  <string>12.0</string>
</dict>
</plist>
"""
    (APP_DIR / "Contents" / "Info.plist").write_text(info_plist, encoding="utf-8")

    launch_sh = f"""#!/bin/bash
STUDIO_ROOT="{STUDIO_ROOT}"
PORT=8765
UI_PORT=9227
UI_PROFILE="$HOME/.creator-publish-ui-profile"
URL="http://127.0.0.1:${{PORT}}"
PY="${{STUDIO_ROOT}}/.venv/bin/python"
[ ! -x "$PY" ] && PY="$(command -v python3)"
CHROME_BIN="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# 1. Ensure local Publish Studio server is running
if ! curl -sf "${{URL}}/api/health" >/dev/null 2>&1; then
  nohup "$PY" "${{STUDIO_ROOT}}/studio_app/server.py" >"${{STUDIO_ROOT}}/studio_app/studio.log" 2>&1 </dev/null &
  for _ in $(seq 1 30); do
    if curl -sf "${{URL}}/api/health" >/dev/null 2>&1; then
      break
    fi
    sleep 0.15
  done
fi

# 2. Single-window native App Mode: if Publish Studio window is already open,
#    just bring that exact window to the front (NEVER spawn duplicate browser tabs!)
if [ -x "$CHROME_BIN" ]; then
  HAS_UI_PAGE=$(curl -sf "http://127.0.0.1:${{UI_PORT}}/json/list" 2>/dev/null | "$PY" -c '
import json, sys
try:
    t = json.load(sys.stdin)
    print("YES" if any(x.get("type") == "page" for x in t) else "NO")
except Exception:
    print("NO")
' 2>/dev/null)

  if [ "$HAS_UI_PAGE" = "YES" ]; then
    UI_PID=$(pgrep -f -- "--remote-debugging-port=${{UI_PORT}}" | head -n 1)
    if [ -n "$UI_PID" ]; then
      osascript -l JavaScript -e "ObjC.import('AppKit'); var app = $.NSRunningApplication.runningApplicationWithProcessIdentifier(${{UI_PID}}); if (app) {{ app.unhide; app.activateWithOptions(3); }}" >/dev/null 2>&1
      exit 0
    fi
  fi

  # Clean up any windowless leftover UI Chrome before opening a fresh single app window
  if curl -sf "http://127.0.0.1:${{UI_PORT}}/json/version" >/dev/null 2>&1; then
    pkill -f -- "--remote-debugging-port=${{UI_PORT}}" >/dev/null 2>&1 || true
    sleep 0.4
  fi

  mkdir -p "$UI_PROFILE"
  nohup "$CHROME_BIN" \\
    --remote-debugging-port="${{UI_PORT}}" \\
    --user-data-dir="$UI_PROFILE" \\
    --app="$URL" \\
    --window-size=1360,880 \\
    --no-first-run \\
    --no-default-browser-check \\
    >/dev/null 2>&1 </dev/null &
  exit 0
fi

open "$URL"
"""
    launcher = macos_dir / "launch"
    launcher.write_text(launch_sh, encoding="utf-8")
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    # Also drop a convenient .command shortcut
    cmd_file = STUDIO_ROOT / "打开可视化平台.command"
    cmd_file.write_text(launch_sh, encoding="utf-8")
    cmd_file.chmod(cmd_file.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    # Ensure zero quarantine attributes so macOS opens smoothly
    subprocess.run(["xattr", "-cr", str(APP_DIR)], stderr=subprocess.DEVNULL)
    subprocess.run(["xattr", "-cr", str(cmd_file)], stderr=subprocess.DEVNULL)
    print(f"Built macOS App -> {APP_DIR}")
    print(f"Built launcher  -> {cmd_file}")


if __name__ == "__main__":
    main()
