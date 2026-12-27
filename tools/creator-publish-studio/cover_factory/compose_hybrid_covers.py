#!/usr/bin/env python3
"""
Reusable Zero-AI Hybrid 3-Ratio Cover Compositor for creator-publish-studio.
Combines:
  1) 100% real cinema-graded camera scene still (--bg)
  2) 100% real Apple Vision portrait cutout (--portrait)
  3) Clean transparent dry-brush calligraphy title sticker (--title)
Outputs exact production covers for Bilibili (16:9 w/ 4:3 safe zone),
Xiaohongshu/Douyin (3:4), and WeChat Channels (6:7) in one command!
"""
from __future__ import annotations
import argparse
from pathlib import Path
import cv2
import numpy as np


def prep_portrait(rgba: np.ndarray, target_h: int, black_floor: float = 0.0, gamma: float = 1.0, sat: float = 1.08) -> np.ndarray:
    fh, fw = rgba.shape[:2]
    tw = int(round(fw * (target_h / fh)))
    im = cv2.resize(rgba, (tw, target_h), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
    rgb = im[:, :, :3] / 255.0
    if black_floor > 0:
        rgb = np.clip((rgb - black_floor) / max(1.0 - black_floor, 0.2), 0.0, 1.0)
    if gamma != 1.0:
        rgb = np.power(rgb, gamma)
    bgr_u8 = np.clip(rgb * 255.0, 0, 255).astype(np.uint8)
    hsv = cv2.cvtColor(bgr_u8, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * sat, 0, 255)
    res = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    blur = cv2.GaussianBlur(res, (0, 0), 1.3)
    res = np.clip(res + (res - blur) * 0.40, 0, 255)
    im[:, :, :3] = res
    return im.astype(np.uint8)


def alpha_blend_over(bg_bgr, fg_rgba, x, y, shadow_alpha=0.58, shadow_blur=24, shadow_dy=12, rim_blue=0.0):
    H, W = bg_bgr.shape[:2]
    fh, fw = fg_rgba.shape[:2]
    canvas = bg_bgr.astype(np.float32)
    a_full = np.zeros((H, W), dtype=np.float32)
    sx0, sy0 = max(0, -x), max(0, -y)
    dx0, dy0 = max(0, x), max(0, y)
    cw = min(fw - sx0, W - dx0)
    ch = min(fh - sy0, H - dy0)
    if cw <= 0 or ch <= 0:
        return bg_bgr
    fg_crop = fg_rgba[sy0:sy0 + ch, sx0:sx0 + cw]
    a_crop = fg_crop[:, :, 3].astype(np.float32) / 255.0
    a_full[dy0:dy0 + ch, dx0:dx0 + cw] = a_crop

    if rim_blue > 0:
        glow = cv2.GaussianBlur(a_full, (0, 0), 18) * rim_blue
        canvas[:, :, 0] = np.clip(canvas[:, :, 0] + glow * 210, 0, 255)
        canvas[:, :, 1] = np.clip(canvas[:, :, 1] + glow * 110, 0, 255)
        canvas[:, :, 2] = np.clip(canvas[:, :, 2] + glow * 25, 0, 255)

    if shadow_alpha > 0:
        sh = np.roll(a_full, shadow_dy, axis=0)
        sh[:max(0, shadow_dy), :] = 0
        sh = cv2.GaussianBlur(sh, (0, 0), shadow_blur) * shadow_alpha
        canvas *= (1.0 - sh[:, :, None])

    fg_rgb = fg_crop[:, :, :3].astype(np.float32)
    region = canvas[dy0:dy0 + ch, dx0:dx0 + cw]
    canvas[dy0:dy0 + ch, dx0:dx0 + cw] = fg_rgb * a_crop[:, :, None] + region * (1.0 - a_crop[:, :, None])
    return np.clip(canvas, 0, 255).astype(np.uint8)


def resize_rgba_w(rgba, target_w):
    h, w = rgba.shape[:2]
    return cv2.resize(rgba, (target_w, int(round(h * (target_w / w)))), interpolation=cv2.INTER_LANCZOS4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bg", required=True, help="16:9 real photograph still")
    ap.add_argument("--portrait", required=True, help="Apple Vision transparent portrait PNG")
    ap.add_argument("--title", required=True, help="Transparent dry-brush title sticker PNG")
    ap.add_argument("--out-dir", required=True, help="Exports directory")
    ap.add_argument("--side", choices=["right", "left"], default="right", help="Portrait side on 16:9")
    ap.add_argument("--black-floor", type=float, default=0.0, help="Optional optical dehaze black-floor lift (e.g. 0.115)")
    args = ap.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    bg_raw = cv2.imread(args.bg)
    portrait = cv2.imread(args.portrait, cv2.IMREAD_UNCHANGED)
    title = cv2.imread(args.title, cv2.IMREAD_UNCHANGED)
    bh_r, bw_r = bg_raw.shape[:2]

    # 16:9
    bg_169 = cv2.resize(bg_raw, (1920, 1080), interpolation=cv2.INTER_LANCZOS4)
    pb169 = prep_portrait(portrait, 720, black_floor=args.black_floor, gamma=0.92 if args.black_floor else 1.0)
    t169 = resize_rgba_w(title, 695)
    if args.side == "right":
        c169 = alpha_blend_over(bg_169, pb169, x=1920 - pb169.shape[1] - 60, y=1080 - pb169.shape[0] + 18, rim_blue=0.22)
        c169 = alpha_blend_over(c169, t169, x=235, y=220, shadow_alpha=0.64, shadow_dy=14)
    else:
        c169 = alpha_blend_over(bg_169, pb169, x=150, y=1080 - pb169.shape[0] + 18, rim_blue=0.22)
        c169 = alpha_blend_over(c169, t169, x=1920 - t169.shape[1] - 235, y=200, shadow_alpha=0.64, shadow_dy=14)
    cv2.imwrite(str(out / "cover_bilibili_16x9.png"), c169)

    # 3:4 and 6:7
    for name, W, H, tw, ty, ph, px, ysh in [
        ("cover_xhs_douyin_3x4.png", 1080, 1440, 870, 34, 625, 465, 130),
        ("cover_shipinhao_6x7.png",  1080, 1260, 790, 24, 545, 515, 115),
    ]:
        sc = (H + ysh) / float(bh_r)
        bgs = cv2.resize(bg_raw, (int(round(bw_r * sc)), int(round(bh_r * sc))), interpolation=cv2.INTER_LANCZOS4)
        cx = int(round(bgs.shape[1] * 0.515))
        x0 = max(0, min(bgs.shape[1] - W, cx - W // 2))
        bgv = bgs[0:H, x0:x0 + W].copy()
        pb = prep_portrait(portrait, ph, black_floor=args.black_floor, gamma=0.92 if args.black_floor else 1.0)
        res = alpha_blend_over(bgv, pb, x=px, y=H - pb.shape[0] + 18, rim_blue=0.22)
        tv = resize_rgba_w(title, tw)
        res = alpha_blend_over(res, tv, x=(W - tv.shape[1]) // 2, y=ty, shadow_alpha=0.66, shadow_dy=14)
        cv2.imwrite(str(out / name), res)
    print("Exported 16:9, 3:4, and 6:7 covers ->", out)


if __name__ == "__main__":
    main()
