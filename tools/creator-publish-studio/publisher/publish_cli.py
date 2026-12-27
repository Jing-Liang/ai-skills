#!/usr/bin/env python3
"""
Creator Publish Studio · Phase 2 CLI Orchestrator
Human-in-the-Loop Multi-Platform Semi-Auto Draft Publisher (B站 / 小红书 / 抖音 / 视频号)

Commands:
  dry-run  --bundle <publish_bundle.json> [--video <mp4>]   Offline pre-flight check (covers, video, char limits)
  login    [--platforms bilibili,xiaohongshu,douyin,shipinhao]  Open persistent real Chrome to scan QR logins once
  status   [--platforms ...]                                Check login status across creator centers
  run      --bundle <publish_bundle.json> [--video <mp4>] [--platforms ...] [--mode draft|review] [--cooldown 10]
"""
from __future__ import annotations
import argparse
import json
import random
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path
from PIL import Image

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from chrome_session import DEFAULT_CDP_PORT, DEFAULT_PROFILE_DIR, ensure_real_chrome, notify_mac
from uploaders import UPLOADER_REGISTRY

FP = "/Users/yourname/Codex/AI-Projects/life/File-Organizer/tools/media/bin/ffprobe"
ALL_PLATFORMS = ["bilibili", "xiaohongshu", "douyin", "shipinhao", "jike"]

PLATFORM_RULES = {
    "bilibili":    {"default_type": "video",      "title_max": 80, "desc_max": 2000, "tags_max": 10, "ratio": (16, 9)},
    "xiaohongshu": {"default_type": "image_text", "title_max": 20, "desc_max": 1000, "tags_max": 10, "ratio": (3, 4)},
    "douyin":      {"default_type": "video",      "title_max": 30, "desc_max": 1000, "tags_max": 5,  "ratio": (3, 4)},
    "shipinhao":   {"default_type": "video",      "title_max": 60, "short_title_range": (6, 16), "desc_max": 1000, "tags_max": 5, "ratio": (6, 7)},
    "jike":        {"default_type": "text",       "title_max": 120, "desc_max": 2000, "tags_max": 0, "ratio": None},
}


def resolve_path(proj_dir: Path, raw: str) -> Path:
    p = Path(raw)
    return p if p.is_absolute() else (proj_dir / p).resolve()


def probe_video(video_path: Path) -> dict | None:
    if not video_path.is_file():
        return None
    try:
        out = subprocess.check_output(
            [
                FP, "-v", "error",
                "-show_entries", "stream=codec_type,codec_name,width,height:format=duration,size",
                "-of", "json", str(video_path),
            ],
            text=True,
        )
        info = json.loads(out)
        vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
        fmt = info.get("format", {})
        return {
            "codec": vs[0].get("codec_name") if vs else "unknown",
            "width": int(vs[0].get("width", 0)) if vs else 0,
            "height": int(vs[0].get("height", 0)) if vs else 0,
            "duration_s": round(float(fmt.get("duration", 0)), 2),
            "size_mb": round(int(fmt.get("size", 0)) / (1024 * 1024), 1),
        }
    except Exception:
        return {"size_mb": round(video_path.stat().st_size / (1024 * 1024), 1)}


def preflight_check(bundle_path: Path, platforms: list[str], video_override: str | None = None) -> tuple[bool, dict, Path]:
    proj_dir = bundle_path.parent.resolve()
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    raw_video = video_override or bundle.get("video_path", "")
    video_path = resolve_path(proj_dir, raw_video) if raw_video else Path("")

    errors: list[str] = []
    warnings: list[str] = []

    print(f"\n================ 发布前自检（Pre-Flight Check） ================")
    print(f"项目：{bundle.get('project_id')}  |  配置文件：{bundle_path.name}")

    # Determine if any selected platform requires the video MP4
    needs_video = any(
        (bundle.get("platforms", {}).get(pk, {}).get("content_type") or PLATFORM_RULES[pk]["default_type"]) == "video"
        for pk in platforms
    )

    # 1. Video check
    vinfo = probe_video(video_path) if raw_video else None
    if needs_video:
        if not vinfo:
            warnings.append(f"视频平台成片 MP4 尚未就绪（当前 video_path: '{raw_video}'）。从剪映导出 MP4 后用 --video /path/to/final.mp4 指定；若只发小红书图文+即刻纯文字，可加 --platforms xiaohongshu,jike 无需视频。")
            print(f"  [!] 成片视频：未找到文件 -> {raw_video}")
        else:
            print(f"  [✓] 成片视频：{video_path.name} ({vinfo.get('width','?')}x{vinfo.get('height','?')}, {vinfo.get('codec','?')}, {vinfo.get('duration_s','?')}s, {vinfo.get('size_mb','?')} MB)")
    else:
        print(f"  [✓] 本次所选平台均为图文/纯文字，无需成片视频 MP4。")

    # 2. Per-platform metadata & asset check
    for pk in platforms:
        pcfg = bundle.get("platforms", {}).get(pk)
        if not pcfg:
            errors.append(f"缺少平台配置：{pk}")
            continue
        rules = PLATFORM_RULES[pk]
        ctype = pcfg.get("content_type") or rules["default_type"]
        cn = pcfg.get("platform_cn", pk)
        title = pcfg.get("title", "")
        desc = pcfg.get("description", "")
        tags = pcfg.get("tags", [])

        ok_tag = "✓"
        issues = []
        if ctype != "text":
            if not title:
                issues.append("标题为空")
                errors.append(f"{cn}：标题为空")
            elif len(title) > rules["title_max"]:
                issues.append(f"标题超长({len(title)}>{rules['title_max']}字)")
                errors.append(f"{cn}：标题 {len(title)} 字超过上限 {rules['title_max']} 字")
        else:
            if not desc.strip():
                issues.append("纯文字正文为空")
                errors.append(f"{cn}：纯文字正文为空")

        if "short_title_range" in rules:
            st = pcfg.get("short_title", "")
            lo, hi = rules["short_title_range"]
            if not (lo <= len(st) <= hi):
                issues.append(f"短标题需{lo}~{hi}字(当前{len(st)}字)")
                errors.append(f"{cn}：short_title 需 {lo}~{hi} 字（当前 '{st}' 共 {len(st)} 字）")

        if len(desc) > rules["desc_max"]:
            issues.append(f"正文超长({len(desc)}>{rules['desc_max']}字)")
            warnings.append(f"{cn}：正文超过 {rules['desc_max']} 字")

        if rules["tags_max"] > 0 and len(tags) > rules["tags_max"]:
            issues.append(f"标签过多({len(tags)}>{rules['tags_max']})")
            warnings.append(f"{cn}：标签 {len(tags)} 个，上传器将自动截断至前 {rules['tags_max']} 个")

        asset_str = ""
        if ctype == "image_text":
            raw_cards = pcfg.get("card_paths") or []
            resolved_cards = [resolve_path(proj_dir, cp) for cp in raw_cards]
            pcfg["_resolved_card_paths"] = [str(p) for p in resolved_cards]
            missing = [p.name for p in resolved_cards if not p.is_file()]
            if not resolved_cards or missing:
                issues.append(f"知识卡片缺失({len(missing)})")
                errors.append(f"{cn}：缺少知识卡片 {missing}")
                asset_str = "卡片缺失"
            else:
                with Image.open(resolved_cards[0]) as im:
                    cw, ch = im.size
                asset_str = f"图文 {len(resolved_cards)} 张 ({cw}×{ch})"
        elif ctype == "text":
            topics = pcfg.get("recommended_topics") or []
            asset_str = f"纯文字 {len(desc)}字 | 推荐圈子 {len(topics)} 个"
        else:
            cov_raw = pcfg.get("cover_path", "")
            cov_path = resolve_path(proj_dir, cov_raw) if cov_raw else Path("")
            pcfg["_resolved_cover_path"] = str(cov_path)
            if cov_path.is_file():
                with Image.open(cov_path) as im:
                    cw, ch = im.size
                    rw, rh = rules["ratio"]
                    if abs((cw / ch) - (rw / rh)) > 0.04:
                        issues.append(f"封面比例偏差({cw}x{ch}, 期望 {rw}:{rh})")
                        warnings.append(f"{cn}：封面比例 {cw}x{ch} 与推荐 {rw}:{rh} 有偏差")
                    asset_str = f"视频+封面 {cov_path.name} ({cw}×{ch})"
            else:
                issues.append("封面文件不存在")
                errors.append(f"{cn}：找不到封面 {cov_path}")
                asset_str = "封面缺失"

        if issues:
            ok_tag = "!"
        if ctype == "text":
            print(f"  [{ok_tag}] {cn:5s} | 纯文字动态 | {asset_str}")
        else:
            print(f"  [{ok_tag}] {cn:5s} | 标题 {len(title):2d}/{rules['title_max']}字 | 标签 {len(tags):2d}/{rules['tags_max']} | {asset_str}")
        if issues:
            print(f"          ↳ 注意：{'；'.join(issues)}")

    print("================================================================")
    if errors:
        print(f"❌ 发现 {len(errors)} 项硬错误，请先修正 publish_bundle.json：")
        for e in errors:
            print(f"   - {e}")
    else:
        print("✅ 所选平台文案字数、标签数量与图文/封面资产校验全部通过！")
    if warnings:
        print(f"⚠️  提示（{len(warnings)} 项）：")
        for w in warnings:
            print(f"   - {w}")

    ready_for_run = (not errors) and ((not needs_video) or (vinfo is not None))
    return ready_for_run, bundle, video_path


def cmd_login_or_status(platforms: list[str], port: int, profile: Path, check_only: bool = False):
    from playwright.sync_api import sync_playwright

    endpoint = ensure_real_chrome(profile_dir=profile, port=port)
    print(f"已连接本机真实 Chrome（持久化配置目录：{profile}）")
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(endpoint)
        context = browser.contexts[0] if browser.contexts else browser.new_context()
        results = {}
        for pk in platforms:
            cls = UPLOADER_REGISTRY[pk]
            up = cls(context, Path("/tmp/lj_publish_check"), interactive=False)
            page = up.open_page()
            try:
                page.goto(up.upload_url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(2.2)
                logged_in = not up.is_login_page(page)
                results[pk] = logged_in
                state = "✅ 已登录" if logged_in else "🔒 需要扫码登录（页面已为你打开）"
                print(f"  - {up.platform_cn:6s}: {state}")
                if check_only and logged_in:
                    page.close()
            except Exception as e:
                results[pk] = False
                print(f"  - {up.platform_cn:6s}: ⚠️ 打开失败（{e}）")
        if not check_only:
            need = [UPLOADER_REGISTRY[k].platform_cn for k, ok in results.items() if not ok]
            if need:
                msg = f"请在已打开的 Chrome 窗口中扫码登录：{'、'.join(need)}"
                print(f"\n👉 {msg}")
                notify_mac("Publish Studio · 首次登录", msg)
                try:
                    input("全部扫码登录成功后按回车确认（Chrome 会自动永久记住登录态）...")
                except EOFError:
                    pass
            else:
                print("\n🎉 四个平台均已处于有效登录态，随时可以运行半自动存草稿！")
        # Disconnect CDP cleanly WITHOUT killing the user's visible Chrome window
        browser.close()


def cmd_run(args):
    from playwright.sync_api import sync_playwright

    platforms = [p.strip() for p in args.platforms.split(",") if p.strip() in UPLOADER_REGISTRY]
    bundle_path = Path(args.bundle).resolve()
    ready, bundle, video_path = preflight_check(bundle_path, platforms, video_override=args.video)
    if not ready:
        print("\n⛔ 自检未完全就绪（缺少成片 MP4 或存在硬错误），已中止，未打开浏览器。")
        sys.exit(2)

    run_id = time.strftime("run_%Y%m%d-%H%M%S")
    run_dir = bundle_path.parent / "publish_runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    endpoint = ensure_real_chrome(profile_dir=Path(args.profile), port=args.port)
    print(f"\n🚀 启动串行半自动发布任务 [{run_id}] | 模式：{args.mode}（严格不点最终发布按钮）")
    print(f"   真实 Chrome CDP：{endpoint} | 平台顺序：{' → '.join(platforms)}")

    summary = []
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(endpoint)
        context = browser.contexts[0] if browser.contexts else browser.new_context()

        for idx, pk in enumerate(platforms):
            if idx > 0:
                cd = random.uniform(max(3.0, args.cooldown * 0.7), args.cooldown * 1.3)
                print(f"\n⏳ 平台防风控冷却间隔：{cd:.1f} 秒...")
                time.sleep(cd)
            cls = UPLOADER_REGISTRY[pk]
            up = cls(context, run_dir, interactive=not args.non_interactive)
            print(f"\n--- [{idx+1}/{len(platforms)}] 开始处理：{up.platform_cn} ---")
            try:
                res = up.upload(video_path, bundle["platforms"][pk], bundle, mode=args.mode)
            except Exception as e:
                res = asdict_err = {
                    "platform": pk, "status": "error", "mode_requested": args.mode,
                    "url": "", "screenshot": "", "notes": [f"执行异常（已安全停住，未误点发布）：{e}"]
                }
                summary.append(asdict_err)
                print(f"[{up.platform_cn}] ⚠️ 出现异常：{e}")
                continue
            summary.append(asdict(res))

        # Disconnect cleanly while keeping Chrome window open for manual review!
        browser.close()

    report_path = run_dir / "publish_report.json"
    report_path.write_text(json.dumps({
        "run_id": run_id,
        "bundle": str(bundle_path),
        "video": str(video_path),
        "mode": args.mode,
        "results": summary,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n================ 本次半自动预填汇总 ================")
    for r in summary:
        print(f"  - {r['platform']:11s} -> {r['status']}")
        for n in r.get("notes", []):
            print(f"      · {n}")
    print(f"完整记录与截图：{report_path}")
    notify_mac("Publish Studio · 预填完成", "四平台半自动预填/存草稿流程结束，请在 Chrome 核对并手动发布！")


def main():
    ap = argparse.ArgumentParser(description="Creator Publish Studio · Phase 2 Semi-Auto Draft Publisher")
    ap.add_argument("--profile", default=str(DEFAULT_PROFILE_DIR), help="Persistent Chrome profile dir")
    ap.add_argument("--port", type=int, default=DEFAULT_CDP_PORT, help="Local Chrome CDP port")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_dry = sub.add_parser("dry-run", help="Offline pre-flight validation of bundle, covers & video")
    p_dry.add_argument("--bundle", required=True)
    p_dry.add_argument("--video", help="Optional override path to final exported MP4")
    p_dry.add_argument("--platforms", default=",".join(ALL_PLATFORMS))

    p_log = sub.add_parser("login", help="Open dedicated real Chrome to scan QR logins once")
    p_log.add_argument("--platforms", default=",".join(ALL_PLATFORMS))

    p_st = sub.add_parser("status", help="Check current login status of creator centers")
    p_st.add_argument("--platforms", default=",".join(ALL_PLATFORMS))

    p_run = sub.add_parser("run", help="Run serial semi-auto upload & save-draft (Mode B+)")
    p_run.add_argument("--bundle", required=True)
    p_run.add_argument("--video", help="Optional override path to final exported MP4")
    p_run.add_argument("--platforms", default=",".join(ALL_PLATFORMS))
    p_run.add_argument("--mode", choices=["draft", "review"], default="draft",
                       help="draft=方式B+自动存草稿(遇阻自动降级review); review=方式A纯预填停在页面")
    p_run.add_argument("--cooldown", type=float, default=10.0, help="Seconds to wait between platforms")
    p_run.add_argument("--non-interactive", action="store_true")

    args = ap.parse_args()
    if args.cmd == "dry-run":
        platforms = [p.strip() for p in args.platforms.split(",") if p.strip() in UPLOADER_REGISTRY]
        preflight_check(Path(args.bundle).resolve(), platforms, video_override=args.video)
    elif args.cmd == "login":
        platforms = [p.strip() for p in args.platforms.split(",") if p.strip() in UPLOADER_REGISTRY]
        cmd_login_or_status(platforms, args.port, Path(args.profile), check_only=False)
    elif args.cmd == "status":
        platforms = [p.strip() for p in args.platforms.split(",") if p.strip() in UPLOADER_REGISTRY]
        cmd_login_or_status(platforms, args.port, Path(args.profile), check_only=True)
    elif args.cmd == "run":
        cmd_run(args)


if __name__ == "__main__":
    main()
