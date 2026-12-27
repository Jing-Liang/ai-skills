"""
即刻 (Jike) Semi-Auto Pure-Text Pre-Fill Uploader
Web URL: https://web.okjike.com
Content: Pure text engineer reflection (200-400 chars)
Safety: Pre-fills the visible post composer and ALWAYS pauses (`ready_for_manual_review`)
        so you choose the exact Jike circle (圈子) and manually click Publish!
"""
from __future__ import annotations
from pathlib import Path
from base_uploader import BaseUploader, UploadResult


class JikeUploader(BaseUploader):
    platform_key = "jike"
    platform_cn = "即刻"
    upload_url = "https://web.okjike.com"
    login_url_keywords = ("login", "signin", "auth")

    def upload(self, video_path: Path | None, platform_cfg: dict, bundle: dict, mode: str = "review") -> UploadResult:
        notes: list[str] = []
        page = self.open_page()
        if not self.ensure_logged_in(page):
            return UploadResult(self.platform_key, "needs_login", mode, url=page.url, notes=["请用即刻 App 扫码登录 web.okjike.com"])

        self.human_pause(1.5, 2.5)

        text = (platform_cfg.get("description") or "").strip()
        topics = platform_cfg.get("recommended_topics") or []
        if not text:
            return UploadResult(self.platform_key, "error", mode, url=page.url, notes=["即刻纯文字内容为空"])

        # Open composer if collapsed, or directly focus textarea / contenteditable
        composer = self.find_first(page, [
            'textarea[placeholder*="分享"]',
            'textarea[placeholder*="说点什么"]',
            'textarea[placeholder*="想法"]',
            'div[contenteditable="true"][role="textbox"]',
            'div[contenteditable="true"]',
            'textarea',
        ], timeout_ms=8000)

        if not composer:
            # Try clicking a safe compose trigger only (NEVER any '发布'/'发送' button)
            trigger = self.find_first(page, [
                'button:has-text("发动态")',
                'text=分享你的想法',
                'text=说点什么',
            ], timeout_ms=3000)
            if trigger:
                try:
                    trigger.click(timeout=2500)
                    self.human_pause(0.8, 1.4)
                    composer = self.find_first(page, ['textarea', 'div[contenteditable="true"]'], timeout_ms=4000)
                except Exception:
                    pass

        if composer:
            if self.fill_clean(composer, text):
                self.log(f"已填入即刻纯文字动态（{len(text)}字）")
            else:
                notes.append("动态框未能自动填入，可从工作台一键复制粘贴")
        else:
            notes.append("未自动定位到即刻输入框（请确认已登录），可从 preview_studio.html 一键复制纯文字粘贴")

        if topics:
            notes.append(f"推荐选择圈子：{' / '.join(topics)}")
        notes.append("即刻网页版无独立草稿箱：已严格停在发送前，请你选好圈子后手动点击发送！")

        snap = self.snapshot(page, "prefilled")
        self.log("⏸️  即刻动态已预填完毕，请选圈子并手动点击发送。")
        return UploadResult(self.platform_key, "ready_for_manual_review", mode, url=page.url, screenshot=snap, notes=notes)
