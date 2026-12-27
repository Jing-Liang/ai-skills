"""
Shared Base Class for Human-in-the-Loop Anti-Risk-Control Platform Uploaders.

Safety Invariants:
  1. NO auto-publish button click anywhere in this codebase.
  2. `safe_click_draft` double-checks button text MUST contain '草稿' or '暂存'
     and MUST NEVER contain '发布' / '发表' / '投稿'.
  3. On ANY login QR screen, CAPTCHA/slider, or unexpected UI layout change,
     never retry blindly — immediately notify the user and gracefully fall back
     to visible manual review (`mode=review`).
"""
from __future__ import annotations
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

from chrome_session import notify_mac


FORBIDDEN_PUBLISH_WORDS = ("发布", "发表", "投稿")
ALLOWED_DRAFT_WORDS = ("草稿", "暂存")

VERIFICATION_HINTS = (
    "安全验证",
    "请完成验证",
    "滑块",
    "拖动滑块",
    "短信验证",
    "扫码验证",
    "人脸识别",
    "身份验证",
    "人机验证",
)


@dataclass
class UploadResult:
    platform: str
    status: str  # draft_saved | ready_for_manual_review | needs_login | error
    mode_requested: str
    url: str = ""
    screenshot: str = ""
    notes: list[str] = field(default_factory=list)


class BaseUploader:
    platform_key: str = "base"
    platform_cn: str = "平台"
    upload_url: str = ""
    login_url_keywords: tuple[str, ...] = ("login", "passport", "signin")

    def __init__(self, context, run_dir: Path, interactive: bool = True):
        self.context = context
        self.run_dir = run_dir
        self.interactive = interactive
        self.run_dir.mkdir(parents=True, exist_ok=True)

    # ---------------- Human-paced utilities ----------------
    def human_pause(self, lo: float = 0.7, hi: float = 1.6) -> None:
        time.sleep(random.uniform(lo, hi))

    def log(self, msg: str) -> None:
        print(f"[{self.platform_cn}] {msg}", flush=True)

    def open_page(self):
        page = self.context.new_page()
        page.set_default_timeout(20000)
        return page

    def snapshot(self, page, tag: str) -> str:
        out = self.run_dir / f"{self.platform_key}_{tag}.png"
        try:
            page.screenshot(path=str(out), full_page=False)
            return str(out)
        except Exception:
            return ""

    # ---------------- Login & verification gates ----------------
    def is_login_page(self, page) -> bool:
        url_l = (page.url or "").lower()
        if any(k in url_l for k in self.login_url_keywords):
            return True
        try:
            body_head = page.locator("body").inner_text(timeout=2000)[:500]
            if any(k in body_head for k in ("扫码登录", "微信扫码", "登录/注册", "请先登录", "短信登录")):
                # Avoid false positives when already on upload/composer workspace
                if not any(ok in body_head for ok in ("上传视频", "上传图文", "发表视频", "投稿", "分享你的想法", "发动态")):
                    return True
        except Exception:
            pass
        return False

    def detect_verification_challenge(self, page) -> Optional[str]:
        try:
            text = page.locator("body").inner_text(timeout=1500)[:1200]
            for hint in VERIFICATION_HINTS:
                if hint in text:
                    return hint
        except Exception:
            pass
        return None

    def wait_for_human(self, reason: str, page=None) -> None:
        self.log(f"⏸️  暂停等待人工处理：{reason}")
        notify_mac(f"Publish Studio · {self.platform_cn}", reason)
        if not self.interactive:
            return
        try:
            input(f"\n>>> [{self.platform_cn}] 请在 Chrome 窗口中完成【{reason}】，完成后按回车继续...")
        except EOFError:
            pass
        if page is not None:
            self.human_pause(1.0, 2.0)

    def ensure_logged_in(self, page) -> bool:
        self.log(f"打开创作后台：{self.upload_url}")
        page.goto(self.upload_url, wait_until="domcontentloaded", timeout=35000)
        self.human_pause(2.0, 3.2)

        if self.is_login_page(page):
            if not self.interactive:
                self.log("检测到未登录（非交互模式），跳过该平台。")
                return False
            self.wait_for_human("请扫码登录该平台创作中心", page=page)
            if self.is_login_page(page):
                # Re-navigate to upload URL after login
                page.goto(self.upload_url, wait_until="domcontentloaded", timeout=35000)
                self.human_pause(2.0, 3.0)
            return not self.is_login_page(page)

        challenge = self.detect_verification_challenge(page)
        if challenge:
            self.wait_for_human(f"页面弹出安全验证（{challenge}），请手动完成后继续", page=page)
        return True

    # ---------------- Resilient DOM helpers ----------------
    def get_pierced_text(self, page) -> str:
        """Read visible text across main document AND nested open Shadow DOMs (e.g. wujie micro-frontends)."""
        try:
            return page.evaluate(r"""() => {
                const chunks = [];
                function walk(root, depth) {
                    if (!root || depth > 8) return;
                    if (root.nodeType === 9 && root.body && root.body.innerText) {
                        chunks.push(root.body.innerText);
                    }
                    const els = root.querySelectorAll ? root.querySelectorAll('*') : [];
                    for (const el of els) {
                        if (el.shadowRoot) {
                            const sr = el.shadowRoot;
                            const body = sr.querySelector('body') || sr;
                            if (body && body.innerText) {
                                chunks.push(body.innerText);
                            } else {
                                // Fallback: gather text nodes skipping STYLE/SCRIPT
                                const walker = document.createTreeWalker(sr, NodeFilter.SHOW_TEXT);
                                let n;
                                while ((n = walker.nextNode())) {
                                    const p = n.parentElement;
                                    if (p && (p.tagName === 'STYLE' || p.tagName === 'SCRIPT')) continue;
                                    const t = (n.nodeValue || '').trim();
                                    if (t) chunks.push(t);
                                }
                            }
                            walk(sr, depth + 1);
                        }
                    }
                }
                walk(document, 0);
                return chunks.join('\n');
            }""") or ""
        except Exception:
            try:
                return page.locator("body").inner_text(timeout=2000)
            except Exception:
                return ""

    def find_first(self, scope, selectors: Iterable[str], timeout_ms: int = 3500):
        for sel in selectors:
            try:
                loc = scope.locator(sel).first
                loc.wait_for(state="visible", timeout=timeout_ms)
                return loc
            except Exception:
                continue
        return None

    def find_file_input(self, scope, accept_hint: str = "video", timeout_ms: int = 6000):
        candidates = [
            f'input[type="file"][accept*="{accept_hint}"]',
            'input[type="file"][accept*="mp4"]',
            'input[type="file"]',
        ] if accept_hint == "video" else [
            'input[type="file"][accept*="image"]',
            'input[type="file"][accept*="png"]',
            'input[type="file"][accept*="jpg"]',
        ]
        for sel in candidates:
            try:
                loc = scope.locator(sel).first
                if loc.count() > 0:
                    return loc
            except Exception:
                continue
        # Wait briefly and retry last fallback
        try:
            loc = scope.locator('input[type="file"]').first
            loc.wait_for(state="attached", timeout=timeout_ms)
            return loc
        except Exception:
            return None

    def set_local_files(self, page, file_input, files: str | Path | list[str | Path], scope=None) -> None:
        """
        Attach local files of ANY size (including 500MB-10GB 4K MP4s) to `<input type="file">`.

        Why: Over CDP (`connect_over_cdp`), Playwright's `set_input_files()` enforces a hard
        50 MB buffer limit ("Cannot transfer files larger than 50Mb to a browser not co-located
        with the server"). Because our Chrome runs on the SAME local Mac, calling CDP
        `DOM.setFileInputFiles` passes local file paths directly to Chromium with ZERO size cap!
        Works seamlessly across main document, nested open Shadow DOM (视频号), and iframes (B站).
        """
        raw_list = [files] if isinstance(files, (str, Path)) else list(files)
        abs_paths = [str(Path(p).expanduser().resolve()) for p in raw_list]
        total_bytes = sum(Path(p).stat().st_size for p in abs_paths if Path(p).is_file())

        # Always prefer direct local CDP DOM.setFileInputFiles FIRST:
        # 1) Bypasses Playwright's 50 MB remote-CDP buffer limit
        # 2) Preserves genuine OS MIME types (fixes Douyin "不支持的图片格式" on PNGs!)
        tok = f"lps-{int(time.time() * 1000)}-{random.randint(1000, 9999)}"
        file_input.evaluate("(el, t) => el.setAttribute('data-lps-file-target', t)", tok)

        find_js = f"""
        (function findTarget(root) {{
          if (!root) return null;
          if (root.querySelector) {{
            const hit = root.querySelector('[data-lps-file-target="{tok}"]');
            if (hit) return hit;
          }}
          const all = root.querySelectorAll ? root.querySelectorAll('*') : [];
          for (const el of all) {{
            if (el.shadowRoot) {{
              const r = findTarget(el.shadowRoot);
              if (r) return r;
            }}
            if (el.tagName === 'IFRAME') {{
              try {{
                if (el.contentDocument) {{
                  const r = findTarget(el.contentDocument);
                  if (r) return r;
                }}
              }} catch (e) {{}}
            }}
          }}
          return null;
        }})(document)
        """

        targets = []
        if scope is not None and scope is not page:
            targets.append(scope)
        targets.append(page)

        last_err: Exception | None = None
        attached = False
        try:
            for tgt in targets:
                cdp = None
                try:
                    cdp = self.context.new_cdp_session(tgt)
                    ev = cdp.send("Runtime.evaluate", {"expression": find_js, "returnByValue": False})
                    obj_id = (ev.get("result") or {}).get("objectId")
                    if not obj_id:
                        continue
                    desc = cdp.send("DOM.describeNode", {"objectId": obj_id})
                    backend_node_id = desc["node"]["backendNodeId"]
                    cdp.send("DOM.setFileInputFiles", {
                        "files": abs_paths,
                        "backendNodeId": backend_node_id,
                    })
                    attached = True
                    break
                except Exception as e:
                    last_err = e
                finally:
                    if cdp is not None:
                        try:
                            cdp.detach()
                        except Exception:
                            pass
        finally:
            try:
                file_input.evaluate("el => el.removeAttribute('data-lps-file-target')")
            except Exception:
                pass

        if not attached:
            raise RuntimeError(f"本地 CDP 大文件挂载失败（{total_bytes / (1024*1024):.1f} MB）：{last_err}")

    def fill_clean(self, loc, text: str) -> bool:
        try:
            loc.click(timeout=3000)
            self.human_pause(0.25, 0.55)
            # Clear existing content cleanly with Cmd+A + Backspace (macOS)
            loc.press("Meta+A")
            self.human_pause(0.1, 0.25)
            loc.press("Backspace")
            self.human_pause(0.2, 0.4)
            # Fill in chunks or directly to avoid triggering rapid keystroke spam
            loc.fill(text)
            self.human_pause(0.4, 0.8)
            return True
        except Exception:
            try:
                loc.click(timeout=3000)
                loc.press("Meta+A")
                loc.press("Backspace")
                loc.type(text, delay=18)
                self.human_pause(0.4, 0.8)
                return True
            except Exception:
                return False

    @staticmethod
    def is_safe_draft_label(label: str) -> bool:
        """Double-lock invariant: allow ONLY draft/temp-save labels, NEVER publish verbs."""
        clean = (label or "").strip()
        if not clean:
            return False
        if any(bad in clean for bad in FORBIDDEN_PUBLISH_WORDS):
            return False
        return any(ok in clean for ok in ALLOWED_DRAFT_WORDS)

    def safe_click_draft(self, scope, selectors: Iterable[str]) -> tuple[bool, str]:
        """
        Double-locked draft clicker:
          - MUST match an allowed draft keyword ('草稿' / '暂存')
          - MUST NEVER match a publish keyword ('发布' / '发表' / '投稿')
        If not safely found, returns (False, reason) -> automatic Mode B+ fallback to manual review!
        """
        for sel in selectors:
            try:
                loc = scope.locator(sel).first
                if loc.count() == 0:
                    continue
                if not loc.is_visible(timeout=2000):
                    continue
                label = (loc.inner_text(timeout=1500) or "").strip()
                if not self.is_safe_draft_label(label):
                    continue
                self.human_pause(0.6, 1.2)
                loc.click(timeout=4000)
                self.human_pause(1.8, 2.8)
                return True, f"已安全点击「{label}」"
            except Exception:
                continue
        return False, "未安全匹配到草稿按钮（已自动降级为人工复核模式，保留当前页面供你直接检查）"

    def upload(self, video_path: Path, platform_cfg: dict, bundle: dict, mode: str = "draft") -> UploadResult:
        raise NotImplementedError
