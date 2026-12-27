"""
小红书 (Xiaohongshu) Semi-Auto Draft Uploader
Supports BOTH:
  - image_text (DEFAULT — 知识向多图图文): https://creator.xiaohongshu.com/publish/publish?from=menu&target=image
  - video (optional fallback): https://creator.xiaohongshu.com/publish/publish?from=menu&target=video
Draft button: 暂存离开 (double-locked, NEVER auto-publishes!)
"""
from __future__ import annotations
import time
from pathlib import Path
from base_uploader import BaseUploader, UploadResult


class XiaohongshuUploader(BaseUploader):
    platform_key = "xiaohongshu"
    platform_cn = "小红书"
    upload_url = "https://creator.xiaohongshu.com/publish/publish?from=menu&target=image"
    login_url_keywords = ("login", "signin")

    def upload(self, video_path: Path | None, platform_cfg: dict, bundle: dict, mode: str = "draft") -> UploadResult:
        content_type = platform_cfg.get("content_type", "image_text")
        if content_type == "video":
            self.upload_url = "https://creator.xiaohongshu.com/publish/publish?from=menu&target=video"
        else:
            self.upload_url = "https://creator.xiaohongshu.com/publish/publish?from=menu&target=image"

        notes: list[str] = []
        page = self.open_page()
        if not self.ensure_logged_in(page):
            return UploadResult(self.platform_key, "needs_login", mode, url=page.url, notes=["请先扫码登录小红书创作服务平台"])

        self.human_pause(1.2, 2.2)

        if content_type == "image_text":
            return self._upload_image_text(page, platform_cfg, mode, notes)
        return self._upload_video(page, video_path, platform_cfg, mode, notes)

    def _upload_image_text(self, page, platform_cfg: dict, mode: str, notes: list[str]) -> UploadResult:
        # Ensure "上传图文" tab is active
        img_tab = self.find_first(page, [
            'span:has-text("上传图文")',
            '.creator-tab:has-text("上传图文")',
            'text=上传图文',
        ], timeout_ms=4000)
        if img_tab:
            try:
                img_tab.click(timeout=2500)
                self.human_pause(0.8, 1.4)
            except Exception:
                pass

        card_paths = [str(p) for p in (platform_cfg.get("_resolved_card_paths") or []) if Path(p).is_file()]
        if not card_paths:
            snap = self.snapshot(page, "no_cards")
            return UploadResult(self.platform_key, "error", mode, url=page.url, screenshot=snap,
                                notes=["未找到任何知识卡片图片（请先运行 render_xhs_cards.py）"])

        file_input = self.find_file_input(page, accept_hint="image", timeout_ms=8000)
        if not file_input:
            snap = self.snapshot(page, "no_img_input")
            return UploadResult(self.platform_key, "ready_for_manual_review", mode, url=page.url, screenshot=snap,
                                notes=[f"未定位到图文上传控件，请手动拖入 {len(card_paths)} 张知识卡片。"])

        self.log(f"批量上传 {len(card_paths)} 张知识图文卡片...")
        self.set_local_files(page, file_input, card_paths)
        self.human_pause(3.5, 5.5)

        # Wait for title field
        title_loc = self.find_first(page, [
            'input[placeholder*="填写标题"]',
            'input[placeholder*="标题"]',
            '.d-input input[maxlength="20"]',
        ], timeout_ms=25000)

        # Fill Title (strict <= 20 chars)
        title = (platform_cfg.get("title") or "")[:20]
        if title_loc and title:
            if self.fill_clean(title_loc, title):
                self.log(f"已填写干货标题（{len(title)}/20字）：{title}")
            else:
                notes.append("标题自动填入失败，请手动粘贴")
        else:
            notes.append("未找到标题框，请手动粘贴")

        # Fill Description + #Tags
        self._fill_body_and_tags(page, platform_cfg, notes)
        self.human_pause(1.5, 2.5)
        snap = self.snapshot(page, "image_text_prefilled")

        # Mode B+ safe draft click (暂存离开 — NEVER auto-publish!)
        if mode == "draft":
            ok, msg = self.safe_click_draft(page, [
                'button:has-text("暂存离开")',
                'button:has-text("存草稿")',
                'text=暂存离开',
            ])
            notes.append(msg)
            status = "draft_saved" if ok else "ready_for_manual_review"
            self.log(msg)
            return UploadResult(self.platform_key, status, mode, url=page.url, screenshot=snap, notes=notes)

        self.log("⏸️  小红书知识图文已全部填好（人工复核模式），请检查卡片顺序后手动暂存或发布。")
        return UploadResult(self.platform_key, "ready_for_manual_review", mode, url=page.url, screenshot=snap, notes=notes)

    def _fill_body_and_tags(self, page, platform_cfg: dict, notes: list[str]) -> None:
        desc = platform_cfg.get("description") or ""
        tags = list(platform_cfg.get("tags") or [])[:10]
        editor = self.find_first(page, [
            '.ql-editor[contenteditable="true"]',
            'div[contenteditable="true"][data-placeholder*="正文"]',
            'div[contenteditable="true"]',
        ], timeout_ms=5000)
        if editor and (desc or tags):
            try:
                editor.click(timeout=3000)
                self.human_pause(0.3, 0.6)
                editor.press("Meta+A")
                editor.press("Backspace")
                self.human_pause(0.2, 0.4)
                if desc:
                    editor.fill(desc)
                    self.human_pause(0.5, 0.9)
                if tags:
                    editor.press("End")
                    editor.press("Enter")
                    editor.press("Enter")
                    for tg in tags:
                        editor.type(f"#{tg}", delay=24)
                        self.human_pause(0.55, 1.0)
                        editor.press("Enter")
                        self.human_pause(0.25, 0.5)
                        editor.type(" ", delay=15)
                self.log(f"已填写正文与 {len(tags)} 个话题标签")
            except Exception:
                notes.append("正文/话题填写有部分中断，请检查确认")

    def _upload_video(self, page, video_path: Path | None, platform_cfg: dict, mode: str, notes: list[str]) -> UploadResult:
        if not video_path or not video_path.is_file():
            return UploadResult(self.platform_key, "error", mode, url=page.url, notes=["视频模式缺少成片文件"])
        file_input = self.find_file_input(page, accept_hint="video", timeout_ms=8000)
        if not file_input:
            snap = self.snapshot(page, "no_file_input")
            return UploadResult(self.platform_key, "ready_for_manual_review", mode, url=page.url, screenshot=snap,
                                notes=["未自动定位到视频上传控件，请直接拖入视频。"])
        self.set_local_files(page, file_input, video_path)
        self.human_pause(3.0, 4.5)
        title_loc = self.find_first(page, ['input[placeholder*="填写标题"]', 'input[placeholder*="标题"]'], timeout_ms=30000)
        title = (platform_cfg.get("title") or "")[:20]
        if title_loc and title:
            self.fill_clean(title_loc, title)
        self._fill_body_and_tags(page, platform_cfg, notes)
        snap = self.snapshot(page, "video_prefilled")
        return UploadResult(self.platform_key, "ready_for_manual_review", mode, url=page.url, screenshot=snap, notes=notes)
