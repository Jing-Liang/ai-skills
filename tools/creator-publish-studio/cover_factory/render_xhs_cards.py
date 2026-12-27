#!/usr/bin/env python3
"""
Reusable Xiaohongshu 3:4 (1080x1440) Blue-White Knowledge Card Exporter.
Reads `platforms.xiaohongshu.cards` from `publish_bundle.json`, renders crisp PNG cards
via installed macOS Google Chrome headless, saves them under `exports/xhs_cards/`,
updates `card_paths` cleanly, and builds a 3x2 preview grid (`xhs_cards_grid.jpg`).
"""
from __future__ import annotations
import argparse, base64, json, subprocess, tempfile
from pathlib import Path
from urllib.parse import urlencode
from PIL import Image, ImageDraw, ImageFont

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
HERE = Path(__file__).parent
TEMPLATE = HERE / "xhs_cards_template.html"


def resolve_uri(proj_dir: Path, raw: str) -> str:
    if not raw:
        return ""
    p = Path(raw)
    if not p.is_absolute():
        p = (proj_dir / p).resolve()
    return p.as_uri()


def render_card_png(payload: dict, out_png: Path):
    b64 = base64.b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode("ascii")
    url = f"{TEMPLATE.resolve().as_uri()}?{urlencode({'cfg_b64': b64})}"
    out_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lj_xhs_") as tp:
        subprocess.run([
            CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
            "--allow-file-access-from-files", "--force-device-scale-factor=1",
            f"--user-data-dir={tp}", "--window-size=1080,1440", "--virtual-time-budget=2000",
            f"--screenshot={out_png}", url,
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    im = Image.open(out_png)
    if im.size != (1080, 1440):
        im.crop((0, 0, 1080, 1440)).save(out_png, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True)
    args = ap.parse_args()

    bundle_path = Path(args.bundle).resolve()
    proj_dir = bundle_path.parent
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    xhs = bundle["platforms"]["xiaohongshu"]
    cards = xhs.get("cards", [])
    assert cards, "No `platforms.xiaohongshu.cards` found in publish_bundle.json!"

    out_dir = proj_dir / "exports/xhs_cards"
    out_dir.mkdir(parents=True, exist_ok=True)

    rel_paths = []
    abs_paths = []
    total = len(cards)
    for idx, card in enumerate(cards, start=1):
        payload = dict(card)
        payload["page_num"] = f"{idx:02d} / {total:02d}"
        if payload.get("photo"):
            payload["photo"] = resolve_uri(proj_dir, payload["photo"])
        out_png = out_dir / f"xhs_card_{idx:02d}.png"
        print(f"Rendering XHS card {idx:02d}/{total:02d} ({card.get('type')}) -> {out_png.name}")
        render_card_png(payload, out_png)
        rel_paths.append(f"exports/xhs_cards/{out_png.name}")
        abs_paths.append(out_png)

    # Save card_paths back into publish_bundle.json
    xhs["content_type"] = "image_text"
    xhs["card_paths"] = rel_paths
    xhs["cover_path"] = rel_paths[0]
    bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    # Build 3x2 overview grid for instant visual review
    cols = 3
    rows = (len(abs_paths) + cols - 1) // cols
    cw, ch, pad = 450, 600, 18
    grid = Image.new("RGB", (cols * cw + (cols + 1) * pad, rows * ch + (rows + 1) * pad), (14, 22, 40))
    for i, p in enumerate(abs_paths):
        r, c = divmod(i, cols)
        im = Image.open(p).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
        grid.paste(im, (pad + c * (cw + pad), pad + r * (ch + pad)))
    grid_path = proj_dir / "exports/xhs_cards_grid.jpg"
    grid.save(grid_path, quality=92)
    print(f"DONE! Rendered {total} XHS 3:4 knowledge cards + grid -> {grid_path}")


if __name__ == "__main__":
    main()
