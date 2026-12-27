#!/usr/bin/env python3
"""
Headless Chrome Multi-Layout & Multi-Ratio Cover Exporter for creator-publish-studio.
Reads a project's publish_bundle.json and renders exact-pixel PNG covers:
  - 16:9 (1920x1080) -> B站 / 抖音横封 / 视频号横封
  - 3:4  (1080x1440) -> 小红书首图 / 抖音主页竖封
  - 6:7  (1080x1260) -> 微信视频号推荐流大卡
Plus optional 4-layout gallery sheet & 3-ratio comparison sheet for visual picking!
Zero external browser downloads — uses macOS's installed Google Chrome in --headless=new mode.
"""
from __future__ import annotations
import argparse, base64, json, subprocess, tempfile
from pathlib import Path
from urllib.parse import urlencode
from PIL import Image, ImageDraw, ImageFont

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
HERE = Path(__file__).parent
TEMPLATE = HERE / "template.html"

RATIO_DIMS = {
    "16:9": (1920, 1080),
    "3:4":  (1080, 1440),
    "6:7":  (1080, 1260),
}
ALL_LAYOUTS = [
    ("split-stage",  "1. 实景人物版 (split-stage)"),
    ("center-drama", "2. 杂志景深版 (center-drama)"),
    ("before-after", "3. 斜切对撞版 (before-after)"),
    ("tech-card",    "4. 极简科技版 (tech-card)"),
]


def resolve_asset_uri(proj_dir: Path, rel_or_abs: str) -> str:
    if not rel_or_abs:
        return ""
    p = Path(rel_or_abs)
    if not p.is_absolute():
        p = (proj_dir / p).resolve()
    return p.as_uri()


def render_single(cfg: dict, ratio: str, out_png: Path):
    w, h = RATIO_DIMS[ratio]
    payload = dict(cfg)
    payload["ratio"] = ratio
    b64 = base64.b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode("ascii")
    url = f"{TEMPLATE.resolve().as_uri()}?{urlencode({'cfg_b64': b64})}"

    out_png.parent.mkdir(parents=True, exist_ok=True)
    # Give Chrome tiny vertical margin if needed, then verify/crop exact (w, h) cleanly
    with tempfile.TemporaryDirectory(prefix="lj_chrome_") as tmp_profile:
        cmd = [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--hide-scrollbars",
            "--allow-file-access-from-files",
            "--force-device-scale-factor=1",
            f"--user-data-dir={tmp_profile}",
            f"--window-size={w},{h}",
            "--virtual-time-budget=2500",
            f"--screenshot={out_png}",
            url,
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    im = Image.open(out_png)
    if im.size != (w, h):
        im = im.crop((0, 0, w, h))
        im.save(out_png, optimize=True)


def make_layout_gallery(img_pairs: list[tuple[str, Path]], out_jpg: Path):
    cw, ch = 960, 540
    bar_h = 46
    canvas = Image.new("RGB", (cw * 2, (ch + bar_h) * 2), (10, 16, 30))
    draw = ImageDraw.Draw(canvas)
    fpath = HERE / "fonts/SourceHanSansCN-Heavy.ttf"
    font = ImageFont.truetype(str(fpath), 24) if fpath.exists() else ImageFont.load_default()
    for idx, (label, path) in enumerate(img_pairs):
        r, c = divmod(idx, 2)
        x0, y0 = c * cw, r * (ch + bar_h)
        draw.rectangle([x0, y0, x0 + cw, y0 + bar_h], fill=(11, 44, 112))
        draw.text((x0 + 18, y0 + 9), label, fill=(255, 255, 255), font=font)
        im = Image.open(path).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
        canvas.paste(im, (x0, y0 + bar_h))
    canvas.save(out_jpg, quality=92)


def make_ratio_gallery(p169: Path, p34: Path, p67: Path, out_jpg: Path):
    # Clean unified height gallery: 720px tall
    H = 720
    bar_h = 52
    items = [
        ("B站 / 横屏 16:9 (1920×1080)", p169),
        ("小红书 / 抖音主页 3:4 (1080×1440)", p34),
        ("微信视频号 6:7 (1080×1260)", p67),
    ]
    resized = []
    for label, p in items:
        im = Image.open(p).convert("RGB")
        nw = int(round(im.width * (H / im.height)))
        resized.append((label, im.resize((nw, H), Image.Resampling.LANCZOS)))
    gap = 24
    total_w = sum(im.width for _, im in resized) + gap * (len(resized) + 1)
    canvas = Image.new("RGB", (total_w, H + bar_h + gap * 2), (12, 18, 34))
    draw = ImageDraw.Draw(canvas)
    fpath = HERE / "fonts/SourceHanSansCN-Heavy.ttf"
    font = ImageFont.truetype(str(fpath), 24) if fpath.exists() else ImageFont.load_default()
    x = gap
    for label, im in resized:
        draw.rounded_rectangle([x, gap, x + im.width, gap + bar_h - 8], radius=10, fill=(13, 86, 230))
        draw.text((x + 16, gap + 9), label, fill=(255, 255, 255), font=font)
        canvas.paste(im, (x, gap + bar_h))
        x += im.width + gap
    canvas.save(out_jpg, quality=92)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True, help="Path to project publish_bundle.json")
    ap.add_argument("--layout", help="Override layout (split-stage|center-drama|before-after|tech-card)")
    ap.add_argument("--font", help="Override font (heavy|brush)")
    ap.add_argument("--all-layouts", action="store_true", help="Also render all 4 layouts comparison gallery")
    ap.add_argument("--safezone-check", action="store_true", help="Also render 16:9 safezone overlay check")
    args = ap.parse_args()

    bundle_path = Path(args.bundle).resolve()
    proj_dir = bundle_path.parent
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    c = bundle["cover"]

    layout = args.layout or c.get("default_layout", "split-stage")
    font_style = args.font or c.get("font_style", "heavy")
    base_cfg = {
        "layout": layout,
        "font": font_style,
        "badge": c.get("badge", ""),
        "line1": c.get("headline_line1", ""),
        "line2": c.get("headline_line2", ""),
        "subline": c.get("subline", ""),
        "location_tag": c.get("location_tag", ""),
        "portrait": resolve_asset_uri(proj_dir, c.get("portrait_cutout", "")),
        "bg_primary": resolve_asset_uri(proj_dir, c.get("bg_primary", "")),
        "bg_secondary": resolve_asset_uri(proj_dir, c.get("bg_secondary", "")),
        "portrait_scale": c.get("portrait_scale", 1.0),
        "portrait_offset_x": c.get("portrait_offset_x", 0),
        "portrait_offset_y": c.get("portrait_offset_y", 0),
    }

    exp = proj_dir / "exports"
    exp.mkdir(parents=True, exist_ok=True)

    # 1. Production 3-ratio covers for the selected layout
    p169 = exp / "cover_bilibili_16x9.png"
    p34  = exp / "cover_xhs_douyin_3x4.png"
    p67  = exp / "cover_shipinhao_6x7.png"
    print(f"Rendering production covers [{layout} / {font_style}]...")
    render_single(base_cfg, "16:9", p169)
    render_single(base_cfg, "3:4",  p34)
    render_single(base_cfg, "6:7",  p67)
    make_ratio_gallery(p169, p34, p67, exp / "ratio_comparison.jpg")

    if args.safezone_check:
        sz_cfg = dict(base_cfg, safezone=True)
        render_single(sz_cfg, "16:9", exp / "qa_safezone_16x9.png")

    # 2. All 4 layouts gallery (both 16:9 and 3:4 so user sees full versatility!)
    if args.all_layouts:
        pairs_169 = []
        pairs_34 = []
        lay_dir = exp / "all_layouts"
        lay_dir.mkdir(exist_ok=True)
        for lid, llabel in ALL_LAYOUTS:
            lcfg = dict(base_cfg, layout=lid)
            out_w = lay_dir / f"{lid}_16x9.png"
            out_v = lay_dir / f"{lid}_3x4.png"
            print(f"  Rendering layout showcase: {lid} (16:9 & 3:4)...")
            render_single(lcfg, "16:9", out_w)
            render_single(lcfg, "3:4",  out_v)
            pairs_169.append((llabel, out_w))
            pairs_34.append((llabel, out_v))
        make_layout_gallery(pairs_169, exp / "layout_comparison_16x9.jpg")
        # Also make 4-up 3:4 vertical showcase
        vw, vh, bh = 450, 600, 44
        vc = Image.new("RGB", (vw * 4, vh + bh), (10, 16, 30))
        vd = ImageDraw.Draw(vc)
        fpath = HERE / "fonts/SourceHanSansCN-Heavy.ttf"
        vf = ImageFont.truetype(str(fpath), 20) if fpath.exists() else ImageFont.load_default()
        for i, (llabel, vp) in enumerate(pairs_34):
            vd.rectangle([i * vw, 0, (i + 1) * vw, bh], fill=(11, 44, 112))
            vd.text((i * vw + 12, 10), llabel, fill=(255, 255, 255), font=vf)
            vc.paste(Image.open(vp).convert("RGB").resize((vw, vh), Image.Resampling.LANCZOS), (i * vw, bh))
        vc.save(exp / "layout_comparison_3x4.jpg", quality=92)

    print("DONE! Exports written to:", exp)


if __name__ == "__main__":
    main()
