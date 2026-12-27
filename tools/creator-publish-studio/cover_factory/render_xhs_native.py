#!/usr/bin/env python3
"""
蓝移（YOUR_XHS_ID）原生风小红书图文生成器 — Native Real-Human Aesthetic.

Replaces "AI PPT marketing cards" with authentic Xiaohongshu creator visuals
matching 蓝移's high-engagement posts (1633-like / 46-like / Apple Notes guides):
  1. Cover (`photo_text`): Candid real photo + native Xiaohongshu bold slightly-italic
     white sans-serif text with thick black outline (NO boxes, NO badges, NO watermarks).
  2. Evidence slides (`raw_photo`): Unstyled real现场 photos & real screenshots cleanly
     cropped to consistent 4:3 (1440x1080) — zero artificial card frames.
  3. Checklist slide (`apple_notes`): Authentic iPhone Dark-Mode Apple Notes screenshot
     aesthetic (deep charcoal #1C1C1E, subtle timestamp, yellow/white PingFang SC).

Usage:
  .venv/bin/python cover_factory/render_xhs_native.py \
      --bundle projects/2026-12-calgary-livestream/publish_bundle.json
"""
from __future__ import annotations
import argparse
import base64
import html
import json
from pathlib import Path
from PIL import Image, ImageOps
from playwright.sync_api import sync_playwright

W, H = 1440, 1080  # 4:3 authentic photo ratio (matches 1633-like & 46-like covers)


def crop_fill(src: Path, dst: Path, w: int = W, h: int = H, pos: tuple[float, float] = (0.5, 0.5)) -> None:
    im = Image.open(src).convert("RGB")
    fitted = ImageOps.fit(im, (w, h), method=Image.Resampling.LANCZOS, centering=pos)
    fitted.save(dst, quality=94)


def build_cover_html(img_data_uri: str, lines: list[str]) -> str:
    n = len(lines)
    font_size = 128
    line_step = 154
    start_y = H / 2 - ((n - 1) * line_step) / 2 + font_size * 0.36
    svg_lines = []
    for i, ln in enumerate(lines):
        y = start_y + i * line_step
        svg_lines.append(
            f'<text x="{W/2}" y="{y:.1f}" text-anchor="middle" '
            f'transform="skewX(-7)" transform-origin="{W/2} {H/2}" '
            f'font-size="{font_size}" font-weight="900" '
            f'font-family="PingFang SC, Hiragino Sans GB, Heiti SC, sans-serif" '
            f'fill="#FFFFFF" stroke="#0C0C0E" stroke-width="24" '
            f'stroke-linejoin="round" stroke-linecap="round" '
            f'paint-order="stroke fill" filter="url(#sh)">{html.escape(ln)}</text>'
        )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #000; }}
  .stage {{ position: relative; width: {W}px; height: {H}px; }}
  .bg {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
  .dim {{
    position: absolute; inset: 0;
    background: radial-gradient(ellipse at 50% 50%, rgba(0,0,0,0.22) 0%, rgba(0,0,0,0.06) 75%);
  }}
  svg {{ position: relative; z-index: 2; width: {W}px; height: {H}px; display: block; }}
</style>
</head>
<body>
  <div class="stage">
    <img class="bg" src="{img_data_uri}" />
    <div class="dim"></div>
    <svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <filter id="sh" x="-15%" y="-15%" width="130%" height="130%">
          <feDropShadow dx="0" dy="8" stdDeviation="10" flood-color="#000000" flood-opacity="0.45"/>
        </filter>
      </defs>
      {"".join(svg_lines)}
    </svg>
  </div>
</body>
</html>
"""


def build_apple_notes_html(timestamp: str, heading: str, intro: str, blocks: list[dict], footnote: str) -> str:
    items_html = []
    for blk in blocks:
        title = html.escape(blk.get("title", ""))
        body = html.escape(blk.get("body", ""))
        items_html.append(
            f'<div class="item">'
            f'<span class="k">{title}</span>'
            f'<span class="v">{body}</span>'
            f'</div>'
        )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {W}px; height: {H}px; overflow: hidden;
    background: #1C1C1E;
    color: #F2F2F7;
    font-family: -apple-system, "PingFang SC", "Helvetica Neue", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .note {{
    width: 100%; height: 100%;
    padding: 44px 72px 48px;
    display: flex; flex-direction: column;
    background: #1C1C1E;
  }}
  .ts {{
    text-align: center;
    font-size: 24px;
    color: #8E8E93;
    letter-spacing: 0.02em;
    margin-bottom: 28px;
  }}
  .heading {{
    font-size: 52px;
    font-weight: 700;
    color: #FFFFFF;
    margin-bottom: 14px;
    letter-spacing: -0.01em;
  }}
  .intro {{
    font-size: 30px;
    color: #AEAEB2;
    line-height: 1.48;
    margin-bottom: 28px;
  }}
  .list {{
    display: flex; flex-direction: column; gap: 18px;
    flex: 1;
  }}
  .item {{
    font-size: 33px;
    line-height: 1.5;
    color: #E5E5EA;
  }}
  .k {{
    color: #FFD60A;
    font-weight: 600;
    margin-right: 10px;
  }}
  .v {{
    color: #F2F2F7;
  }}
  .foot {{
    margin-top: 22px;
    padding-top: 18px;
    border-top: 1px solid #2C2C2E;
    font-size: 28px;
    color: #98989D;
    line-height: 1.5;
  }}
</style>
</head>
<body>
  <div class="note">
    <div class="ts">{html.escape(timestamp)}</div>
    <div class="heading">{html.escape(heading)}</div>
    <div class="intro">{html.escape(intro)}</div>
    <div class="list">{"".join(items_html)}</div>
    <div class="foot">{html.escape(footnote)}</div>
  </div>
</body>
</html>
"""


def make_grid(img_paths: list[Path], out_grid: Path) -> None:
    if not img_paths:
        return
    cols = 3
    rows = (len(img_paths) + cols - 1) // cols
    tw, th = 640, 480
    pad = 24
    canvas = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (18, 22, 30))
    for i, p in enumerate(img_paths):
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(i, cols)
        canvas.paste(im, (pad + c * (tw + pad), pad + r * (th + pad)))
    canvas.save(out_grid, quality=92)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True)
    args = ap.parse_args()

    bundle_path = Path(args.bundle).resolve()
    proj_dir = bundle_path.parent
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))

    xhs = bundle.get("platforms", {}).get("xiaohongshu", {})
    slides = xhs.get("native_slides") or []
    if not slides:
        raise SystemExit("ERROR: platforms.xiaohongshu.native_slides is empty.")

    out_dir = proj_dir / "exports" / "xhs_native"
    out_dir.mkdir(parents=True, exist_ok=True)

    rendered: list[Path] = []
    chrome_bin = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    with sync_playwright() as p:
        launch_kw = {"executable_path": chrome_bin} if Path(chrome_bin).is_file() else {}
        browser = p.chromium.launch(**launch_kw)
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)

        for idx, slide in enumerate(slides, 1):
            stype = slide.get("type", "raw_photo")
            out_path = out_dir / f"xhs_{idx:02d}_{stype}.png"
            print(f"Rendering native XHS slide {idx:02d}/{len(slides):02d} ({stype}) -> {out_path.name}")

            if stype == "raw_photo":
                src = proj_dir / slide["photo"]
                pos = tuple(slide.get("centering", [0.5, 0.5]))
                crop_fill(src, out_path, W, H, pos=pos)

            elif stype == "photo_text":
                src = proj_dir / slide["photo"]
                tmp_bg = out_dir / f"_tmp_bg_{idx:02d}.jpg"
                pos = tuple(slide.get("centering", [0.5, 0.5]))
                crop_fill(src, tmp_bg, W, H, pos=pos)
                b64 = base64.b64encode(tmp_bg.read_bytes()).decode("ascii")
                data_uri = f"data:image/jpeg;base64,{b64}"
                doc = build_cover_html(data_uri, slide.get("lines") or [])
                page.set_content(doc, wait_until="load")
                page.wait_for_timeout(150)
                page.screenshot(path=str(out_path))
                tmp_bg.unlink(missing_ok=True)

            elif stype == "apple_notes":
                doc = build_apple_notes_html(
                    timestamp=slide.get("timestamp", ""),
                    heading=slide.get("heading", ""),
                    intro=slide.get("intro", ""),
                    blocks=slide.get("blocks") or [],
                    footnote=slide.get("footnote", ""),
                )
                page.set_content(doc, wait_until="load")
                page.wait_for_timeout(150)
                page.screenshot(path=str(out_path))

            else:
                raise SystemExit(f"Unknown slide type: {stype}")

            rendered.append(out_path)

        browser.close()

    grid_path = proj_dir / "exports" / "xhs_cards_grid.jpg"
    make_grid(rendered, grid_path)
    print(f"DONE! Rendered {len(rendered)} native XHS slides + grid -> {grid_path}")


if __name__ == "__main__":
    main()
