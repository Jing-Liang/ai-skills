#!/usr/bin/env python3
"""
Reusable Frame Picker for creator-publish-studio
Scans source videos (A-roll / on-site vlog / B-roll) to automatically select
sharp, well-lit, expressive portrait frames & cinematic background scene frames,
saving individual PNG/JPGs plus labeled contact sheets for quick human selection.
"""
from __future__ import annotations
import argparse, json, subprocess, sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FF = "/Users/yourname/Codex/AI-Projects/life/File-Organizer/tools/media/bin/ffmpeg"
FP = "/Users/yourname/Codex/AI-Projects/life/File-Organizer/tools/media/bin/ffprobe"


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [FP, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        text=True,
    ).strip()
    return float(out)


def extract_frame_bgr(path: Path, ts: float, vf: str | None = None) -> np.ndarray | None:
    cmd = [FF, "-v", "error", "-ss", f"{ts:.3f}", "-i", str(path), "-frames:v", "1"]
    if vf:
        cmd += ["-vf", vf]
    cmd += ["-f", "image2pipe", "-vcodec", "png", "pipe:1"]
    raw = subprocess.check_output(cmd)
    if not raw:
        return None
    arr = np.frombuffer(raw, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def score_portrait(bgr: np.ndarray, face_cascade) -> tuple[float, tuple[int, int, int, int] | None]:
    h, w = bgr.shape[:2]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    small_w = 640
    scale = small_w / float(w)
    small = cv2.resize(gray, (small_w, int(h * scale)))
    faces = face_cascade.detectMultiScale(small, scaleFactor=1.12, minNeighbors=5, minSize=(70, 70))
    if len(faces) == 0:
        return -1.0, None
    # Pick largest face
    fx, fy, fw, fh = max(faces, key=lambda f: f[2] * f[3])
    # Map back to full resolution
    fx, fy, fw, fh = int(fx / scale), int(fy / scale), int(fw / scale), int(fh / scale)
    roi = gray[max(0, fy):min(h, fy + fh), max(0, fx):min(w, fx + fw)]
    if roi.size == 0:
        return -1.0, None
    # Sharpness (Laplacian variance on face ROI)
    sharp = float(cv2.Laplacian(roi, cv2.CV_64F).var())
    # Brightness sanity (avoid dark shadows or blown highlights)
    mean_luma = float(np.mean(roi))
    luma_score = 1.0 - min(abs(mean_luma - 135.0) / 135.0, 0.9)
    # Face area sweet spot (4% - 22% of frame)
    area_ratio = (fw * fh) / float(w * h)
    size_score = min(area_ratio / 0.08, 1.4)
    # Favor slightly non-edge faces
    cx = (fx + fw / 2.0) / w
    center_score = 1.0 - min(abs(cx - 0.5) * 1.4, 0.6)
    score = sharp * luma_score * size_score * center_score
    return score, (fx, fy, fw, fh)


def make_contact_sheet(items: list[dict], out_path: Path, cols: int = 3, cell_w: int = 640, cell_h: int = 360):
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (18, 22, 30))
    draw = ImageDraw.Draw(sheet)
    font_path = Path(__file__).parent / "fonts/SourceHanSansCN-Heavy.ttf"
    if not font_path.exists():
        font_path = Path("/System/Library/Fonts/PingFang.ttc")
    try:
        font = ImageFont.truetype(str(font_path), 24)
        font_sm = ImageFont.truetype(str(font_path), 16)
    except Exception:
        font = ImageFont.load_default()
        font_sm = font

    for idx, it in enumerate(items):
        r, c = divmod(idx, cols)
        im = Image.open(it["path"]).convert("RGB")
        im.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)
        # Center crop/paste cleanly
        canvas = Image.new("RGB", (cell_w, cell_h), (10, 12, 18))
        ox = (cell_w - im.width) // 2
        oy = (cell_h - im.height) // 2
        canvas.paste(im, (ox, oy))
        sheet.paste(canvas, (c * cell_w, r * cell_h))
        # Badge overlay
        bx, by = c * cell_w + 14, r * cell_h + 12
        draw.rounded_rectangle([bx, by, bx + 110, by + 38], radius=8, fill=(11, 92, 255))
        draw.text((bx + 14, by + 6), it["id"], fill=(255, 255, 255), font=font)
        # Bottom caption bar
        draw.rectangle([c * cell_w, (r + 1) * cell_h - 34, (c + 1) * cell_w, (r + 1) * cell_h], fill=(8, 12, 22))
        draw.text((c * cell_w + 12, (r + 1) * cell_h - 28), it["label"], fill=(225, 235, 255), font=font_sm)

    sheet.save(out_path, quality=92)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True, help="JSON file describing portrait sources & scene shots")
    ap.add_argument("--out-dir", required=True, help="Output directory for candidate images and contact sheets")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cascade_path = str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml")
    face_cascade = cv2.CascadeClassifier(cascade_path)

    # 1. Portrait extraction
    portrait_items = []
    p_idx = 1
    for src in cfg.get("portrait_sources", []):
        vpath = Path(src["path"])
        vf = src.get("vf")
        if "timestamps" in src:
            # Scan a small ±0.35s window around each curated timestamp to pick the sharpest eye-open frame
            for label_hint, center_ts in src["timestamps"]:
                best = (-1.0, center_ts, None)
                for off in (-0.30, -0.15, 0.0, 0.15, 0.30):
                    ts = max(0.1, center_ts + off)
                    bgr = extract_frame_bgr(vpath, ts, vf=vf)
                    if bgr is None:
                        continue
                    sc, box = score_portrait(bgr, face_cascade)
                    if sc > best[0]:
                        best = (sc, ts, bgr)
                if best[2] is not None:
                    pid = f"P{p_idx:02d}"
                    fp = out_dir / f"{pid}.jpg"
                    cv2.imwrite(str(fp), best[2], [int(cv2.IMWRITE_JPEG_QUALITY), 95])
                    portrait_items.append({
                        "id": pid,
                        "path": str(fp),
                        "source": vpath.name,
                        "ts": round(best[1], 2),
                        "score": round(best[0], 1),
                        "label": f"{pid} | {label_hint} ({best[1]:.1f}s)",
                    })
                    p_idx += 1
        else:
            dur = probe_duration(vpath)
            step = float(src.get("step", 2.0))
            top_k = int(src.get("top_k", 3))
            scored = []
            ts = float(src.get("start", 1.0))
            end = min(dur - 0.5, float(src.get("end", dur - 0.5)))
            while ts <= end:
                bgr = extract_frame_bgr(vpath, ts, vf=vf)
                if bgr is not None:
                    sc, _ = score_portrait(bgr, face_cascade)
                    if sc > 0:
                        scored.append((sc, ts, bgr))
                ts += step
            scored.sort(key=lambda x: x[0], reverse=True)
            chosen = []
            for item in scored:
                if all(abs(item[1] - c[1]) >= float(src.get("min_gap", 3.0)) for c in chosen):
                    chosen.append(item)
                if len(chosen) >= top_k:
                    break
            for sc, cts, bgr in chosen:
                pid = f"P{p_idx:02d}"
                fp = out_dir / f"{pid}.jpg"
                cv2.imwrite(str(fp), bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
                portrait_items.append({
                    "id": pid,
                    "path": str(fp),
                    "source": vpath.name,
                    "ts": round(cts, 2),
                    "score": round(sc, 1),
                    "label": f"{pid} | {src.get('tag', vpath.stem)} ({cts:.1f}s)",
                })
                p_idx += 1

    # 2. Scene background extraction
    scene_items = []
    for s_idx, scfg in enumerate(cfg.get("scene_shots", []), start=1):
        vpath = Path(scfg["path"])
        bgr = extract_frame_bgr(vpath, float(scfg["ts"]), vf=scfg.get("vf"))
        if bgr is None:
            continue
        sid = f"S{s_idx:02d}"
        fp = out_dir / f"{sid}.jpg"
        cv2.imwrite(str(fp), bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        scene_items.append({
            "id": sid,
            "path": str(fp),
            "source": vpath.name,
            "ts": float(scfg["ts"]),
            "label": f"{sid} | {scfg['label']}",
        })

    if portrait_items:
        make_contact_sheet(portrait_items, out_dir / "portraits_sheet.jpg", cols=3)
    if scene_items:
        make_contact_sheet(scene_items, out_dir / "scenes_sheet.jpg", cols=3)

    manifest = {"portraits": portrait_items, "scenes": scene_items}
    (out_dir / "candidates_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Extracted {len(portrait_items)} portraits + {len(scene_items)} scenes -> {out_dir}")


if __name__ == "__main__":
    main()
