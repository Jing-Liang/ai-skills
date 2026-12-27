#!/usr/bin/env python3
"""
macOS LaunchAgent manager for low-frequency twice-daily auto-sync (default 09:30 & 21:30).
Controlled directly from the Publish Studio Web UI — zero manual terminal setup required.
"""
from __future__ import annotations

import os
import plistlib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO_ROOT = HERE.parent
VENV_PY = STUDIO_ROOT / ".venv" / "bin" / "python"
PYTHON_BIN = str(VENV_PY) if VENV_PY.is_file() else sys.executable

LABEL = "com.creator.publishstudio.ops"
PLIST_PATH = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
LOG_PATH = HERE / "auto_sync.log"


def parse_times(times_str: str) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for part in (times_str or "09:30,21:30").replace("，", ",").split(","):
        p = part.strip()
        if ":" not in p:
            continue
        hh_s, mm_s = p.split(":", 1)
        try:
            hh, mm = int(hh_s), int(mm_s)
            if 0 <= hh <= 23 and 0 <= mm <= 59:
                out.append((hh, mm))
        except ValueError:
            continue
    return out or [(9, 30), (21, 30)]


def is_loaded() -> bool:
    if sys.platform.startswith("linux"):
        res = subprocess.run(
            ["systemctl", "is-active", "publish-studio-sync.timer"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return res.returncode == 0
    uid = os.getuid()
    res = subprocess.run(
        ["launchctl", "print", f"gui/{uid}/{LABEL}"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return res.returncode == 0


def enable_schedule(times_str: str = "09:30,21:30") -> tuple[bool, str]:
    if sys.platform.startswith("linux"):
        res = subprocess.run(["systemctl", "enable", "--now", "publish-studio-sync.timer"], capture_output=True, text=True)
        if res.returncode == 0:
            return True, "已开启云端 24 小时自动定时同步 (systemd timer)"
        return False, f"开启 systemd 定时任务失败：{res.stderr.strip()}"
    intervals = [{"Hour": h, "Minute": m} for h, m in parse_times(times_str)]
    PLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    plist_obj = {
        "Label": LABEL,
        "ProgramArguments": [
            PYTHON_BIN,
            str(HERE / "sync_cli.py"),
            "--notify",
            "--quiet-login",
        ],
        "WorkingDirectory": str(STUDIO_ROOT),
        "StartCalendarInterval": intervals,
        "StandardOutPath": str(LOG_PATH),
        "StandardErrorPath": str(LOG_PATH),
        "RunAtLoad": False,
    }
    with open(PLIST_PATH, "wb") as f:
        plistlib.dump(plist_obj, f)

    uid = os.getuid()
    # Unload old instance cleanly if present
    subprocess.run(["launchctl", "bootout", f"gui/{uid}/{LABEL}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    res = subprocess.run(
        ["launchctl", "bootstrap", f"gui/{uid}", str(PLIST_PATH)],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        return False, f"注册定时任务失败：{res.stderr.strip()}"
    pretty = " / ".join(f"{h:02d}:{m:02d}" for h, m in parse_times(times_str))
    return True, f"已开启每天自动同步（{pretty}）"


def disable_schedule() -> tuple[bool, str]:
    if sys.platform.startswith("linux"):
        subprocess.run(["systemctl", "disable", "--now", "publish-studio-sync.timer"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True, "已关闭云端自动定时同步"
    uid = os.getuid()
    subprocess.run(["launchctl", "bootout", f"gui/{uid}/{LABEL}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if PLIST_PATH.exists():
        PLIST_PATH.unlink(missing_ok=True)
    return True, "已关闭自动定时同步"


def get_schedule_status() -> dict:
    return {
        "label": LABEL,
        "plist_exists": PLIST_PATH.is_file(),
        "loaded": is_loaded(),
        "log_path": str(LOG_PATH),
    }
