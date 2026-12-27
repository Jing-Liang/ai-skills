#!/usr/bin/env python3
"""
Read-Only Low-Frequency Official Creator Center Collectors (Phase 3).

Anti-Risk-Control Design:
  - Strictly passive observation of official Creator Center XHR responses while
    visiting your own creator dashboards in your real persistent Chrome profile.
  - Serial execution with gentle human-paced waits (no parallel bursts, no public scrapers).
  - Never attempts to bypass login screens or CAPTCHAs; cleanly reports `needs_login`.
  - Uses one temporary tab and closes it cleanly when done.
"""
from __future__ import annotations

import json
import random
import time
from datetime import datetime
from typing import Any


def fmt_ts(ts_val: Any) -> str:
    if not ts_val:
        return ""
    if isinstance(ts_val, str):
        s = ts_val.strip()
        if s.isdigit():
            ts_val = int(s)
        else:
            return s.replace("发布于", "").strip()
    try:
        iv = int(float(ts_val))
        if iv > 10_000_000_000:  # milliseconds
            iv //= 1000
        return datetime.fromtimestamp(iv).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return ""


def _is_login_url(url: str) -> bool:
    u = (url or "").lower().rstrip("/")
    if u == "https://creator.douyin.com":
        return True
    return any(k in u for k in ("login", "passport", "signin", "qrcode", "redirectreason=401"))


def _safe_goto(page, url: str, timeout: int = 22000) -> None:
    """
    Navigate resiliently on SPA creator centers:
    Use `domcontentloaded` first; if a slow third-party script stalls `domcontentloaded`
    after the document already committed, fall back cleanly instead of aborting the whole platform.
    """
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=timeout)
    except Exception:
        cur = (page.url or "").lower()
        host = url.split("/")[2].lower() if "://" in url else ""
        if host and host in cur:
            return
        # One clean retry with `commit` so slow sub-resources never cause false timeouts
        page.goto(url, wait_until="commit", timeout=timeout)


def _wait_until(page, predicate, max_ms: int = 7500, step_ms: int = 450, min_ms: int = 1600) -> None:
    """Wait patiently until predicate() becomes truthy (up to max_ms), fast when ready."""
    elapsed = 0
    while elapsed < max_ms:
        page.wait_for_timeout(step_ms)
        elapsed += step_ms
        if elapsed >= min_ms:
            try:
                if predicate():
                    page.wait_for_timeout(400)
                    return
            except Exception:
                pass


# ==============================================================================
# 1. B站 (Bilibili)
# ==============================================================================
def collect_bilibili(ctx, page) -> dict[str, Any]:
    works_raw: list[dict] = []
    comments_raw: list[dict] = []

    def _on_resp(resp):
        try:
            if not (200 <= resp.status < 300):
                return
            u = resp.url
            if "member.bilibili.com/x/web/archives" in u:
                d = resp.json().get("data") or {}
                lst = d.get("arc_audits") or d.get("archives") or []
                if len(lst) > len(works_raw):
                    works_raw[:] = lst
            elif "api.bilibili.com/x/v2/reply/up/fulllist" in u:
                d = resp.json().get("data") or {}
                lst = d.get("list") or []
                if len(lst) > len(comments_raw):
                    comments_raw[:] = lst
        except Exception:
            pass

    ctx.on("response", _on_resp)
    try:
        # Visiting comment/article triggers BOTH x/web/archives (20 pubed works) AND reply/up/fulllist!
        _safe_goto(page, "https://member.bilibili.com/platform/comment/article", timeout=22000)
        _wait_until(page, lambda: _is_login_url(page.url) or (len(works_raw) > 0 and len(comments_raw) > 0), max_ms=8000, min_ms=2200)
        if _is_login_url(page.url):
            return {"status": "needs_login", "works": [], "comments": [], "note": "B站未登录，请先点「B站扫码」登录"}
        if not works_raw:
            _safe_goto(page, "https://member.bilibili.com/platform/upload-manager/article", timeout=22000)
            _wait_until(page, lambda: len(works_raw) > 0, max_ms=7000, min_ms=2000)
    finally:
        ctx.remove_listener("response", _on_resp)

    works: list[dict[str, Any]] = []
    seen_w = set()
    for it in works_raw:
        arc = it.get("Archive") if isinstance(it.get("Archive"), dict) else it
        st = it.get("stat") if isinstance(it.get("stat"), dict) else {}
        bvid = str(arc.get("bvid") or arc.get("aid") or "").strip()
        if not bvid or bvid in seen_w:
            continue
        seen_w.add(bvid)
        cover = str(arc.get("cover") or "")
        if cover.startswith("http://"):
            cover = "https://" + cover[7:]
        works.append({
            "work_id": bvid,
            "title": str(arc.get("title") or "").strip(),
            "url": f"https://www.bilibili.com/video/{bvid}" if bvid.startswith("BV") else "https://member.bilibili.com/platform/upload-manager/article",
            "cover_url": cover,
            "publish_time": fmt_ts(arc.get("ptime") or arc.get("ctime")),
            "views": int(st.get("view") or 0),
            "likes": int(st.get("like") or 0),
            "comments_count": int(st.get("reply") or 0),
            "collects": int(st.get("favorite") or 0),
            "shares": int(st.get("share") or 0),
        })

    comments: list[dict[str, Any]] = []
    for c in comments_raw:
        rpid = str(c.get("rpid") or "").strip()
        if not rpid:
            continue
        member = c.get("member") if isinstance(c.get("member"), dict) else {}
        content = c.get("content") if isinstance(c.get("content"), dict) else {}
        msg = str(content.get("message") or c.get("message") or "").strip()
        if not msg:
            continue
        comments.append({
            "comment_id": rpid,
            "work_id": str(c.get("bvid") or c.get("oid") or ""),
            "work_title": str(c.get("title") or "").strip(),
            "author": str(member.get("uname") or c.get("replier") or "B站用户").strip(),
            "content": msg,
            "comment_time": fmt_ts(c.get("ctime")),
            "likes": int(c.get("like") or 0),
            "reply_url": "https://member.bilibili.com/platform/comment/article",
        })

    return {"status": "ok", "works": works, "comments": comments, "note": f"已同步 {len(works)} 个视频、{len(comments)} 条最近评论"}


# ==============================================================================
# 2. 抖音 (Douyin)
# ==============================================================================
def collect_douyin(ctx, page) -> dict[str, Any]:
    works_raw: list[dict] = []
    item_info_map: dict[str, dict] = {}
    comments_raw: list[tuple[str, dict]] = []
    active_work_title = [""]

    def _on_resp(resp):
        try:
            if not (200 <= resp.status < 300):
                return
            u = resp.url
            if "creator/pc/work_list" in u or "creator/pc/work_search" in u:
                lst = resp.json().get("aweme_list") or []
                if len(lst) >= len(works_raw):
                    works_raw[:] = lst
            elif "aweme/v1/creator/item/list" in u:
                for it in (resp.json().get("item_info_list") or []):
                    pid = str(it.get("item_id_plain") or it.get("item_id") or "")
                    if pid:
                        item_info_map[pid] = it
            elif "comment/list" in u:
                d = resp.json()
                cl = d.get("comments") or d.get("comment_info_list") or []
                for cm in cl:
                    comments_raw.append((active_work_title[0], cm))
        except Exception:
            pass

    ctx.on("response", _on_resp)
    try:
        _safe_goto(page, "https://creator.douyin.com/creator-micro/content/manage", timeout=24000)
        _wait_until(page, lambda: _is_login_url(page.url) or len(works_raw) > 0, max_ms=8500, min_ms=2500)
        if _is_login_url(page.url):
            return {"status": "needs_login", "works": [], "comments": [], "note": "抖音未登录，请先点「抖音扫码」登录"}

        # Visit interactive comment page (auto-loads recent works & latest work's comments)
        _safe_goto(page, "https://creator.douyin.com/creator-micro/interactive/comment", timeout=24000)
        _wait_until(page, lambda: len(comments_raw) > 0, max_ms=7000, min_ms=2600)
    finally:
        ctx.remove_listener("response", _on_resp)

    works: list[dict[str, Any]] = []
    seen_w = set()
    for it in works_raw:
        wid = str(it.get("aweme_id") or it.get("item_id") or "").strip()
        if not wid or wid in seen_w:
            continue
        seen_w.add(wid)
        st = it.get("statistics") if isinstance(it.get("statistics"), dict) else {}
        cov = it.get("Cover") if isinstance(it.get("Cover"), dict) else {}
        cov_urls = cov.get("url_list") or []
        title = str(it.get("item_title") or it.get("desc") or "").strip()
        # Keep first clean line / 70 chars as display title
        if len(title) > 72:
            title = title[:70] + "…"
        url = str(it.get("share_url") or "").split("?")[0]
        if not url and wid.isdigit():
            url = f"https://www.douyin.com/video/{wid}"
        works.append({
            "work_id": wid,
            "title": title,
            "url": url or "https://creator.douyin.com/creator-micro/content/manage",
            "cover_url": str(cov_urls[0]) if cov_urls else "",
            "publish_time": fmt_ts(it.get("create_time")),
            "views": int(st.get("play_count") or 0),
            "likes": int(st.get("digg_count") or 0),
            "comments_count": int(st.get("comment_count") or 0),
            "collects": int(st.get("collect_count") or 0),
            "shares": int(st.get("share_count") or 0),
        })

    # Merge any newly published item from item_info_map not yet in work_list
    for pid, meta in item_info_map.items():
        if pid not in seen_w:
            seen_w.add(pid)
            works.insert(0, {
                "work_id": pid,
                "title": str(meta.get("title") or meta.get("desc") or f"抖音作品 {pid}")[:72],
                "url": str(meta.get("item_link") or "").split("?")[0] or f"https://www.douyin.com/video/{pid}",
                "cover_url": str(meta.get("cover_image_url") or ""),
                "publish_time": fmt_ts(meta.get("create_time")),
                "views": 0,
                "likes": 0,
                "comments_count": int(meta.get("comment_count") or 0),
                "collects": 0,
                "shares": 0,
            })

    work_title_by_id = {w["work_id"]: w["title"] for w in works}
    comments: list[dict[str, Any]] = []
    seen_c = set()
    for wt, cm in comments_raw:
        cid = str(cm.get("cid") or cm.get("comment_id") or "").strip()
        if not cid or cid in seen_c:
            continue
        seen_c.add(cid)
        user = cm.get("user") or cm.get("user_info") or {}
        text = str(cm.get("text") or cm.get("content") or "").strip()
        if not text:
            continue
        wid = str(cm.get("aweme_id") or cm.get("item_id") or "")
        comments.append({
            "comment_id": cid,
            "work_id": wid,
            "work_title": wt or work_title_by_id.get(wid, ""),
            "author": str(user.get("nickname") or user.get("screen_name") or "抖音用户").strip(),
            "content": text,
            "comment_time": fmt_ts(cm.get("create_time")),
            "likes": int(cm.get("digg_count") or cm.get("like_count") or 0),
            "reply_url": "https://creator.douyin.com/creator-micro/interactive/comment",
        })

    return {"status": "ok", "works": works, "comments": comments, "note": f"已同步 {len(works)} 个视频、{len(comments)} 条最近评论"}


# ==============================================================================
# 3. 微信视频号 (WeChat Channels)
# ==============================================================================
def collect_shipinhao(ctx, page) -> dict[str, Any]:
    posts_raw: list[dict] = []
    comments_raw: list[dict] = []

    def _on_resp(resp):
        try:
            if not (200 <= resp.status < 300):
                return
            u = resp.url
            if "mmfinderassistant-bin/post/post_list" in u:
                lst = (resp.json().get("data") or {}).get("list") or []
                if len(lst) > len(posts_raw):
                    posts_raw[:] = lst
            elif "mmfinderassistant-bin/comment/comment_list" in u or "mmfinderassistant-bin/comment/" in u:
                d = resp.json().get("data") or {}
                lst = d.get("comment") or d.get("commentList") or d.get("list") or []
                if isinstance(lst, list) and len(lst) > len(comments_raw):
                    comments_raw[:] = lst
        except Exception:
            pass

    ctx.on("response", _on_resp)
    try:
        _safe_goto(page, "https://channels.weixin.qq.com/platform/post/list", timeout=24000)
        _wait_until(page, lambda: _is_login_url(page.url) or len(posts_raw) > 0, max_ms=9000, min_ms=2800)
        if _is_login_url(page.url):
            return {"status": "needs_login", "works": [], "comments": [], "note": "微信视频号未登录，请点「微信视频号扫码」登录"}

        _safe_goto(page, "https://channels.weixin.qq.com/platform/comment", timeout=24000)
        _wait_until(page, lambda: len(comments_raw) > 0, max_ms=6000, min_ms=2600)
    finally:
        ctx.remove_listener("response", _on_resp)

    works: list[dict[str, Any]] = []
    embedded_comments: list[dict[str, Any]] = []
    seen_w = set()
    for it in posts_raw:
        wid = str(it.get("objectId") or "").strip()
        if not wid or wid in seen_w:
            continue
        seen_w.add(wid)
        desc_obj = it.get("desc") if isinstance(it.get("desc"), dict) else {}
        short_list = desc_obj.get("shortTitle") or []
        short_t = ""
        if isinstance(short_list, list) and short_list and isinstance(short_list[0], dict):
            short_t = str(short_list[0].get("shortTitle") or "").strip()
        raw_desc = str(desc_obj.get("description") or "").strip()
        title = short_t or (raw_desc.splitlines()[0][:65] if raw_desc else f"视频号作品")
        media = desc_obj.get("media") or []
        cover = ""
        if isinstance(media, list) and media and isinstance(media[0], dict):
            cover = str(media[0].get("coverUrl") or media[0].get("thumbUrl") or "")

        works.append({
            "work_id": wid,
            "title": title,
            "url": "https://channels.weixin.qq.com/platform/post/list",
            "cover_url": cover,
            "publish_time": fmt_ts(it.get("createTime")),
            "views": int(it.get("readCount") or 0),
            "likes": int(it.get("likeCount") or 0),
            "comments_count": int(it.get("commentCount") or 0),
            "collects": int(it.get("favCount") or 0),
            "shares": int(it.get("forwardCount") or 0),
        })

        for c in (it.get("commentList") or []):
            cid = str(c.get("commentId") or c.get("id") or "").strip()
            content = str(c.get("commentContent") or c.get("content") or "").strip()
            if cid and content:
                embedded_comments.append({
                    "comment_id": cid,
                    "work_id": wid,
                    "work_title": title,
                    "author": str(c.get("commentNickname") or c.get("nickname") or "微信用户").strip(),
                    "content": content,
                    "comment_time": fmt_ts(c.get("commentCreatetime") or c.get("createTime")),
                    "likes": int(c.get("likeCount") or 0),
                    "reply_url": "https://channels.weixin.qq.com/platform/comment",
                })

    comments: list[dict[str, Any]] = list(embedded_comments)
    seen_c = {c["comment_id"] for c in comments}
    for c in comments_raw:
        cid = str(c.get("commentId") or c.get("id") or "").strip()
        content = str(c.get("commentContent") or c.get("content") or "").strip()
        if not cid or not content or cid in seen_c:
            continue
        seen_c.add(cid)
        comments.append({
            "comment_id": cid,
            "work_id": str(c.get("objectId") or ""),
            "work_title": str(c.get("objectDesc") or c.get("title") or "")[:70],
            "author": str(c.get("commentNickname") or c.get("nickname") or "微信用户").strip(),
            "content": content,
            "comment_time": fmt_ts(c.get("commentCreatetime") or c.get("createTime")),
            "likes": int(c.get("likeCount") or 0),
            "reply_url": "https://channels.weixin.qq.com/platform/comment",
        })

    return {"status": "ok", "works": works, "comments": comments, "note": f"已同步 {len(works)} 个视频、{len(comments)} 条最近评论"}


# ==============================================================================
# 4. 小红书 (Xiaohongshu)
# ==============================================================================
def collect_xiaohongshu(ctx, page) -> dict[str, Any]:
    notes_raw: list[dict] = []
    comments_raw: list[dict] = []
    mentions_raw: list[dict] = []

    def _on_resp(resp):
        try:
            if not (200 <= resp.status < 300):
                return
            u = resp.url
            if "note/user/posted" in u or "creator/note" in u:
                d = resp.json().get("data") or {}
                lst = d.get("notes") or d.get("list") or []
                if isinstance(lst, list) and len(lst) > len(notes_raw):
                    notes_raw[:] = lst
            elif "you/mentions" in u:
                d = resp.json().get("data") or {}
                lst = d.get("message_list") or []
                if isinstance(lst, list) and len(lst) > len(mentions_raw):
                    mentions_raw[:] = lst
            elif "creator/comment" in u or "comment/list" in u or "comment/page" in u:
                d = resp.json().get("data") or {}
                lst = d.get("comments") or d.get("list") or []
                if isinstance(lst, list) and len(lst) > len(comments_raw):
                    comments_raw[:] = lst
        except Exception:
            pass

    ctx.on("response", _on_resp)
    try:
        _safe_goto(page, "https://creator.xiaohongshu.com/new/note-manager", timeout=24000)
        _wait_until(page, lambda: _is_login_url(page.url) or len(notes_raw) > 0, max_ms=8500, min_ms=2400)
        if _is_login_url(page.url):
            return {"status": "needs_login", "works": [], "comments": [], "note": "小红书创作平台尚未登录，请点「小红书扫码」登录"}

        # Visit Xiaohongshu Web Notifications to passively capture recent comment/reply mentions
        try:
            _safe_goto(page, "https://www.xiaohongshu.com/notification", timeout=20000)
            _wait_until(page, lambda: len(mentions_raw) > 0, max_ms=6500, min_ms=2400)
        except Exception:
            pass
    finally:
        ctx.remove_listener("response", _on_resp)

    works: list[dict[str, Any]] = []
    seen_w = set()
    for it in notes_raw:
        wid = str(it.get("id") or it.get("note_id") or "").strip()
        if not wid or wid in seen_w:
            continue
        seen_w.add(wid)
        imgs = it.get("images_list") or []
        cover = str(imgs[0].get("url") if imgs and isinstance(imgs[0], dict) else (it.get("cover") or ""))
        works.append({
            "work_id": wid,
            "title": str(it.get("display_title") or it.get("title") or "小红书笔记").strip(),
            "url": f"https://www.xiaohongshu.com/explore/{wid}",
            "cover_url": cover,
            "publish_time": fmt_ts(it.get("time") or it.get("create_time")),
            "views": int(it.get("view_count") or it.get("read_count") or 0),
            "likes": int(it.get("likes") or it.get("like_count") or 0),
            "comments_count": int(it.get("comments_count") or it.get("comment_count") or 0),
            "collects": int(it.get("collected_count") or it.get("collect_count") or 0),
            "shares": int(it.get("shared_count") or it.get("share_count") or 0),
        })

    comments: list[dict[str, Any]] = []
    seen_c = set()
    for m in mentions_raw:
        ci = m.get("comment_info") if isinstance(m.get("comment_info"), dict) else {}
        cid = str(ci.get("id") or m.get("id") or "").strip()
        content = str(ci.get("content") or m.get("title") or "").strip()
        if not cid or not content or cid in seen_c:
            continue
        seen_c.add(cid)
        user = m.get("user_info") or ci.get("user_info") or {}
        item = m.get("item_info") or m.get("note_info") or {}
        wid = str(item.get("id") or item.get("note_id") or "")
        comments.append({
            "comment_id": cid,
            "work_id": wid,
            "work_title": str(item.get("content") or item.get("title") or "小红书笔记").strip()[:70],
            "author": str(user.get("nickname") or "小红书用户").strip(),
            "content": content,
            "comment_time": fmt_ts(m.get("time") or ci.get("create_time")),
            "likes": int(ci.get("like_count") or 0),
            "reply_url": "https://www.xiaohongshu.com/notification",
        })
    for c in comments_raw:
        cid = str(c.get("id") or c.get("comment_id") or "").strip()
        content = str(c.get("content") or "").strip()
        if not cid or not content or cid in seen_c:
            continue
        seen_c.add(cid)
        user = c.get("user_info") or c.get("user") or {}
        comments.append({
            "comment_id": cid,
            "work_id": str(c.get("note_id") or ""),
            "work_title": str(c.get("note_title") or "")[:70],
            "author": str(user.get("nickname") or "小红书用户").strip(),
            "content": content,
            "comment_time": fmt_ts(c.get("create_time") or c.get("time")),
            "likes": int(c.get("like_count") or 0),
            "reply_url": "https://www.xiaohongshu.com/notification",
        })

    return {"status": "ok", "works": works, "comments": comments, "note": f"已同步 {len(works)} 篇笔记、{len(comments)} 条最近评论"}


COLLECTORS = {
    "bilibili": ("B站", collect_bilibili),
    "douyin": ("抖音", collect_douyin),
    "shipinhao": ("微信视频号", collect_shipinhao),
    "xiaohongshu": ("小红书", collect_xiaohongshu),
}
