#!/usr/bin/env python3
"""
Reusable Local Portrait Cutout Wrapper for creator-publish-studio.
Uses native macOS Apple Neural Engine (Vision VNGenerateForegroundInstanceMaskRequest)
compiled to cover_factory/bin/cutout, plus optional smart studio lighting polish
and tight bottom-flush alpha trimming for effortless HTML/CSS cover placement.
"""
from __future__ import annotations
import argparse, subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

HERE = Path(__file__).parent
BIN = HERE / "bin/cutout"
SWIFT_SRC = HERE / "cutout.swift"


def ensure_binary() -> Path:
    if not BIN.exists() or SWIFT_SRC.stat().st_mtime > BIN.stat().st_mtime:
        BIN.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["swiftc", "-O", str(SWIFT_SRC), "-o", str(BIN)], check=True)
    return BIN


def cutout_portrait(src: Path, dst: Path, polish: bool = True, margin_top: int = 12, margin_side: int = 16) -> tuple[int, int]:
    bin_path = ensure_binary()
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".raw.png")
    subprocess.run([str(bin_path), str(src), str(tmp), "--crop"], check=True)

    im = Image.open(tmp).convert("RGBA")
    arr = np.array(im)
    alpha = arr[:, :, 3]
    # Trim ultra-faint halo pixels (<12) for clean CSS drop-shadow bounding box
    mask = alpha > 14
    ys, xs = np.where(mask)
    if len(xs) > 0 and len(ys) > 0:
        x0 = max(0, int(xs.min()) - margin_side)
        x1 = min(im.width, int(xs.max()) + 1 + margin_side)
        y0 = max(0, int(ys.min()) - margin_top)
        y1 = min(im.height, int(ys.max()) + 1)  # Flush to bottom edge!
        im = im.crop((x0, y0, x1, y1))

    if polish:
        rgb = im.convert("RGB")
        a = im.split()[3]
        # Subtle editorial crispness & warm healthy skin pop (without over-filtering)
        rgb = ImageEnhance.Contrast(rgb).enhance(1.06)
        rgb = ImageEnhance.Color(rgb).enhance(1.06)
        rgb = ImageEnhance.Sharpness(rgb).enhance(1.18)
        im = Image.merge("RGBA", (*rgb.split(), a))

    im.save(dst, optimize=True)
    tmp.unlink(missing_ok=True)
    return im.size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="Source portrait JPG/PNG")
    ap.add_argument("output", help="Destination transparent PNG")
    ap.add_argument("--no-polish", action="store_true")
    args = ap.parse_args()
    w, h = cutout_portrait(Path(args.input), Path(args.output), polish=not args.no_polish)
    print(f"Cutout ready: {args.output} ({w}x{h})")


if __name__ == "__main__":
    main()
