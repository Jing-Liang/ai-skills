"""
Dedicated Persistent Real-Chrome Session Manager for creator-publish-studio.

Anti-Risk-Control Design:
  - Uses macOS's genuine installed Google Chrome binary (not headless Chromium).
  - Isolates cookies & login state in a dedicated local profile (~/.creator-publish-chrome-profile)
    so it NEVER conflicts with your everyday personal Chrome window.
  - Attaches via local CDP port (127.0.0.1:9226) so the visible browser window stays open
    for human inspection, QR login, security checks, and manual final publishing.
  - NEVER attempts to bypass CAPTCHAs, sliders, QR codes, or verification challenges:
    immediately plays a macOS notification sound and waits for human completion.
"""
from __future__ import annotations
import glob
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

MAC_CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DEFAULT_PROFILE_DIR = Path(os.environ.get("STUDIO_CHROME_PROFILE") or (Path.home() / ".creator-publish-chrome-profile"))
DEFAULT_CDP_PORT = int(os.environ.get("STUDIO_CDP_PORT") or 9226)


def find_chrome_binary() -> str:
    """Resolve Google Chrome / Chromium binary across macOS desktop and Linux cloud servers."""
    env_bin = (os.environ.get("STUDIO_CHROME_BIN") or "").strip()
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    if sys.platform == "darwin" and os.path.isfile(MAC_CHROME_BIN):
        return MAC_CHROME_BIN
    for name in ("google-chrome", "google-chrome-stable", "chromium-browser", "chromium"):
        found = shutil.which(name)
        if found:
            return found
    # Check Playwright's installed Chromium binary on Linux servers
    for pattern in (
        str(Path.home() / ".cache/ms-playwright/chromium-*/chrome-linux/chrome"),
        "/root/.cache/ms-playwright/chromium-*/chrome-linux/chrome",
        "/opt/ms-playwright/chromium-*/chrome-linux/chrome",
    ):
        hits = sorted(glob.glob(pattern), reverse=True)
        if hits:
            return hits[0]
    raise FileNotFoundError("未找到 Chrome / Chromium 浏览器，请确认已安装 Google Chrome 或运行 playwright install chromium")


def notify_mac(title: str, message: str, sound: bool = True) -> None:
    """Send a native macOS Notification Center banner + gentle audible ping (no-op on Linux)."""
    if sys.platform != "darwin":
        return
    safe_title = title.replace('"', "'")
    safe_msg = message.replace('"', "'")
    try:
        subprocess.run(
            ["osascript", "-e", f'display notification "{safe_msg}" with title "{safe_title}"'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
    except Exception:
        pass
    if sound:
        sound_file = "/System/Library/Sounds/Glass.aiff"
        if os.path.isfile(sound_file):
            subprocess.Popen(
                ["afplay", sound_file],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )


def _cdp_page_count(port: int = DEFAULT_CDP_PORT) -> int:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1.2) as r:
            targets = json.loads(r.read().decode("utf-8"))
            if isinstance(targets, list):
                return sum(1 for t in targets if t.get("type") == "page")
    except Exception:
        pass
    return 0


def is_cdp_ready(port: int = DEFAULT_CDP_PORT) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1.2) as r:
            data = json.loads(r.read().decode("utf-8"))
            if "webSocketDebuggerUrl" not in data:
                return False
    except Exception:
        return False
    # On macOS, closing the last red-X window leaves Chrome alive with 0 page targets,
    # causing Playwright connect_over_cdp to fail with "Browser context management is not supported".
    return _cdp_page_count(port) > 0


def ensure_real_chrome(
    profile_dir: Path = DEFAULT_PROFILE_DIR,
    port: int = DEFAULT_CDP_PORT,
    wait_timeout: float = 20.0,
) -> str:
    """
    Launch persistent Chrome/Chromium with a dedicated profile if not already running
    on `port` (or re-open a window if macOS Chrome was left windowless), and return
    the local CDP HTTP endpoint (`http://127.0.0.1:<port>`).
    """
    endpoint = f"http://127.0.0.1:{port}"
    if is_cdp_ready(port):
        return endpoint

    chrome_bin = find_chrome_binary()
    profile_dir.mkdir(parents=True, exist_ok=True)

    # Check if Chrome is alive on port but windowless (0 page targets) -> ask it to open a window!
    cdp_alive_no_pages = False
    try:
        with urllib.request.urlopen(f"{endpoint}/json/version", timeout=1.0) as r:
            if "webSocketDebuggerUrl" in json.loads(r.read().decode("utf-8")):
                cdp_alive_no_pages = True
    except Exception:
        pass

    if cdp_alive_no_pages:
        # Ask existing profile process to open a new blank window cleanly (keeps all cookies!)
        subprocess.Popen(
            [chrome_bin, f"--user-data-dir={str(profile_dir)}", "--new-window", "about:blank"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        t_end = time.time() + 4.0
        while time.time() < t_end:
            if is_cdp_ready(port):
                return endpoint
            time.sleep(0.25)
        # Fallback: if still zombie/unresponsive, terminate ONLY this isolated profile's Chrome process
        try:
            subprocess.run(
                ["pkill", "-f", f"--remote-debugging-port={port}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=3,
            )
            time.sleep(1.0)
        except Exception:
            pass

    cmd = [
        chrome_bin,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={str(profile_dir)}",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1440,940",
        "--lang=zh-CN",
        # Critical on macOS: prevent App Nap / occluded-window throttling from freezing
        # SPA JavaScript & XHRs whenever the Studio Chrome window is covered or minimized!
        "--disable-background-timer-throttling",
        "--disable-backgrounding-occluded-windows",
        "--disable-renderer-backgrounding",
    ]
    is_linux = sys.platform.startswith("linux")
    want_headless = os.environ.get("STUDIO_HEADLESS", "") == "1" or (is_linux and not os.environ.get("DISPLAY"))
    if want_headless:
        cmd += [
            "--headless=new",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--disable-blink-features=AutomationControlled",
        ]
    if is_linux and hasattr(os, "geteuid") and os.geteuid() == 0:
        cmd.append("--no-sandbox")
    cmd.append("about:blank")

    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    deadline = time.time() + wait_timeout
    while time.time() < deadline:
        if is_cdp_ready(port):
            return endpoint
        time.sleep(0.35)

    raise TimeoutError(
        f"等待 Chrome CDP 端口 {port} 就绪超时。请确认没有其他进程占用端口 {port}。"
    )
