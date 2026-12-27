"""
B站 (Bilibili) Semi-Auto Draft Uploader
Creator URL: https://member.bilibili.com/platform/upload/video/frame
Covers: 16:9 (1920x1080, with 4:3 safe zone)
Draft button: 存草稿
"""
from __future__ import annotations
import time
from pathlib import Path
from base_uploader import BaseUploader, UploadResult


class BilibiliUploader(BaseUploader):
    platform_key = "bilibili"
    platform_cn = "B站"
    upload_url = "https://member.bilibili.com/platform/upload/video/frame"
    login_url_keywords = ("passport.bilibili.com", "login")

    def _get_work_scope(self, page):
        # Bilibili sometimes embeds the uploader inside iframe[name="videoUpload"]
        try:
            for fr in page.frames:
                if "member.bilibili.com/platform/upload/video/frame" in (fr.url or "") and fr != page.main_frame:
                    return fr
        except Exception:
            pass
        return page

    def upload(self, video_path: Path, platform_cfg: dict, bundle: dict, mode: str = "draft") -> UploadResult:
        notes: list[str] = []
        page = self.open_page()
        if not self.ensure_logged_in(page):
            return UploadResult(self.platform_key, "needs_login", mode, url=page.url, notes=["请先扫码登录 B 站创作中心"])

        self.human_pause(1.2, 2.2)
        scope = self._get_work_scope(page)

        # 1. Upload video file
        file_input = self.find_file_input(scope, accept_hint="video", timeout_ms=8000)
        if not file_input:
            snap = self.snapshot(page, "no_file_input")
            return UploadResult(self.platform_key, "ready_for_manual_review", mode, url=page.url, screenshot=snap,
                                notes=["未自动定位到视频上传控件，请直接在已打开的 B 站页面拖入视频。"])

        self.log(f"开始上传视频：{video_path.name}")
        self.set_local_files(page, file_input, video_path, scope=scope)
        self.human_pause(2.5, 4.0)

        # Dismiss first-time Bilibili notification onboarding modal ("知道了") if it pops up
        for dismiss_sel in ('button:has-text("知道了")', 'text=知道了', '.bcc-dialog__close'):
            try:
                dl = page.locator(dismiss_sel).first
                if dl.count() > 0 and dl.is_visible(timeout=1500):
                    dl.click(force=True)
                    self.human_pause(0.6, 1.0)
            except Exception:
                pass

        # Wait until edit form (title input) appears
        title_loc = self.find_first(scope, [
            'input[placeholder*="稿件标题"]',
            'input[placeholder*="标题"]',
            '.input-instance input[maxlength="80"]',
        ], timeout_ms=25000)

        # 2. Fill Title (strict <= 80 chars)
        title = (platform_cfg.get("title") or "")[:80]
        if title_loc and title:
            if self.fill_clean(title_loc, title):
                self.log(f"已填写标题（{len(title)}字）")
            else:
                notes.append("标题自动填入未确认，请人工复核")
        else:
            notes.append("未找到标题框，请手动粘贴标题")

        # 3. Fill Tags (max 10 tags, Enter after each)
        tags = list(platform_cfg.get("tags") or [])[:10]
        tag_loc = self.find_first(scope, [
            'input[placeholder*="按回车键Enter创建标签"]',
            'input[placeholder*="创建标签"]',
            '.tag-input-wrp input',
        ], timeout_ms=4000)
        if tag_loc and tags:
            added = 0
            for tg in tags:
                try:
                    tag_loc.click(timeout=2000)
                    tag_loc.fill(tg)
                    self.human_pause(0.2, 0.45)
                    tag_loc.press("Enter")
                    self.human_pause(0.3, 0.6)
                    added += 1
                except Exception:
                    break
            self.log(f"已添加标签 {added}/{len(tags)} 个")
        elif tags:
            notes.append("未定位到标签输入框，请手动复制标签")

        # 4. Fill Description (with chapters)
        desc = platform_cfg.get("description") or ""
        desc_loc = self.find_first(scope, [
            '.ql-editor[contenteditable="true"]',
            'div[contenteditable="true"][data-placeholder*="简介"]',
            'textarea[placeholder*="简介"]',
        ], timeout_ms=4000)
        if desc_loc and desc:
            if self.fill_clean(desc_loc, desc):
                self.log(f"已填写简介与章节时间轴（{len(desc)}字）")
            else:
                notes.append("简介未完全填入，请核对")
        elif desc:
            notes.append("未定位到简介框，请从工作台一键复制简介")

        # 5. Cover upload (16:9 PNG — handles both 添加封面 and 更改封面 + bottom DIV.submit 完成)
        cover_path = platform_cfg.get("_resolved_cover_path")
        if cover_path and Path(cover_path).is_file():
            try:
                cover_btn = self.find_first(scope, [
                    'span.add-text',
                    'text=添加封面',
                    'text=更改封面',
                    'text=上传封面',
                    '.cover-upload-mask',
                ], timeout_ms=5000)
                if cover_btn:
                    cover_btn.scroll_into_view_if_needed()
                    cover_btn.click(force=True)
                    self.human_pause(1.2, 2.0)
                    upload_tab = self.find_first(scope, ['text=上传封面'], timeout_ms=3000)
                    if upload_tab:
                        upload_tab.click(force=True)
                        self.human_pause(0.6, 1.0)
                    img_input = scope.locator('input[type="file"][accept*="image"], input[type="file"][accept*="png"], input[type="file"][accept*="jpg"]').last
                    if img_input.count() > 0:
                        self.set_local_files(page, img_input, cover_path, scope=scope)
                        self.human_pause(2.0, 3.0)
                        confirmed = scope.evaluate(r"""() => {
                            const cands = Array.from(document.querySelectorAll('button, div, span')).filter(el => {
                                const t = (el.innerText || '').trim();
                                return t === '完成' || t === '确认';
                            });
                            for (const el of cands.reverse()) {
                                const r = el.getBoundingClientRect();
                                if (r.width > 20 && r.height > 15) {
                                    el.scrollIntoView({block: 'center'});
                                    el.click();
                                    return true;
                                }
                            }
                            return false;
                        }""")
                        if confirmed:
                            self.human_pause(1.2, 2.0)
                            self.log(f"已上传 16:9 封面：{Path(cover_path).name}")
                        else:
                            notes.append(f"封面已选入（{Path(cover_path).name}），请在弹窗中点击「完成」")
                    else:
                        notes.append(f"请手动上传 16:9 封面：{cover_path}")
                else:
                    notes.append(f"封面按钮暂未就绪（视频仍在转码/上传），可稍后手动上传：{Path(cover_path).name}")
            except Exception:
                notes.append(f"封面自动上传跳过，请手动上传：{Path(cover_path).name}")

        # 6. Wait for video upload completion before saving draft (up to 10 min)
        self.log("检查视频上传进度...")
        deadline = time.time() + 600
        uploaded_ok = False
        while time.time() < deadline:
            try:
                txt = scope.locator("body").inner_text(timeout=2000)
                if "上传完成" in txt or "更换视频" in txt:
                    uploaded_ok = True
                    self.log("✅ B站视频上传完成！")
                    break
            except Exception:
                pass
            time.sleep(3.0)
        if not uploaded_ok:
            notes.append("视频上传耗时较长，请确认进度达 100% 后再存草稿或投稿")

        if platform_cfg.get("category"):
            notes.append(f"建议人工确认分区：{platform_cfg['category']}")
        if platform_cfg.get("pinned_comment"):
            notes.append("发布后可从工作台一键复制已准备好的置顶互动评论")

        snap = self.snapshot(page, "prefilled")

        # 7. Mode B+ safe draft click (NEVER auto-publish!)
        if mode == "draft" and uploaded_ok:
            ok, msg = self.safe_click_draft(scope, [
                'button:has-text("存草稿")',
                'span:has-text("存草稿")',
                'text=存草稿',
            ])
            notes.append(msg)
            status = "draft_saved" if ok else "ready_for_manual_review"
            self.log(msg)
            return UploadResult(self.platform_key, status, mode, url=page.url, screenshot=snap, notes=notes)

        self.log("⏸️  已停留在预填完毕页面（人工复核模式），请检查后手动点击存草稿或投稿。")
        return UploadResult(self.platform_key, "ready_for_manual_review", mode, url=page.url, screenshot=snap, notes=notes)
