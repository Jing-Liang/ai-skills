#!/usr/bin/env python3
"""
Reusable web media encoder & audio-stream auditor for personal-site-builder.
- Images: generates 840px main WebP, 480px grid thumb WebP, and 24px base64 LQIP.
- Videos: encodes 854px H.264 yuv420p +faststart with optional 80k AAC stereo audio & smooth fades.
- Audit: probes published MP4s to verify real audio streams match `filmAudio` metadata.
"""
import argparse, base64, io, json, os, re, shutil, subprocess, sys
from PIL import Image, ImageOps


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        raise RuntimeError("ffmpeg not found in PATH and imageio_ffmpeg is not installed.")


def encode_image(src: str, out_main: str, out_thumb: str) -> dict:
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    w, h = im.size
    portrait = h > w * 1.05
    os.makedirs(os.path.dirname(out_main), exist_ok=True)
    os.makedirs(os.path.dirname(out_thumb), exist_ok=True)

    m = im.copy()
    m.thumbnail((840, 840), Image.Resampling.LANCZOS)
    m.save(out_main, "WEBP", quality=84)

    t = im.copy()
    t.thumbnail((480, 480), Image.Resampling.LANCZOS)
    t.save(out_thumb, "WEBP", quality=78)

    lq = im.copy()
    lq.thumbnail((24, 24), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    lq.save(buf, "WEBP", quality=45)
    lqip = "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    return {"portrait": portrait, "size": m.size, "lqip": lqip}


def probe_video(ff: str, path: str) -> tuple[float, bool]:
    r = subprocess.run([ff, "-i", path], stderr=subprocess.PIPE, text=True)
    err = r.stderr
    dur = 10.0
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", err)
    if m:
        dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    has_audio = bool(re.search(r"Stream #\d+:\d+.*Audio:", err))
    return dur, has_audio


def encode_video(src: str, out_mp4: str, ss: float = 0.0, duration: float = 5.0, mute: bool = False) -> dict:
    ff = find_ffmpeg()
    total_dur, src_audio = probe_video(ff, src)
    clip_dur = min(duration, max(1.5, total_dur - 0.1))
    start = min(ss, max(0.0, total_dur - clip_dur - 0.1))
    fade_out = max(0.2, clip_dur - 0.25)
    keep_audio = src_audio and not mute

    os.makedirs(os.path.dirname(out_mp4) or ".", exist_ok=True)
    vf = "scale='if(gte(iw,ih),min(854,iw),-2)':'if(gte(iw,ih),-2,min(854,ih))',scale=trunc(iw/2)*2:trunc(ih/2)*2"
    cmd = [
        ff, "-y", "-ss", f"{start:.2f}", "-i", src, "-t", f"{clip_dur:.2f}",
        "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
        "-b:v", "580k", "-maxrate", "820k", "-bufsize", "1200k",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
    ]
    if keep_audio:
        cmd += ["-af", f"afade=t=in:st=0:d=0.18,afade=t=out:st={fade_out:.2f}:d=0.25", "-c:a", "aac", "-b:a", "80k", "-ac", "2"]
    else:
        cmd += ["-an"]
    cmd.append(out_mp4)
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return {"out": out_mp4, "filmAudio": keep_audio, "bytes": os.path.getsize(out_mp4)}


def main():
    ap = argparse.ArgumentParser(description="Encode web-ready images (3-tier WebP+LQIP) or faststart videos.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_img = sub.add_parser("image")
    p_img.add_argument("src")
    p_img.add_argument("--main", required=True)
    p_img.add_argument("--thumb", required=True)

    p_vid = sub.add_parser("video")
    p_vid.add_argument("src")
    p_vid.add_argument("--out", required=True)
    p_vid.add_argument("--ss", type=float, default=0.0)
    p_vid.add_argument("--dur", type=float, default=5.0)
    p_vid.add_argument("--mute", action="store_true")

    p_aud = sub.add_parser("audit-audio", help="Probe an MP4 and report whether an audio stream exists")
    p_aud.add_argument("mp4")

    args = ap.parse_args()
    if args.cmd == "image":
        print(json.dumps(encode_image(args.src, args.main, args.thumb), ensure_ascii=False))
    elif args.cmd == "video":
        print(json.dumps(encode_video(args.src, args.out, args.ss, args.dur, args.mute), ensure_ascii=False))
    elif args.cmd == "audit-audio":
        dur, has_audio = probe_video(find_ffmpeg(), args.mp4)
        print(json.dumps({"mp4": args.mp4, "duration": round(dur, 2), "hasAudio": has_audio}))


if __name__ == "__main__":
    main()
