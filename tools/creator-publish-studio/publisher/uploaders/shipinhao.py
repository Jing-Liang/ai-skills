"""
微信视频号 (WeChat Channels) Semi-Auto Draft Uploader
Creator URL: https://channels.weixin.qq.com/platform/post/create
Note: WeChat Channels uses wujie micro-frontend Shadow DOM (Playwright pierces open shadow roots natively)
and its QR session expires every few days (automatically pauses for WeChat scan when needed).
Covers: 6:7 vertical card (1080x1260) or 16:9 horizontal
Draft button: 保存草稿
"""
from __future__ import annotations
import time
from pathlib import Path
from base_uploader import BaseUploader, UploadResult


class ShipinhaoUploader(BaseUploader):
    platform_key = "shipinhao"
    platform_cn = "微信视频号"
    upload_url = "https://channels.weixin.qq.com/platform/post/create"
    login_url_keywords = ("login", "qrcode")

    def upload(self, video_path: Path, platform_cfg: dict, bundle: dict, mode: str = "draft") -> UploadResult:
        notes: list[str] = []
        page = self.open_page()
        if not self.ensure_logged_in(page):
            return UploadResult(self.platform_key, "needs_login", mode, url=page.url, notes=["请用微信扫码登录视频号助手"])

        self.human_pause(1.5, 2.5)

        # 1. Upload video (Playwright CSS locator automatically pierces wujie open Shadow DOM)
        file_input = self.find_file_input(page, accept_hint="video", timeout_ms=10000)
        if not file_input:
            snap = self.snapshot(page, "no_file_input")
            return UploadResult(self.platform_key, "ready_for_manual_review", mode, url=page.url, screenshot=snap,
                                notes=["未自动定位到上传控件（微信视频号若未完成扫码或页面改版，请直接拖入视频）。"])

        self.log(f"开始上传视频：{video_path.name}")
        self.set_local_files(page, file_input, video_path)
        self.human_pause(3.0, 5.0)

        # 2. Fill Description + #Tags (NOTE: WeChat Channels uses `<div class="input-editor" contenteditable>` with empty attr!)
        desc = platform_cfg.get("description") or ""
        tags = list(platform_cfg.get("tags") or [])[:5]
        desc_loc = self.find_first(page, [
            'div.input-editor[data-placeholder*="添加描述"]',
            'div.input-editor',
            '[data-placeholder*="添加描述"]',
            'div[contenteditable="true"]',
        ], timeout_ms=25000)
        if desc_loc and (desc or tags):
            try:
                desc_loc.click(timeout=3000)
                self.human_pause(0.3, 0.6)
                desc_loc.press("Meta+A")
                desc_loc.press("Backspace")
                self.human_pause(0.2, 0.4)
                full_text = desc
                if tags:
                    full_text = (full_text.rstrip() + "\n\n" + " ".join(f"#{t}" for t in tags)).strip()
                desc_loc.fill(full_text)
                self.human_pause(0.6, 1.0)
                self.log(f"已填写视频描述与 {len(tags)} 个话题")
            except Exception:
                try:
                    desc_loc.click(timeout=3000)
                    desc_loc.type(full_text, delay=8)
                    self.log(f"已通过逐字输入填写视频描述与 {len(tags)} 个话题")
                except Exception:
                    notes.append("视频描述自动填入失败，请从工作台一键复制")

        # 3. Fill Short Title (strictly 6-16 chars on WeChat Channels!)
        short_title = (platform_cfg.get("short_title") or platform_cfg.get("title") or "")[:16]
        st_loc = self.find_first(page, [
            'input[placeholder*="填写短标题"]',
            'input[placeholder*="概括视频主要内容"]',
            'input[placeholder*="短标题"]',
            'input[maxlength="16"]',
        ], timeout_ms=5000)
        if st_loc and short_title:
            if self.fill_clean(st_loc, short_title):
                self.log(f"已填写短标题（{len(short_title)}/16字）：{short_title}")
            else:
                notes.append("短标题未填入，请手动填写（6~16字）")

        # 4. Wait for video upload & transcoding ready (piercing wujie Shadow DOM!)
        self.log("检查视频上传进度（穿透 Shadow DOM 检测）...")
        deadline = time.time() + 600
        uploaded_ok = False
        while time.time() < deadline:
            try:
                cover_ready = page.locator('text=个人主页卡片').first.is_visible(timeout=1000)
                del_vis = page.get_by_text("删除", exact=True).first.is_visible(timeout=1000)
                draft_vis = page.locator('button:has-text("保存草稿")').first.is_visible(timeout=1000)
                txt = self.get_pierced_text(page)
                still_uploading = ("上传中" in txt) or ("正在上传" in txt) or ("取消上传" in txt)
                if (cover_ready or del_vis) and draft_vis and not still_uploading:
                    uploaded_ok = True
                    self.log("✅ 微信视频号视频上传完成！")
                    break
            except Exception:
                pass
            time.sleep(3.0)
        if not uploaded_ok:
            notes.append("请确认视频上传完成后再保存草稿或发表")

        # 5. Upload BOTH 个人主页卡片 (3:4) AND 分享卡片 (4:3) using exact '编辑' selector
        cover_path = platform_cfg.get("_resolved_cover_path")
        if cover_path and Path(cover_path).is_file():
            try:
                edits = page.get_by_text("编辑", exact=True)
                def _upload_sp_card(idx: int, img_p: Path, label: str) -> bool:
                    if edits.count() <= idx:
                        return False
                    edits.nth(idx).click(force=True)
                    self.human_pause(1.0, 1.6)
                    # Handle "使用此素材作为封面? [直接编辑]" popover on second card
                    de = self.find_first(page, ['button:has-text("直接编辑")', 'text=直接编辑'], timeout_ms=1500)
                    if de:
                        de.click()
                        self.human_pause(1.0, 1.5)
                    up_tab = self.find_first(page, ['text=上传封面'], timeout_ms=3000)
                    if up_tab:
                        try:
                            up_tab.click()
                            self.human_pause(0.6, 1.0)
                        except Exception:
                            pass
                    img_in = page.locator('.single-cover-uploader-wrap input[type="file"], input[type="file"][accept*="image"]').last
                    if img_in.count() == 0:
                        return False
                    self.set_local_files(page, img_in, img_p)
                    self.human_pause(2.0, 3.0)
                    for _ in range(2):
                        ok_b = self.find_first(page, ['button:has-text("确认"):visible', 'button:has-text("确定"):visible'], timeout_ms=3000)
                        if ok_b:
                            ok_b.click()
                            self.human_pause(1.0, 1.6)
                    self.log(f"已上传 {label}：{img_p.name}")
                    return True

                _upload_sp_card(0, Path(cover_path), "个人主页卡片 3:4")
                h_cov = Path(cover_path).parent / "cover_bilibili_16x9.png"
                if h_cov.is_file():
                    _upload_sp_card(1, h_cov, "分享卡片 4:3")
            except Exception:
                notes.append(f"封面自动上传跳过，请手动上传：{Path(cover_path).name}")

        if platform_cfg.get("extended_link_note"):
            notes.append(platform_cfg["extended_link_note"])

        snap = self.snapshot(page, "prefilled")

        # 6. Mode B+ safe draft click (保存草稿 — NEVER auto-publish!)
        if mode == "draft" and uploaded_ok:
            ok, msg = self.safe_click_draft(page, [
                'button:has-text("保存草稿")',
                'button:has-text("存草稿")',
                'text=保存草稿',
            ])
            notes.append(msg)
            status = "draft_saved" if ok else "ready_for_manual_review"
            self.log(msg)
            return UploadResult(self.platform_key, status, mode, url=page.url, screenshot=snap, notes=notes)

        self.log("⏸️  已停留在预填完毕页面（人工复核模式），请检查后手动保存草稿或发表。")
        return UploadResult(self.platform_key, "ready_for_manual_review", mode, url=page.url, screenshot=snap, notes=notes)
