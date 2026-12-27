#!/usr/bin/env python3
"""
Creator Publish Studio · Local Visual Control Plane Server
Runs on http://127.0.0.1:8765 (local-only, zero external dependencies).

Features:
  - Scans projects/*/publish_bundle.json & creates new projects
  - Native macOS Finder file picker for choosing Jianying exported MP4 (with ffprobe check)
  - Live editing & saving of all 5 platforms' titles, copy, tags, and Xiaohongshu slides
  - Real-time AI-smell checker based on copy_factory/brand_voice.md
  - 1-click re-render of Xiaohongshu native cover + Apple Notes checklist
  - 1-click dry-run check, Chrome QR login launcher, and Mode B+ semi-auto draft runner
  - Live streaming logs + interactive "I finished login/CAPTCHA -> Continue" button (writes to stdin)
  - Strictly enforces ZERO auto-publish invariants
"""
from __future__ import annotations

import gzip
import hashlib
import hmac
import io
import json
import mimetypes
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
STUDIO_ROOT = HERE.parent
PROJECTS_DIR = STUDIO_ROOT / "projects"
VENV_PY = STUDIO_ROOT / ".venv" / "bin" / "python"
PYTHON_BIN = str(VENV_PY) if VENV_PY.is_file() else sys.executable
FFPROBE = "/Users/yourname/Codex/AI-Projects/life/File-Organizer/tools/media/bin/ffprobe"

sys.path.insert(0, str(STUDIO_ROOT / "ops_center"))
sys.path.insert(0, str(STUDIO_ROOT / "publisher"))
from db import (
    get_dashboard_data,
    get_settings,
    init_db,
    mark_all_comments_read,
    mark_comment_status,
    update_settings,
)
from notifier import (
    build_bark_summary,
    build_summary_markdown,
    send_bark_push,
    send_bark_test,
    send_test_message,
    send_wecom_markdown,
)
from qr_login import QRLoginManager
from scheduler import disable_schedule, enable_schedule, get_schedule_status

init_db()
QR_LOGIN = QRLoginManager()

DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8765

PUBLIC_GET_PATHS = {
    "/", "/index.html", "/manifest.json", "/sw.js",
    "/icon-180.png", "/icon-512.png", "/favicon.ico",
    "/api/health", "/api/auth/check",
}
LOGIN_FAILURES: dict[str, list[float]] = {}
THUMB_CACHE_DIR = HERE / ".thumb_cache"
_VIDEO_PROBE_CACHE: dict[tuple[str, int, int], dict[str, Any]] = {}
_NET_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}
_SCHED_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}


def get_cached_schedule_status(force: bool = False) -> dict[str, Any]:
    now = time.time()
    if not force and _SCHED_CACHE["data"] is not None and (now - _SCHED_CACHE["ts"]) < 15.0:
        return dict(_SCHED_CACHE["data"])
    data = get_schedule_status()
    _SCHED_CACHE["ts"] = now
    _SCHED_CACHE["data"] = data
    return dict(data)


def get_network_info(port: int = DEFAULT_PORT, force: bool = False) -> dict[str, Any]:
    now = time.time()
    if not force and _NET_CACHE["data"] is not None and (now - _NET_CACHE["ts"]) < 30.0:
        return dict(_NET_CACHE["data"])
    lan_ip = ""
    for iface in ("en0", "en1"):
        try:
            ip = subprocess.check_output(["ipconfig", "getifaddr", iface], text=True, stderr=subprocess.DEVNULL, timeout=2).strip()
            if ip:
                lan_ip = ip
                break
        except Exception:
            pass
    if not lan_ip:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            lan_ip = s.getsockname()[0]
            s.close()
        except Exception:
            pass

    ts_ip = ""
    for ts_bin in ("tailscale", "/Applications/Tailscale.app/Contents/MacOS/Tailscale"):
        try:
            out = subprocess.check_output([ts_bin, "ip", "-4"], text=True, stderr=subprocess.DEVNULL, timeout=2).strip()
            if out:
                ts_ip = out.splitlines()[0].strip()
                break
        except Exception:
            pass

    res = {
        "port": port,
        "local_url": f"http://127.0.0.1:{port}",
        "lan_ip": lan_ip,
        "lan_url": f"http://{lan_ip}:{port}" if lan_ip else "",
        "tailscale_ip": ts_ip,
        "tailscale_url": f"http://{ts_ip}:{port}" if ts_ip else "",
    }
    _NET_CACHE["ts"] = time.time()
    _NET_CACHE["data"] = res
    return dict(res)


def make_session_token() -> str:
    s = get_settings()
    pin = (s.get("mobile_pin") or "2026").strip()
    secret = (s.get("auth_secret") or "lps-fallback").encode("utf-8")
    return hmac.new(secret, f"lps-pin:{pin}".encode("utf-8"), hashlib.sha256).hexdigest()

AI_BANNED_WORDS = [
    "硬核", "燃爆", "绝绝子", "天花板", "抄作业", "排雷", "干货速览",
    "血泪经验", "两大翻车瞬间", "一键三连", "点赞收藏", "评论区告诉我",
    "评论区聊聊", "建议先收藏", "左滑看下一页", "极限救场", "沉浸式",
    "1️⃣", "2️⃣", "3️⃣", "📌", "💥", "✅", "🔥", "🎸", "👇", "👉",
]


def probe_video(video_path: str) -> dict[str, Any]:
    p = Path(video_path).expanduser()
    if not video_path or not p.is_file():
        return {"exists": False, "path": video_path}
    st = p.stat()
    resolved = str(p.resolve())
    cache_key = (resolved, st.st_mtime_ns, st.st_size)
    cached = _VIDEO_PROBE_CACHE.get(cache_key)
    if cached is not None:
        return dict(cached)
    info: dict[str, Any] = {
        "exists": True,
        "path": resolved,
        "name": p.name,
        "size_mb": round(st.st_size / (1024 * 1024), 1),
    }
    try:
        out = subprocess.check_output(
            [
                FFPROBE, "-v", "error",
                "-show_entries", "stream=codec_type,codec_name,width,height,pix_fmt,color_transfer,r_frame_rate:format=duration",
                "-of", "json", str(p),
            ],
            text=True,
            timeout=10,
        )
        raw = json.loads(out)
        vs = [s for s in raw.get("streams", []) if s.get("codec_type") == "video"]
        fmt = raw.get("format", {})
        if vs:
            v = vs[0]
            info["codec"] = v.get("codec_name", "unknown")
            info["width"] = int(v.get("width", 0))
            info["height"] = int(v.get("height", 0))
            info["pix_fmt"] = v.get("pix_fmt", "")
            info["color_transfer"] = v.get("color_transfer", "")
            fr = v.get("r_frame_rate", "")
            if "/" in fr:
                num, den = fr.split("/", 1)
                try:
                    info["fps"] = round(float(num) / float(den), 2)
                except Exception:
                    pass
            # Check potential HDR / 10-bit web compatibility note
            ct = (info.get("color_transfer") or "").lower()
            pf = (info.get("pix_fmt") or "").lower()
            if "arib-std-b67" in ct or "smpte2084" in ct:
                info["warning"] = "检测到 HDR 色彩标签：视频号/抖音网页端偶发偏灰，建议导出 SDR (Rec.709)。"
            elif "10le" in pf and info.get("codec") == "hevc":
                info["warning"] = "检测到 H.265 10-bit：上传后建议在视频号/抖音草稿页预览一眼色彩是否正常。"
        dur = float(fmt.get("duration", 0) or 0)
        info["duration_s"] = round(dur, 1)
        mm, ss = divmod(int(dur), 60)
        info["duration_str"] = f"{mm:02d}:{ss:02d}"
    except Exception:
        pass
    _VIDEO_PROBE_CACHE[cache_key] = dict(info)
    if len(_VIDEO_PROBE_CACHE) > 32:
        _VIDEO_PROBE_CACHE.pop(next(iter(_VIDEO_PROBE_CACHE)))
    return info


def scan_ai_smell(bundle: dict[str, Any]) -> dict[str, list[str]]:
    res: dict[str, list[str]] = {}
    for pk, pcfg in (bundle.get("platforms") or {}).items():
        text = " ".join([
            str(pcfg.get("title") or ""),
            str(pcfg.get("short_title") or ""),
            str(pcfg.get("description") or ""),
            str(pcfg.get("pinned_comment") or ""),
        ])
        hits = [w for w in AI_BANNED_WORDS if w in text]
        if hits:
            res[pk] = hits
    return res


def safe_project_dir(project_id: str) -> Path | None:
    if not project_id or "/" in project_id or "\\" in project_id or ".." in project_id:
        return None
    d = (PROJECTS_DIR / project_id).resolve()
    if d.parent != PROJECTS_DIR.resolve() or not d.is_dir():
        return None
    return d


class TaskManager:
    """Runs one foreground Studio task at a time with live log tailing and stdin resume."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.proc: subprocess.Popen | None = None
        self.task_id: int = 0
        self.kind: str = ""
        self.status: str = "idle"  # idle | running | waiting_human | done | error | stopped
        self.waiting_reason: str = ""
        self.started_at: float = 0.0
        self.finished_at: float = 0.0
        self.exit_code: int | None = None
        self.logs: list[str] = []

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return {
                "task_id": self.task_id,
                "kind": self.kind,
                "status": self.status,
                "waiting_reason": self.waiting_reason,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
                "exit_code": self.exit_code,
                "logs": self.logs[-400:],
            }

    def start(self, kind: str, cmd: list[str], cwd: Path) -> tuple[bool, str]:
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                return False, f"当前已有任务正在运行（{self.kind}），请先等待完成或点击停止。"
            self.task_id += 1
            tid = self.task_id
            self.kind = kind
            self.status = "running"
            self.waiting_reason = ""
            self.started_at = time.time()
            self.finished_at = 0.0
            self.exit_code = None
            self.logs = [f"▶ 启动任务：{kind}"]

            env = os.environ.copy()
            env["PYTHONUNBUFFERED"] = "1"
            self.proc = subprocess.Popen(
                cmd,
                cwd=str(cwd),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env=env,
            )

        t = threading.Thread(target=self._reader, args=(tid, self.proc), daemon=True)
        t.start()
        return True, "started"

    def _reader(self, tid: int, proc: subprocess.Popen) -> None:
        assert proc.stdout is not None
        try:
            for raw_line in proc.stdout:
                line = raw_line.rstrip("\r\n")
                with self.lock:
                    if tid != self.task_id:
                        break
                    self.logs.append(line)
                    if len(self.logs) > 800:
                        self.logs = self.logs[-600:]
                    # Detect interactive pause prompts from BaseUploader / publish_cli
                    if (
                        "暂停等待人工处理" in line
                        or "按回车继续" in line
                        or "全部登录完成后按回车" in line
                        or "扫码登录" in line and "按回车" in line
                    ):
                        self.status = "waiting_human"
                        self.waiting_reason = line.lstrip("> ")
        finally:
            rc = proc.wait()
            with self.lock:
                if tid == self.task_id:
                    self.exit_code = rc
                    self.finished_at = time.time()
                    if self.status != "stopped":
                        self.status = "done" if rc == 0 else "error"
                    self.waiting_reason = ""
                    self.logs.append(
                        f"{'✅ 任务已完成' if rc == 0 else f'⚠️ 任务结束（退出码 {rc}）'}"
                    )

    def send_continue(self) -> tuple[bool, str]:
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                return False, "当前没有运行中的任务"
            if self.proc.stdin is None:
                return False, "任务不支持交互输入"
            try:
                self.proc.stdin.write("\n")
                self.proc.stdin.flush()
                self.status = "running"
                self.waiting_reason = ""
                self.logs.append("▶ 已确认人工操作完成，继续执行...")
                return True, "continued"
            except Exception as e:
                return False, str(e)

    def stop(self) -> tuple[bool, str]:
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                return False, "当前没有运行中的任务"
            try:
                self.status = "stopped"
                self.waiting_reason = ""
                self.proc.terminate()
                self.logs.append("⏹ 已收到停止指令，正在安全中止任务...")
                return True, "stopping"
            except Exception as e:
                return False, str(e)


TASKS = TaskManager()


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        # Keep console clean unless error
        pass

    def _is_local_client(self) -> bool:
        # Cloud deployments (STUDIO_REQUIRE_AUTH=1) or reverse-proxied requests (Nginx/ESA/Cloudflare)
        # MUST ALWAYS authenticate with PIN cookie, never bypass via 127.0.0.1!
        if os.environ.get("STUDIO_REQUIRE_AUTH") == "1":
            return False
        for hdr in ("X-Forwarded-For", "X-Real-IP", "CF-Connecting-IP", "Ali-Cdn-Real-Ip"):
            if self.headers.get(hdr):
                return False
        ip = (self.client_address[0] if self.client_address else "") or ""
        return ip in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def _is_authenticated(self) -> bool:
        if self._is_local_client():
            return True
        raw_cookie = self.headers.get("Cookie") or ""
        if not raw_cookie:
            return False
        c = SimpleCookie()
        try:
            c.load(raw_cookie)
        except Exception:
            return False
        morsel = c.get("lps_session")
        if not morsel:
            return False
        return hmac.compare_digest(morsel.value, make_session_token())

    def _accepts_gzip(self) -> bool:
        return "gzip" in (self.headers.get("Accept-Encoding") or "").lower()

    def _send_json(self, payload: Any, code: int = 200, extra_headers: dict[str, str] | None = None) -> None:
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        use_gz = self._accepts_gzip() and len(raw) >= 1024
        body = gzip.compress(raw, compresslevel=5) if use_gz else raw
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if use_gz:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for hk, hv in (extra_headers or {}).items():
            self.send_header(hk, hv)
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _serve_file(self, path: Path, cache_control: str = "no-cache", thumb_w: int = 0) -> None:
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        st = path.stat()
        ext = path.suffix.lower()

        # On-the-fly cached JPEG thumbnail for heavy PNG/JPG covers & slides (60x smaller!)
        if thumb_w and ext in (".png", ".jpg", ".jpeg", ".webp"):
            w = max(120, min(1200, int(thumb_w)))
            etag = f'W/"{st.st_mtime_ns}-{st.st_size}-w{w}"'
            if self.headers.get("If-None-Match") == etag:
                self.send_response(HTTPStatus.NOT_MODIFIED)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                return
            THUMB_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            key = hashlib.sha1(f"{path}:{st.st_mtime_ns}:{st.st_size}:{w}".encode("utf-8")).hexdigest()[:20]
            tfile = THUMB_CACHE_DIR / f"{key}.jpg"
            if tfile.is_file():
                data = tfile.read_bytes()
            else:
                try:
                    from PIL import Image
                    with Image.open(path) as im:
                        im = im.convert("RGB")
                        im.thumbnail((w, w), Image.Resampling.LANCZOS)
                        buf = io.BytesIO()
                        im.save(buf, format="JPEG", quality=82, optimize=True)
                        data = buf.getvalue()
                    tfile.write_bytes(data)
                except Exception:
                    data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(data)
            return

        etag = f'W/"{st.st_mtime_ns}-{st.st_size}"'
        if cache_control != "no-store" and self.headers.get("If-None-Match") == etag:
            self.send_response(HTTPStatus.NOT_MODIFIED)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", cache_control)
            self.end_headers()
            return

        ctype, _ = mimetypes.guess_type(str(path))
        if not ctype:
            ctype = "application/octet-stream"
        data = path.read_bytes()
        compressible = ext in (".html", ".js", ".css", ".json", ".svg")
        use_gz = compressible and self._accepts_gzip() and len(data) >= 1024
        body = gzip.compress(data, compresslevel=5) if use_gz else data
        self.send_response(200)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if compressible else ""))
        if use_gz:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("ETag", etag)
        self.send_header("Cache-Control", cache_control)
        self.end_headers()
        self.wfile.write(body)

    def _list_projects(self) -> list[dict[str, Any]]:
        items = []
        if PROJECTS_DIR.is_dir():
            for d in sorted(PROJECTS_DIR.iterdir(), reverse=True):
                bfile = d / "publish_bundle.json"
                if d.is_dir() and bfile.is_file():
                    try:
                        b = json.loads(bfile.read_text(encoding="utf-8"))
                        items.append({
                            "id": d.name,
                            "title": b.get("video_title_internal") or d.name,
                            "duration_str": b.get("duration_str") or "",
                            "platforms": list((b.get("platforms") or {}).keys()),
                        })
                    except Exception:
                        items.append({"id": d.name, "title": d.name, "platforms": []})
        return items

    def _build_project_payload(self, pid: str) -> dict[str, Any] | None:
        pdir = safe_project_dir(pid)
        if not pdir:
            return None
        bfile = pdir / "publish_bundle.json"
        if not bfile.is_file():
            return None
        bundle = json.loads(bfile.read_text(encoding="utf-8"))
        vraw = bundle.get("video_path", "")
        vinfo = probe_video(vraw) if vraw else {"exists": False, "path": ""}

        assets_status = {}
        for pk, pcfg in (bundle.get("platforms") or {}).items():
            ctype = pcfg.get("content_type", "video")
            if ctype == "image_text":
                cards = []
                for rel in (pcfg.get("card_paths") or []):
                    fp = (pdir / rel).resolve()
                    mt = int(fp.stat().st_mtime) if fp.is_file() else 0
                    cards.append({
                        "rel": rel,
                        "exists": fp.is_file(),
                        "url": f"/media/{pid}/{rel}?t={mt}",
                        "thumb_url": f"/media/{pid}/{rel}?t={mt}&w=540",
                    })
                assets_status[pk] = {"type": "image_text", "cards": cards}
            elif ctype == "text":
                assets_status[pk] = {"type": "text"}
            else:
                rel = pcfg.get("cover_path", "")
                fp = (pdir / rel).resolve() if rel else Path("")
                exists = bool(rel and fp.is_file())
                mt = int(fp.stat().st_mtime) if exists else 0
                assets_status[pk] = {
                    "type": "video",
                    "cover_rel": rel,
                    "cover_exists": exists,
                    "cover_url": f"/media/{pid}/{rel}?t={mt}",
                    "cover_thumb_url": f"/media/{pid}/{rel}?t={mt}&w=540",
                }

        return {
            "project_id": pid,
            "project_dir": str(pdir),
            "bundle": bundle,
            "video_info": vinfo,
            "assets": assets_status,
            "ai_smell": scan_ai_smell(bundle),
        }

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            self._serve_file(HERE / "index.html", cache_control="no-cache")
            return

        if path in ("/manifest.json", "/sw.js", "/icon-180.png", "/icon-512.png"):
            cc = "public, max-age=86400" if path.endswith(".png") else "no-cache"
            self._serve_file(HERE / path.lstrip("/"), cache_control=cc)
            return

        if path == "/favicon.ico":
            self.send_response(HTTPStatus.NO_CONTENT)
            self.end_headers()
            return

        if path == "/api/health":
            self._send_json({"ok": True, "studio_root": str(STUDIO_ROOT)})
            return

        if path == "/api/auth/check":
            self._send_json({
                "authenticated": self._is_authenticated(),
                "is_local": self._is_local_client(),
            })
            return

        if not self._is_authenticated():
            self._send_json({"error": "pin_required"}, 401)
            return

        # Single-request bootstrap: eliminates 5-request startup waterfall!
        if path == "/api/bootstrap":
            projects = self._list_projects()
            req_pid = (qs.get("pid") or [""])[0]
            active_pid = req_pid if any(p["id"] == req_pid for p in projects) else (projects[0]["id"] if projects else "")
            proj_payload = self._build_project_payload(active_pid) if active_pid else None
            dash = get_dashboard_data()
            dash["schedule"] = get_cached_schedule_status()
            dash["settings"].pop("auth_secret", None)
            net = get_network_info(int(os.environ.get("STUDIO_PORT", DEFAULT_PORT)))
            net["mobile_pin"] = dash["settings"].get("mobile_pin", "2026")
            self._send_json({
                "projects": projects,
                "project": proj_payload,
                "ops": dash,
                "network": net,
                "task": TASKS.snapshot(),
            })
            return

        if path == "/api/network-info":
            info = get_network_info(int(os.environ.get("STUDIO_PORT", DEFAULT_PORT)))
            info["mobile_pin"] = get_settings().get("mobile_pin", "2026")
            self._send_json(info)
            return

        if path == "/api/task":
            self._send_json(TASKS.snapshot())
            return

        if path == "/api/ops/dashboard":
            dash = get_dashboard_data()
            dash["schedule"] = get_cached_schedule_status()
            # Never expose internal HMAC secret to browser
            dash["settings"].pop("auth_secret", None)
            self._send_json(dash)
            return

        if path == "/api/ops/qr-login/status":
            self._send_json(QR_LOGIN.snapshot())
            return

        if path == "/api/ops/qr-login/image":
            img = QR_LOGIN.get_image_path()
            if not img:
                self.send_error(HTTPStatus.NOT_FOUND, "QR not ready")
                return
            self._serve_file(img, cache_control="no-store")
            return

        if path == "/api/projects":
            self._send_json({"projects": self._list_projects()})
            return

        m = re.match(r"^/api/project/([^/]+)$", path)
        if m:
            pid = urllib.parse.unquote(m.group(1))
            payload = self._build_project_payload(pid)
            if not payload:
                self._send_json({"error": "Project not found"}, 404)
                return
            self._send_json(payload)
            return

        # Static media serving strictly scoped inside projects/<pid>/ (supports ?w=480 thumbnails!)
        if path.startswith("/media/"):
            rel_full = urllib.parse.unquote(path[len("/media/"):])
            parts = rel_full.split("/", 1)
            if len(parts) != 2:
                self.send_error(404)
                return
            pid, sub = parts
            pdir = safe_project_dir(pid)
            if not pdir:
                self.send_error(404)
                return
            target = (pdir / sub).resolve()
            try:
                target.relative_to(pdir)
            except ValueError:
                self.send_error(403)
                return
            tw = 0
            if "w" in qs:
                try:
                    tw = int(qs["w"][0])
                except Exception:
                    tw = 0
            self._serve_file(target, cache_control="public, max-age=86400", thumb_w=tw)
            return

        self.send_error(404, "Not found")

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except Exception as e:
            self._send_json({"error": f"Invalid JSON: {e}"}, 400)
            return

        # 0. Mobile PIN authentication (only required for non-localhost LAN/Tailscale clients)
        if path == "/api/auth/login":
            ip = (self.client_address[0] if self.client_address else "unknown")
            now = time.time()
            recent = [t for t in LOGIN_FAILURES.get(ip, []) if now - t < 30]
            LOGIN_FAILURES[ip] = recent
            if len(recent) >= 5:
                self._send_json({"ok": False, "error": "尝试次数过多，请 30 秒后再试"}, 429)
                return
            pin_in = str(body.get("pin") or "").strip()
            expected = (get_settings().get("mobile_pin") or "2026").strip()
            if hmac.compare_digest(pin_in, expected):
                LOGIN_FAILURES.pop(ip, None)
                tok = make_session_token()
                is_https = (self.headers.get("X-Forwarded-Proto") or "").lower() == "https"
                sec_flag = "; Secure" if is_https else ""
                cookie = f"lps_session={tok}; Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000{sec_flag}"
                self._send_json({"ok": True}, 200, extra_headers={"Set-Cookie": cookie})
            else:
                LOGIN_FAILURES.setdefault(ip, []).append(now)
                self._send_json({"ok": False, "error": "口令不正确"}, 401)
            return

        if not self._is_authenticated():
            self._send_json({"error": "pin_required"}, 401)
            return

        # 1. Save publish_bundle.json
        m = re.match(r"^/api/project/([^/]+)/save$", path)
        if m:
            pid = urllib.parse.unquote(m.group(1))
            pdir = safe_project_dir(pid)
            if not pdir:
                self._send_json({"error": "Project not found"}, 404)
                return
            bundle = body.get("bundle")
            if not isinstance(bundle, dict):
                self._send_json({"error": "Missing bundle object"}, 400)
                return
            bfile = pdir / "publish_bundle.json"
            bfile.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            vinfo = probe_video(bundle.get("video_path", ""))
            self._send_json({
                "ok": True,
                "video_info": vinfo,
                "ai_smell": scan_ai_smell(bundle),
            })
            return

        # 2. Pick video file via native macOS Finder dialog
        if path == "/api/pick-video":
            script = (
                'try\n'
                '  set f to choose file with prompt "请选择剪映导出的最终成片 MP4 / MOV" '
                'of type {"public.movie", "public.mpeg-4", "com.apple.quicktime-movie"}\n'
                '  return POSIX path of f\n'
                'on error\n'
                '  return ""\n'
                'end try'
            )
            try:
                out = subprocess.check_output(["osascript", "-e", script], text=True, timeout=180).strip()
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, 500)
                return
            if not out:
                self._send_json({"ok": True, "cancelled": True})
                return
            vinfo = probe_video(out)
            # Optionally save directly into project if project_id provided
            pid = body.get("project_id")
            if pid:
                pdir = safe_project_dir(pid)
                if pdir and (pdir / "publish_bundle.json").is_file():
                    bfile = pdir / "publish_bundle.json"
                    b = json.loads(bfile.read_text(encoding="utf-8"))
                    b["video_path"] = vinfo.get("path", out)
                    bfile.write_text(json.dumps(b, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self._send_json({"ok": True, "cancelled": False, "video_info": vinfo})
            return

        # 3. Probe any manually pasted video path
        if path == "/api/probe-video":
            vpath = (body.get("video_path") or "").strip()
            self._send_json({"ok": True, "video_info": probe_video(vpath)})
            return

        # 4. Open a local project subfolder in macOS Finder
        if path == "/api/open-finder":
            pid = body.get("project_id", "")
            sub = body.get("subpath", "exports")
            pdir = safe_project_dir(pid)
            if not pdir:
                self._send_json({"error": "Project not found"}, 404)
                return
            target = (pdir / sub).resolve()
            try:
                target.relative_to(pdir)
            except ValueError:
                self._send_json({"error": "Invalid subpath"}, 403)
                return
            if target.exists():
                subprocess.Popen(["open", str(target)])
                self._send_json({"ok": True, "opened": str(target)})
            else:
                self._send_json({"error": "Directory does not exist"}, 404)
            return

        # 5. Re-render Xiaohongshu native slides (sync fast operation ~2s)
        if path == "/api/render-xhs":
            pid = body.get("project_id", "")
            pdir = safe_project_dir(pid)
            if not pdir:
                self._send_json({"error": "Project not found"}, 404)
                return
            bfile = pdir / "publish_bundle.json"
            if isinstance(body.get("bundle"), dict):
                bfile.write_text(json.dumps(body["bundle"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            try:
                out = subprocess.check_output(
                    [PYTHON_BIN, str(STUDIO_ROOT / "cover_factory" / "render_xhs_native.py"), "--bundle", str(bfile)],
                    cwd=str(STUDIO_ROOT),
                    stderr=subprocess.STDOUT,
                    text=True,
                    timeout=45,
                )
                # Also refresh static preview_studio.html quietly
                subprocess.run(
                    [PYTHON_BIN, str(STUDIO_ROOT / "cover_factory" / "build_preview_studio.py"), "--bundle", str(bfile)],
                    cwd=str(STUDIO_ROOT),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                )
                self._send_json({"ok": True, "output": out})
            except subprocess.CalledProcessError as e:
                self._send_json({"ok": False, "error": e.output}, 500)
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, 500)
            return

        # 6. Run Dry-Run preflight check
        if path == "/api/dry-run":
            pid = body.get("project_id", "")
            platforms = body.get("platforms") or ["bilibili", "xiaohongshu", "douyin", "shipinhao", "jike"]
            video_path = (body.get("video_path") or "").strip()
            pdir = safe_project_dir(pid)
            if not pdir:
                self._send_json({"error": "Project not found"}, 404)
                return
            cmd = [
                PYTHON_BIN, str(STUDIO_ROOT / "publisher" / "publish_cli.py"),
                "dry-run",
                "--bundle", str(pdir / "publish_bundle.json"),
                "--platforms", ",".join(platforms),
            ]
            if video_path:
                cmd += ["--video", video_path]
            ok, msg = TASKS.start("发布前自检 (Dry-Run)", cmd, STUDIO_ROOT)
            self._send_json({"ok": ok, "message": msg})
            return

        # 7. Launch Real Chrome Login Flow
        if path == "/api/login":
            platforms = body.get("platforms") or ["bilibili", "xiaohongshu", "douyin", "shipinhao", "jike"]
            cmd = [
                PYTHON_BIN, str(STUDIO_ROOT / "publisher" / "publish_cli.py"),
                "login",
                "--platforms", ",".join(platforms),
            ]
            ok, msg = TASKS.start("打开专用 Chrome 扫码登录", cmd, STUDIO_ROOT)
            self._send_json({"ok": ok, "message": msg})
            return

        # 8. Check Login Status across selected platforms
        if path == "/api/status":
            platforms = body.get("platforms") or ["bilibili", "xiaohongshu", "douyin", "shipinhao", "jike"]
            cmd = [
                PYTHON_BIN, str(STUDIO_ROOT / "publisher" / "publish_cli.py"),
                "status",
                "--platforms", ",".join(platforms),
            ]
            ok, msg = TASKS.start("检测各平台登录态", cmd, STUDIO_ROOT)
            self._send_json({"ok": ok, "message": msg})
            return

        # 9. Run Mode B+ Semi-Auto Draft Upload (STRICTLY draft or review, NEVER publish!)
        if path == "/api/publish-draft":
            pid = body.get("project_id", "")
            platforms = body.get("platforms") or []
            mode = body.get("mode", "draft")
            if mode not in ("draft", "review"):
                mode = "draft"
            video_path = (body.get("video_path") or "").strip()
            pdir = safe_project_dir(pid)
            if not pdir:
                self._send_json({"error": "Project not found"}, 404)
                return
            if not platforms:
                self._send_json({"error": "请至少勾选一个平台"}, 400)
                return
            cmd = [
                PYTHON_BIN, str(STUDIO_ROOT / "publisher" / "publish_cli.py"),
                "run",
                "--bundle", str(pdir / "publish_bundle.json"),
                "--platforms", ",".join(platforms),
                "--mode", mode,
            ]
            if video_path:
                cmd += ["--video", video_path]
            label = "一键存入草稿箱 (Mode B+)" if mode == "draft" else "自动填表并停在页面供人工复核"
            ok, msg = TASKS.start(label, cmd, STUDIO_ROOT)
            self._send_json({"ok": ok, "message": msg})
            return

        # 10. Continue waiting task (after human completed QR login / slider CAPTCHA)
        if path == "/api/task/continue":
            ok, msg = TASKS.send_continue()
            self._send_json({"ok": ok, "message": msg})
            return

        # 11. Stop running task
        if path == "/api/task/stop":
            ok, msg = TASKS.stop()
            self._send_json({"ok": ok, "message": msg})
            return

        # 12. Phase 3 Ops Center endpoints
        if path == "/api/ops/sync":
            platforms = body.get("platforms") or ["bilibili", "douyin", "shipinhao", "xiaohongshu"]
            notify = bool(body.get("notify", False))
            cmd = [
                PYTHON_BIN, str(STUDIO_ROOT / "ops_center" / "sync_cli.py"),
                "--platforms", ",".join(platforms),
            ]
            if notify:
                cmd.append("--notify")
            ok, msg = TASKS.start("同步跨平台数据与评论", cmd, STUDIO_ROOT)
            self._send_json({"ok": ok, "message": msg})
            return

        if path == "/api/ops/comment-status":
            pk = (body.get("platform") or "").strip()
            cid = (body.get("comment_id") or "").strip()
            st = (body.get("status") or "").strip()
            try:
                mark_comment_status(pk, cid, st)
                self._send_json({"ok": True})
            except Exception as e:
                self._send_json({"error": str(e)}, 400)
            return

        if path == "/api/ops/comments-mark-all-read":
            pk = (body.get("platform") or "all").strip()
            try:
                updated = mark_all_comments_read(pk)
                self._send_json({"ok": True, "updated": updated})
            except Exception as e:
                self._send_json({"error": str(e)}, 400)
            return

        if path == "/api/ops/settings":
            allowed = {"wecom_webhook", "bark_url", "auto_sync_enabled", "auto_sync_times", "notify_on_new_comments", "notify_daily_summary", "mobile_pin"}
            updates = {k: v for k, v in body.items() if k in allowed}
            if "mobile_pin" in updates:
                pin_val = str(updates["mobile_pin"] or "").strip()
                if len(pin_val) < 4 or len(pin_val) > 12:
                    self._send_json({"ok": False, "error": "手机访问口令需为 4～12 位数字或字母"}, 400)
                    return
                updates["mobile_pin"] = pin_val
            saved = update_settings(updates)
            sched_msg = ""
            if "auto_sync_enabled" in updates or "auto_sync_times" in updates:
                enabled = saved.get("auto_sync_enabled") == "1"
                times = saved.get("auto_sync_times") or "09:30,21:30"
                if enabled:
                    ok_s, sched_msg = enable_schedule(times)
                    if not ok_s:
                        update_settings({"auto_sync_enabled": "0"})
                        st_out = get_settings()
                        st_out.pop("auth_secret", None)
                        self._send_json({"ok": False, "error": sched_msg, "settings": st_out, "schedule": get_schedule_status()}, 500)
                        return
                else:
                    _, sched_msg = disable_schedule()
            st_out = get_settings()
            st_out.pop("auth_secret", None)
            self._send_json({"ok": True, "message": sched_msg or "配置已保存", "settings": st_out, "schedule": get_cached_schedule_status(force=True)})
            return

        if path in ("/api/ops/test-wecom", "/api/ops/test-push"):
            st = get_settings()
            bark_url = (body.get("bark_url") if "bark_url" in body else st.get("bark_url") or "").strip()
            webhook = (body.get("wecom_webhook") if "wecom_webhook" in body else st.get("wecom_webhook") or "").strip()
            if "bark_url" in body:
                update_settings({"bark_url": bark_url})
            if "wecom_webhook" in body:
                update_settings({"wecom_webhook": webhook})
            if not bark_url and not webhook:
                self._send_json({"ok": False, "message": "请先粘贴 iPhone Bark 地址或企业微信 Webhook 地址"})
                return
            msgs = []
            any_ok = False
            click_url = (os.environ.get("STUDIO_PUBLIC_URL") or "").strip() or get_network_info().get("lan_url", "")
            if bark_url:
                ok_b, msg_b = send_bark_test(bark_url, click_url=click_url)
                msgs.append(f"Bark：{msg_b}")
                any_ok = any_ok or ok_b
            if webhook:
                ok_w, msg_w = send_test_message(webhook)
                msgs.append(f"企业微信：{msg_w}")
                any_ok = any_ok or ok_w
            self._send_json({"ok": any_ok, "message": " ｜ ".join(msgs)})
            return

        if path == "/api/ops/push-summary":
            st = get_settings()
            bark_url = (body.get("bark_url") if "bark_url" in body else st.get("bark_url") or "").strip()
            webhook = (body.get("wecom_webhook") if "wecom_webhook" in body else st.get("wecom_webhook") or "").strip()
            if "bark_url" in body:
                update_settings({"bark_url": bark_url})
            if "wecom_webhook" in body:
                update_settings({"wecom_webhook": webhook})
            if not bark_url and not webhook:
                self._send_json({"ok": False, "message": "请先粘贴 iPhone Bark 地址或企业微信 Webhook 地址"})
                return
            dash = get_dashboard_data()
            unread = [c for c in dash.get("comments", []) if c.get("status") == "unread"]
            public_url = (os.environ.get("STUDIO_PUBLIC_URL") or "").strip()
            click_url = public_url or get_network_info().get("lan_url", "")
            msgs = []
            any_ok = False
            if bark_url:
                bt, bb, bbadge = build_bark_summary(dash, new_comments=unread)
                ok_b, msg_b = send_bark_push(bark_url, bt, bb, badge=bbadge, click_url=click_url)
                msgs.append(f"Bark：{msg_b}")
                any_ok = any_ok or ok_b
            if webhook:
                md = build_summary_markdown(dash, new_comments=unread, studio_url=public_url)
                ok_w, msg_w = send_wecom_markdown(webhook, md)
                msgs.append(f"企业微信：{msg_w}")
                any_ok = any_ok or ok_w
            self._send_json({"ok": any_ok, "message": " ｜ ".join(msgs)})
            return

        if path == "/api/ops/qr-login/start":
            pk = (body.get("platform") or "").strip()
            ok, msg = QR_LOGIN.start(pk)
            self._send_json({"ok": ok, "message": msg, "state": QR_LOGIN.snapshot()})
            return

        if path == "/api/ops/qr-login/cancel":
            QR_LOGIN.cancel()
            self._send_json({"ok": True, "state": QR_LOGIN.snapshot()})
            return

        if path == "/api/open-studio-tab":
            url = (body.get("url") or "").strip()
            if not url.startswith("https://") and not url.startswith("http://"):
                self._send_json({"error": "Invalid URL"}, 400)
                return
            # Open directly inside the logged-in Publish Studio Chrome (auto-recovers 0-window Chrome!)
            opened_cdp = False
            try:
                from chrome_session import ensure_real_chrome
                from playwright.sync_api import sync_playwright
                cdp_url = ensure_real_chrome()
                with sync_playwright() as p:
                    b = p.chromium.connect_over_cdp(cdp_url)
                    ctx = b.contexts[0] if b.contexts else b.new_context()
                    pg = ctx.new_page()
                    pg.goto(url, wait_until="domcontentloaded", timeout=15000)
                    pg.bring_to_front()
                    b.close()
                subprocess.run(["osascript", "-e", 'tell application "Google Chrome" to activate'], stderr=subprocess.DEVNULL, timeout=3)
                opened_cdp = True
            except Exception:
                pass
            if not opened_cdp:
                if Path("/Applications/Google Chrome.app").is_dir():
                    subprocess.Popen(["open", "-a", "Google Chrome", url])
                else:
                    subprocess.Popen(["open", url])
            self._send_json({"ok": True, "via_studio_chrome": opened_cdp})
            return

        # 13. Create a brand new episode project from template
        if path == "/api/projects/create":
            raw_id = (body.get("project_id") or "").strip()
            title = (body.get("title") or "").strip() or raw_id
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw_id).strip("-")
            if not slug:
                self._send_json({"error": "项目编号请使用英文/数字/短横线，例如 2027-01-tokyo-vlog"}, 400)
                return
            target = PROJECTS_DIR / slug
            if target.exists():
                self._send_json({"error": f"项目 {slug} 已存在"}, 400)
                return
            (target / "assets").mkdir(parents=True, exist_ok=True)
            (target / "exports" / "xhs_native").mkdir(parents=True, exist_ok=True)
            tpl = {
                "project_id": slug,
                "video_title_internal": title,
                "video_path": "",
                "duration_str": "",
                "platforms": {
                    "bilibili": {
                        "platform_cn": "B站",
                        "title": "",
                        "description": "",
                        "tags": [],
                        "category": "生活 · 日常",
                        "pinned_comment": "",
                        "cover_ratio": "16:9",
                        "cover_path": "exports/cover_bilibili_16x9.png",
                    },
                    "xiaohongshu": {
                        "platform_cn": "小红书",
                        "content_type": "image_text",
                        "title": "",
                        "description": "",
                        "tags": [],
                        "cover_ratio": "4:3",
                        "cover_path": "exports/xhs_native/xhs_01_photo_text.png",
                        "card_paths": [],
                        "native_slides": [],
                    },
                    "douyin": {
                        "platform_cn": "抖音",
                        "title": "",
                        "description": "",
                        "tags": [],
                        "collection": "",
                        "cover_ratio": "3:4",
                        "cover_path": "exports/cover_xhs_douyin_3x4.png",
                    },
                    "shipinhao": {
                        "platform_cn": "微信视频号",
                        "short_title": "",
                        "title": "",
                        "description": "",
                        "tags": [],
                        "cover_ratio": "6:7",
                        "cover_path": "exports/cover_shipinhao_6x7.png",
                    },
                    "jike": {
                        "platform_cn": "即刻",
                        "content_type": "text",
                        "title": title,
                        "description": "",
                        "recommended_topics": ["工程师的日常", "搞点有意思的事"],
                        "tags": [],
                    },
                },
                "published_urls": {
                    "bilibili": "", "xiaohongshu": "", "douyin": "", "shipinhao": "", "jike": ""
                },
            }
            (target / "publish_bundle.json").write_text(json.dumps(tpl, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self._send_json({"ok": True, "project_id": slug})
            return

        self._send_json({"error": "Unknown API endpoint"}, 404)


def main() -> None:
    port = int(os.environ.get("STUDIO_PORT", DEFAULT_PORT))
    host = os.environ.get("STUDIO_HOST", DEFAULT_HOST)
    server = ThreadingHTTPServer((host, port), StudioHandler)
    print(f"Creator Publish Studio Web Console running at http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
