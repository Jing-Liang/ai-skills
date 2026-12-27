#!/usr/bin/env python3
"""
Cloud & Mobile Remote QR Re-Login Helper (Phase 3 Cloud Kit).

Allows the user to renew an expired Creator Center login session (e.g. WeChat Channels
or Xiaohongshu) directly from their phone browser without SSH or VNC remote desktop:
  1. Opens the platform's official login page in the persistent Chrome profile.
  2. Streams live screenshots every ~2.5s so the user sees the official QR code on phone.
  3. Detects automatically when the user scans & confirms login on their phone App,
     persists the session cookies in Chrome's profile, and cleans up the temp screenshot.
  4. Never bypasses any authentication or CAPTCHA — strictly facilitates legitimate human QR login.
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
STUDIO_ROOT = HERE.parent
QR_DIR = HERE / "qr_live"

sys.path.insert(0, str(STUDIO_ROOT / "publisher"))
from chrome_session import ensure_real_chrome
from playwright.sync_api import sync_playwright

LOGIN_TARGETS: dict[str, dict[str, Any]] = {
    "bilibili": {
        "cn": "B站",
        "url": "https://member.bilibili.com/platform/upload-manager/article",
        "login_hints": ("passport.bilibili.com", "login"),
        "app_hint": "请用 B站 App 扫描二维码（手机端可直接长按保存图片后去 B站 扫一扫）",
    },
    "douyin": {
        "cn": "抖音",
        "url": "https://creator.douyin.com/creator-micro/content/manage",
        "login_hints": ("login", "passport", "creator.douyin.com/?", "creator.douyin.com/#"),
        "app_hint": "请用抖音 App 扫描二维码确认登录",
    },
    "shipinhao": {
        "cn": "微信视频号",
        "url": "https://channels.weixin.qq.com/platform/post/list",
        "login_hints": ("login", "qrcode"),
        "app_hint": "请用微信长按识别二维码（或另一台设备微信扫一扫）确认登录视频号助手",
    },
    "xiaohongshu": {
        "cn": "小红书",
        "url": "https://creator.xiaohongshu.com/new/note-manager",
        "login_hints": ("login", "signin", "redirectreason=401"),
        "app_hint": "请用小红书 App 扫描二维码确认登录创作服务平台",
    },
}


class QRLoginManager:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.cancel_event = threading.Event()
        self.state: dict[str, Any] = {
            "status": "idle",  # idle | loading | ready_qr | success | timeout | cancelled | error
            "platform": "",
            "platform_cn": "",
            "message": "",
            "app_hint": "",
            "updated_at": 0.0,
            "image_path": "",
        }
        self._thread: threading.Thread | None = None

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            out = dict(self.state)
            out["has_image"] = bool(out.get("image_path") and Path(out["image_path"]).is_file())
            out.pop("image_path", None)
            return out

    def get_image_path(self) -> Path | None:
        with self.lock:
            p = self.state.get("image_path") or ""
            return Path(p) if p and Path(p).is_file() else None

    def cancel(self) -> None:
        self.cancel_event.set()
        with self.lock:
            if self.state["status"] in ("loading", "ready_qr"):
                self.state["status"] = "cancelled"
                self.state["message"] = "已取消扫码"

    def start(self, platform: str) -> tuple[bool, str]:
        if platform not in LOGIN_TARGETS:
            return False, f"不支持的平台：{platform}"
        with self.lock:
            if self._thread and self._thread.is_alive():
                return False, f"正在等待 {self.state.get('platform_cn')} 扫码，请先完成后再切换或点取消。"
            self.cancel_event.clear()
            meta = LOGIN_TARGETS[platform]
            QR_DIR.mkdir(parents=True, exist_ok=True)
            img_path = QR_DIR / f"{platform}_qr.png"
            img_path.unlink(missing_ok=True)
            self.state = {
                "status": "loading",
                "platform": platform,
                "platform_cn": meta["cn"],
                "message": f"正在打开 {meta['cn']} 登录页获取官方二维码...",
                "app_hint": meta["app_hint"],
                "updated_at": time.time(),
                "image_path": str(img_path),
            }
            self._thread = threading.Thread(target=self._worker, args=(platform, img_path), daemon=True)
            self._thread.start()
        return True, "started"

    def _is_still_login(self, platform: str, page) -> bool:
        u = (page.url or "").lower()
        hints = LOGIN_TARGETS[platform]["login_hints"]
        if any(h in u for h in hints):
            return True
        if platform == "douyin" and u.rstrip("/") == "https://creator.douyin.com":
            return True
        # Also inspect visible text (catches WeChat Channels / XHS QR overlays without URL redirect!)
        try:
            txt = page.evaluate(r"""() => {
                let s = (document.body && document.body.innerText) ? document.body.innerText.slice(0, 600) : '';
                for (const el of document.querySelectorAll('*')) {
                    if (el.shadowRoot) {
                        const b = el.shadowRoot.querySelector('body') || el.shadowRoot;
                        if (b && b.innerText) s += '\n' + b.innerText.slice(0, 400);
                    }
                }
                return s;
            }""") or ""
            if any(k in txt for k in ("微信扫码登录", "扫码登录", "APP扫一扫登录", "请先登录", "短信登录", "登录创作服务平台")):
                if not any(ok in txt for ok in ("发表视频", "视频管理", "笔记管理", "投稿管理", "作品管理")):
                    return True
        except Exception:
            pass
        return False

    def _worker(self, platform: str, img_path: Path) -> None:
        meta = LOGIN_TARGETS[platform]
        try:
            cdp_url = ensure_real_chrome()
            with sync_playwright() as p:
                browser = p.chromium.connect_over_cdp(cdp_url)
                ctx = browser.contexts[0] if browser.contexts else browser.new_context()
                page = ctx.new_page()
                page.set_viewport_size({"width": 1100, "height": 820})
                login_ok = False
                try:
                    page.goto(meta["url"], wait_until="domcontentloaded", timeout=22000)
                    page.wait_for_timeout(3200)

                    # Already logged in?
                    if not self._is_still_login(platform, page):
                        login_ok = True
                        with self.lock:
                            self.state["status"] = "success"
                            self.state["message"] = f"✅ {meta['cn']} 当前已经是有效登录状态，无需重新扫码！"
                            self.state["updated_at"] = time.time()
                        return

                    # For Douyin / Xiaohongshu / Shipinhao, ensure QR code view is shown
                    if platform == "douyin":
                        for lbl in ("我是创作者", "扫码登录", "登录"):
                            try:
                                btn = page.get_by_text(lbl).first
                                if btn.count() > 0 and btn.is_visible(timeout=800):
                                    btn.click(timeout=2000)
                                    page.wait_for_timeout(1200)
                                    break
                            except Exception:
                                pass
                    elif platform == "xiaohongshu":
                        try:
                            qr_icon = page.locator('img[src*="qr"], [class*="qrcode"], [class*="qr-code"], svg[class*="qr"]').first
                            if qr_icon.count() > 0 and qr_icon.is_visible(timeout=1000):
                                qr_icon.click(timeout=1500)
                                page.wait_for_timeout(1000)
                        except Exception:
                            pass
                    elif platform == "shipinhao":
                        # WeChat Channels embeds open.weixin.qq.com/connect/qrconnect with TWO duplicate buttons:
                        # #tpl_for_page (hidden) comes first in DOM, #tpl_for_iframe (visible) comes second.
                        # Must target `:visible` so Playwright clicks the visible switch button!
                        switched = False
                        for fr in page.frames:
                            if switched:
                                break
                            try:
                                sw = fr.locator("button.js_switchToNormal:visible, #tpl_for_iframe .js_switchToNormal").first
                                if sw.count() > 0 and sw.is_visible(timeout=1500):
                                    sw.click(timeout=2000)
                                    page.wait_for_timeout(2000)
                                    switched = True
                                    break
                            except Exception:
                                pass
                            if not switched:
                                for lbl in ("使用其他头像", "其他账号", "扫码登录", "切换账号"):
                                    try:
                                        sw = fr.locator(f'button:has-text("{lbl}"):visible, a:has-text("{lbl}"):visible').first
                                        if sw.count() > 0 and sw.is_visible(timeout=800):
                                            sw.click(timeout=2000)
                                            page.wait_for_timeout(2000)
                                            switched = True
                                            break
                                    except Exception:
                                        pass

                    deadline = time.time() + 120
                    while time.time() < deadline and not self.cancel_event.is_set():
                        try:
                            page.screenshot(path=str(img_path), full_page=False)
                        except Exception:
                            pass
                        with self.lock:
                            self.state["status"] = "ready_qr"
                            rem = max(0, int(deadline - time.time()))
                            self.state["message"] = f"请扫码确认 {meta['cn']} 登录（剩余 {rem} 秒，二维码每 2 秒自动刷新）"
                            self.state["updated_at"] = time.time()

                        page.wait_for_timeout(2200)
                        if not self._is_still_login(platform, page):
                            login_ok = True
                            page.wait_for_timeout(2500)
                            with self.lock:
                                self.state["status"] = "success"
                                self.state["message"] = f"🎉 {meta['cn']} 扫码登录成功！登录态已保存，正在自动同步最新数据。"
                                self.state["updated_at"] = time.time()
                            return

                    if not self.cancel_event.is_set():
                        with self.lock:
                            self.state["status"] = "timeout"
                            self.state["message"] = f"扫码已超时（120秒），可点击按钮重新获取二维码。"
                            self.state["updated_at"] = time.time()
                finally:
                    # On macOS desktop, KEEP the freshly logged-in page open so it never vanishes in front of the user,
                    # and NEVER close the very last tab in Chrome (prevents macOS 0-window zombie Chrome state!).
                    keep_open = (sys.platform == "darwin" and login_ok)
                    if not keep_open:
                        try:
                            if len(ctx.pages) > 1:
                                page.close()
                        except Exception:
                            pass
                    browser.close()
                    img_path.unlink(missing_ok=True)
        except Exception as e:
            with self.lock:
                self.state["status"] = "error"
                self.state["message"] = f"打开登录页失败：{e}"
                self.state["updated_at"] = time.time()
            img_path.unlink(missing_ok=True)
