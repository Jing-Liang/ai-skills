#!/usr/bin/env python3
"""
Phase 3 Read-Only Sync CLI (invoked by Publish Studio Web UI AND macOS launchd scheduler).

Usage:
  .venv/bin/python ops_center/sync_cli.py [--platforms bilibili,douyin,shipinhao,xiaohongshu] [--notify] [--quiet-login]
"""
from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(STUDIO_ROOT / "publisher"))

from chrome_session import DEFAULT_CDP_PORT, DEFAULT_PROFILE_DIR, ensure_real_chrome
from collectors import COLLECTORS
from db import (
    get_dashboard_data,
    get_settings,
    init_db,
    mark_comments_notified,
    now_iso,
    record_sync_run,
    upsert_comments,
    upsert_works,
)
from notifier import (
    build_bark_summary,
    build_summary_markdown,
    notify_mac,
    send_bark_push,
    send_wecom_markdown,
)
from playwright.sync_api import sync_playwright

ALL_OPS_PLATFORMS = ["bilibili", "douyin", "shipinhao", "xiaohongshu"]


def run_sync(
    platforms: list[str],
    notify: bool = False,
    quiet_login: bool = False,
    port: int = DEFAULT_CDP_PORT,
    profile_dir: Path = DEFAULT_PROFILE_DIR,
) -> int:
    init_db()
    started_at = now_iso()
    print(f"🔄 开始只读同步创作者后台数据（{', '.join(platforms)}）...", flush=True)

    cdp_url = ensure_real_chrome(profile_dir=profile_dir, port=port)
    summary: dict[str, dict] = {}
    all_new_comments: list[dict] = []

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(cdp_url)
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()

        kept_login_pages = []
        try:
            for idx, pk in enumerate(platforms):
                if pk not in COLLECTORS:
                    continue
                cn, fn = COLLECTORS[pk]
                print(f"\n--- [{idx + 1}/{len(platforms)}] 同步：{cn} ---", flush=True)
                # Use a fresh isolated tab per platform so one slow/wedged SPA tab can NEVER poison the next platform!
                page = ctx.new_page()
                page.set_default_timeout(20000)
                keep_this_tab = False
                try:
                    try:
                        res = fn(ctx, page)
                    except Exception as e:
                        res = {"status": "error", "works": [], "comments": [], "note": f"采集异常：{e}"}

                    status = res.get("status", "error")
                    works = res.get("works") or []
                    comments = res.get("comments") or []
                    note = res.get("note") or ""

                    # On desktop manual sync (not --quiet-login), KEEP any unlogged login tab open
                    # so the user can directly scan QR right in Chrome instead of watching it vanish!
                    if status == "needs_login" and not quiet_login and sys.platform == "darwin":
                        kept_login_pages.append(cn)
                        keep_this_tab = True
                        try:
                            page.bring_to_front()
                        except Exception:
                            pass
                finally:
                    if not keep_this_tab:
                        try:
                            # Never close the very last tab in Chrome (prevents macOS 0-window zombie Chrome state!)
                            if len(ctx.pages) > 1:
                                page.close()
                        except Exception:
                            pass

                w_saved = upsert_works(pk, works) if works else 0
                c_saved, new_c = upsert_comments(pk, comments) if comments else (0, [])
                all_new_comments.extend(new_c)

                summary[pk] = {
                    "status": status,
                    "works": w_saved,
                    "comments": c_saved,
                    "new_comments": len(new_c),
                    "note": note,
                }
                icon = "✅" if status == "ok" else ("🔐" if status == "needs_login" else "⚠️")
                extra = "（已为你保留登录页在 Chrome 中，可直接扫码）" if keep_this_tab else ""
                print(f"[{cn}] {icon} {note}{extra}" + (f"（新增评论 {len(new_c)} 条）" if new_c else ""), flush=True)

                if idx < len(platforms) - 1:
                    gap = random.uniform(1.6, 3.0)
                    time.sleep(gap)
        finally:
            browser.close()

    overall = "ok" if any(v.get("status") == "ok" for v in summary.values()) else "needs_login"
    record_sync_run(platforms, overall, summary, started_at)

    print("\n================ 同步汇总 ================", flush=True)
    for pk, info in summary.items():
        cn = COLLECTORS[pk][0]
        print(f"  {cn:6s} | {info['status']:11s} | 作品 {info['works']:2d} | 评论 {info['comments']:2d} | 新增 {info['new_comments']} | {info['note']}", flush=True)

    # Optional macOS & WeCom notification
    if all_new_comments:
        notify_mac("Publish Studio · 新评论提醒", f"本次同步发现 {len(all_new_comments)} 条新评论，可打开控制台查看。")

    if notify:
        import os as _os
        settings = get_settings()
        webhook = (settings.get("wecom_webhook") or "").strip()
        bark_url = (settings.get("bark_url") or "").strip()
        want_daily = settings.get("notify_daily_summary", "1") == "1"
        want_new = settings.get("notify_on_new_comments", "1") == "1"
        expired = [pk for pk, info in summary.items() if info.get("status") == "needs_login"]
        public_url = (_os.environ.get("STUDIO_PUBLIC_URL") or "").strip()
        should_push = want_daily or (want_new and all_new_comments) or expired

        any_pushed_ok = False
        if should_push and (bark_url or webhook):
            dash = get_dashboard_data()
            if bark_url:
                b_title, b_body, b_badge = build_bark_summary(
                    dash,
                    new_comments=all_new_comments,
                    expired_platforms=expired,
                )
                ok_b, msg_b = send_bark_push(
                    bark_url,
                    b_title,
                    b_body,
                    badge=b_badge,
                    click_url=public_url,
                )
                print(f"[iPhone Bark] {'✅' if ok_b else '⚠️'} {msg_b}", flush=True)
                if ok_b:
                    any_pushed_ok = True
            if webhook:
                md = build_summary_markdown(
                    dash,
                    new_comments=all_new_comments,
                    expired_platforms=expired,
                    studio_url=public_url,
                )
                ok_w, msg_w = send_wecom_markdown(webhook, md)
                print(f"[企业微信] {'✅' if ok_w else '⚠️'} {msg_w}", flush=True)
                if ok_w:
                    any_pushed_ok = True
            if any_pushed_ok and all_new_comments:
                mark_comments_notified([(c["platform"], c["comment_id"]) for c in all_new_comments])
        elif not bark_url and not webhook:
            print("[手机提醒] 尚未配置 Bark 地址或企业微信 Webhook，已跳过推送。", flush=True)

    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description="Publish Studio Phase 3 Read-Only Ops Sync")
    ap.add_argument("--platforms", default=",".join(ALL_OPS_PLATFORMS))
    ap.add_argument("--notify", action="store_true", help="Send WeCom Markdown summary/alerts if configured")
    ap.add_argument("--quiet-login", action="store_true", help="Do not interrupt on unlogged platforms")
    ap.add_argument("--port", type=int, default=DEFAULT_CDP_PORT)
    args = ap.parse_args()

    plats = [x.strip() for x in args.platforms.split(",") if x.strip() in COLLECTORS]
    if not plats:
        plats = ALL_OPS_PLATFORMS
    sys.exit(run_sync(plats, notify=args.notify, quiet_login=args.quiet_login, port=args.port))


if __name__ == "__main__":
    main()
