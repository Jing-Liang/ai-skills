"""
抖音 (Douyin) Semi-Auto Draft Uploader
Creator URL: https://creator.douyin.com/creator-micro/content/upload
Covers: 3:4 vertical homepage cover (1080x1440) + optional 16:9 horizontal cover (1920x1080)
Draft button: 存草稿
"""
from __future__ import annotations
import time
from pathlib import Path
from base_uploader import BaseUploader, UploadResult


class DouyinUploader(BaseUploader):
    platform_key = "douyin"
    platform_cn = "抖音"
    upload_url = "https://creator.douyin.com/creator-micro/content/upload"
    login_url_keywords = ("login", "passport")

    def upload(self, video_path: Path, platform_cfg: dict, bundle: dict, mode: str = "draft") -> UploadResult:
        notes: list[str] = []
        page = self.open_page()
        if not self.ensure_logged_in(page):
            return UploadResult(self.platform_key, "needs_login", mode, url=page.url, notes=["请先扫码登录抖音创作者中心"])

        self.human_pause(1.2, 2.2)

        # 1. Upload video
        file_input = self.find_file_input(page, accept_hint="video", timeout_ms=8000)
        if not file_input:
            snap = self.snapshot(page, "no_file_input")
            return UploadResult(self.platform_key, "ready_for_manual_review", mode, url=page.url, screenshot=snap,
                                notes=["未自动定位到上传控件，请直接在抖音后台拖入视频。"])

        self.log(f"开始上传视频：{video_path.name}")
        self.set_local_files(page, file_input, video_path)
        self.human_pause(3.0, 5.0)

        # Wait for publish form (title / desc box) to appear
        title_loc = self.find_first(page, [
            'input[placeholder*="填写作品标题"]',
            'input[placeholder*="作品标题"]',
            'input[placeholder*="好的作品标题"]',
        ], timeout_ms=30000)

        # 2. Fill Title (strict <= 30 chars)
        title = (platform_cfg.get("title") or "")[:30]
        if title_loc and title:
            if self.fill_clean(title_loc, title):
                self.log(f"已填写作品标题（{len(title)}/30字）")
            else:
                notes.append("标题未成功填入，请人工检查")

        # 3. Fill Description + #Tags
        desc = platform_cfg.get("description") or ""
        tags = list(platform_cfg.get("tags") or [])[:5]
        desc_loc = self.find_first(page, [
            '.zone-container[contenteditable="true"]',
            'div[data-placeholder*="添加作品简介"]',
            'div[contenteditable="true"]',
        ], timeout_ms=5000)
        if desc_loc and (desc or tags):
            try:
                desc_loc.click(timeout=3000)
                self.human_pause(0.3, 0.6)
                desc_loc.press("Meta+A")
                desc_loc.press("Backspace")
                self.human_pause(0.2, 0.4)
                if desc:
                    desc_loc.type(desc, delay=12)
                    self.human_pause(0.4, 0.8)
                if tags:
                    desc_loc.type(" ", delay=15)
                    for tg in tags:
                        desc_loc.type(f"#{tg}", delay=25)
                        self.human_pause(0.6, 1.0)
                        desc_loc.press("Space")
                        self.human_pause(0.3, 0.6)
                self.log(f"已填写简介与 {len(tags)} 个话题")
            except Exception:
                notes.append("作品简介/话题未完全填入，请核对")

        # 4. Wait for video upload completion FIRST (so cover modal & draft button are ready)
        self.log("检查视频上传进度...")
        deadline = time.time() + 600
        uploaded_ok = False
        while time.time() < deadline:
            try:
                txt = self.get_pierced_text(page)
                if "重新上传" in txt or "上传成功" in txt or "检测通过" in txt or "重新检测" in txt:
                    if "上传中" not in txt and "正在上传" not in txt:
                        uploaded_ok = True
                        self.log("✅ 抖音视频上传完成！")
                        break
            except Exception:
                pass
            time.sleep(3.0)
        if not uploaded_ok:
            notes.append("请确认视频上传完成后再存草稿或发布")

        # 5. Upload BOTH horizontal (4:3 / 16:9) AND vertical (3:4) covers separately via real hover+click
        def _upload_dy_tile(label_text: str, img_path: Path) -> bool:
            try:
                page.evaluate("window.scrollTo(0, 0)")
                self.human_pause(0.4, 0.7)
                lbl = page.get_by_text(label_text, exact=True).first
                box = lbl.bounding_box()
                if not box:
                    return False
                cx, cy = box["x"] + box["width"] / 2, box["y"] - 55
                page.mouse.move(cx, cy)
                self.human_pause(0.4, 0.7)
                page.mouse.click(cx, cy)
                self.human_pause(1.2, 2.0)
                modal = page.locator('.semi-modal, [role="dialog"]').last
                if modal.count() == 0 or not modal.is_visible():
                    return False
                cov_in = modal.locator('input.semi-upload-hidden-input').last
                if cov_in.count() == 0:
                    return False
                self.set_local_files(page, cov_in, img_path)
                self.human_pause(2.2, 3.2)
                done_btn = self.find_first(modal, ['button:has-text("完成")', 'button:has-text("确定")'], timeout_ms=5000)
                if done_btn:
                    done_btn.click(timeout=3000)
                    self.human_pause(1.2, 2.0)
                    return True
                return False
            finally:
                try:
                    close_btn = page.locator('.semi-modal-close, .semi-modal button[aria-label="close"]').first
                    if close_btn.count() > 0 and close_btn.is_visible(timeout=800):
                        close_btn.click(timeout=2000)
                        self.human_pause(0.5, 0.8)
                except Exception:
                    pass

        # Dismiss tooltip '我知道了' if shown
        ik = self.find_first(page, ['button:has-text("我知道了")'], timeout_ms=1200)
        if ik:
            try:
                ik.click()
                self.human_pause(0.4, 0.6)
            except Exception:
                pass

        h_cover = platform_cfg.get("_resolved_cover_horizontal_path") or platform_cfg.get("cover_horizontal_path")
        if h_cover:
            hp = Path(h_cover)
            if not hp.is_absolute() and platform_cfg.get("_resolved_cover_path"):
                hp = Path(platform_cfg["_resolved_cover_path"]).parent.parent / h_cover
            if hp.is_file() and _upload_dy_tile("横封面4:3", hp):
                self.log(f"已上传 4:3/16:9 横版封面：{hp.name}")

        cover_path = platform_cfg.get("_resolved_cover_path")
        if cover_path and Path(cover_path).is_file():
            if _upload_dy_tile("竖封面3:4", Path(cover_path)):
                self.log(f"已上传 3:4 竖版封面：{Path(cover_path).name}")
            else:
                notes.append(f"竖版封面自动上传跳过，请手动选择：{Path(cover_path).name}")

        if platform_cfg.get("collection"):
            notes.append(f"建议人工挂载合集：{platform_cfg['collection']}")

        # Scroll down so bottom draft bar is clearly visible
        try:
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            self.human_pause(0.5, 0.9)
        except Exception:
            pass

        snap = self.snapshot(page, "prefilled")

        # 6. Mode B+ safe draft click (暂存离开 / 存草稿 — NEVER auto-publish!)
        if mode == "draft" and uploaded_ok:
            ok, msg = self.safe_click_draft(page, [
                'button:has-text("暂存离开")',
                'button:has-text("存草稿")',
                'text=暂存离开',
                'text=存草稿',
            ])
            notes.append(msg)
            status = "draft_saved" if ok else "ready_for_manual_review"
            self.log(msg)
            return UploadResult(self.platform_key, status, mode, url=page.url, screenshot=snap, notes=notes)

        self.log("⏸️  已停留在预填完毕页面（人工复核模式），请检查后手动存草稿或发布。")
        return UploadResult(self.platform_key, "ready_for_manual_review", mode, url=page.url, screenshot=snap, notes=notes)
