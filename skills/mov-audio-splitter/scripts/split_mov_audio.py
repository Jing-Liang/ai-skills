#!/usr/bin/env python3
"""
Reusable lossless audio splitter & metadata tagger for OBS screen/audio recordings.
Human prerequisites: Audio MIDI routing + playlist + OBS capture (.mov/.mp4/.mkv).
Source files are STRICTLY READ-ONLY.

Commands:
  detect <video> [--noise -45dB] [--min-sil 1.5]   -> Probe stream & print candidate silence segments
  sample <video> --segments segs.json --out dir    -> Extract 30s lossless audition clips per segment
  split  <video> --tracks tracks.json --out dir    -> Lossless -c:a copy (.m4a) with padding, tags & verify
"""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    for mac_fallback in [
        "/Applications/VideoFusion-macOS.app/Contents/Resources/ffmpeg",
        "/Applications/Fixo.app/Contents/MacOS/ffmpeg",
    ]:
        if os.path.isfile(mac_fallback):
            return mac_fallback
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        raise RuntimeError("ffmpeg not found. Install ffmpeg or imageio-ffmpeg.")


def sanitize_filename(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*]', " ", name)
    return re.sub(r"\s+", " ", name).strip()


def probe_duration(ff: str, src: str) -> float:
    r = subprocess.run([ff, "-hide_banner", "-i", src], stderr=subprocess.PIPE, text=True, errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        raise RuntimeError("Could not parse duration from source media.")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def cmd_detect(args):
    ff = find_ffmpeg()
    total = probe_duration(ff, args.video)
    cmd = [
        ff, "-hide_banner", "-vn", "-i", args.video,
        "-af", f"silencedetect=noise={args.noise}:d={args.min_sil}",
        "-f", "null", "-",
    ]
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace")
    silences = []
    cur_start = None
    for line in r.stderr.splitlines():
        ms = re.search(r"silence_start:\s*([\d.]+)", line)
        me = re.search(r"silence_end:\s*([\d.]+)", line)
        if ms:
            cur_start = float(ms.group(1))
        elif me and cur_start is not None:
            silences.append((cur_start, float(me.group(1))))
            cur_start = None
    if cur_start is not None:
        silences.append((cur_start, total))

    segments = []
    pos = 0.0
    for s_start, s_end in silences:
        if s_start - pos >= 3.0:
            dur = round(s_start - pos, 2)
            segments.append({
                "index": len(segments) + 1,
                "start": round(pos, 2),
                "end": round(s_start, 2),
                "duration": dur,
                "short_warning": dur < 60.0,
            })
        pos = s_end
    if total - pos >= 3.0:
        dur = round(total - pos, 2)
        segments.append({
            "index": len(segments) + 1,
            "start": round(pos, 2),
            "end": round(total, 2),
            "duration": dur,
            "short_warning": dur < 60.0,
        })

    result = {"source": os.path.abspath(args.video), "total_duration": round(total, 2), "segments": segments}
    if args.out:
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_sample(args):
    ff = find_ffmpeg()
    data = json.loads(Path(args.segments).read_text(encoding="utf-8"))
    segs = data["segments"] if isinstance(data, dict) else data
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for seg in segs:
        idx = seg["index"]
        start = float(seg["start"]) + float(args.offset)
        dur = min(float(args.dur), max(5.0, float(seg["end"]) - start))
        dst = out_dir / f"sample_{idx:02d}_{int(start)}s.m4a"
        subprocess.run(
            [ff, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{start:.2f}", "-i", args.video, "-t", f"{dur:.2f}", "-vn", "-c:a", "copy", str(dst)],
            check=True,
        )
        print(f"Sampled #{idx:02d} -> {dst} ({dur:.1f}s)")


def cmd_split(args):
    """
    tracks.json schema:
    [
      {"track": 1, "start": 5.3, "end": 259.8, "title": "Call your name <Gv>", "artist": "Hiroyuki Sawano", "album": "Attack on Titan OST"}
    ]
    """
    ff = find_ffmpeg()
    total = probe_duration(ff, args.video)
    tracks = json.loads(Path(args.tracks).read_text(encoding="utf-8"))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    ext = "mp3" if args.format == "mp3" else "m4a"
    delivered = []
    for t in tracks:
        num = int(t["track"])
        ss = max(0.0, float(t["start"]) - float(args.lead_in))
        ee = min(total, float(t["end"]) + float(args.tail))
        dur = max(1.0, ee - ss)
        title = t["title"]
        artist = t.get("artist", "Unknown Artist")
        album = t.get("album", "")
        fname = sanitize_filename(f"{num:02d} - {title} - {artist}") + f".{ext}"
        dst = out_dir / fname

        cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", args.video, "-t", f"{dur:.2f}", "-vn"]
        if ext == "m4a":
            cmd += ["-c:a", "copy"]
        else:
            cmd += ["-c:a", "libmp3lame", "-q:a", "2"]
        cmd += [
            "-metadata", f"title={title}",
            "-metadata", f"artist={artist}",
            "-metadata", f"track={num}",
        ]
        if album:
            cmd += ["-metadata", f"album={album}"]
        cmd.append(str(dst))
        subprocess.run(cmd, check=True)

        actual = probe_duration(ff, str(dst))
        delivered.append({"track": num, "title": title, "artist": artist, "file": str(dst), "duration": round(actual, 2)})
        print(f"OK #{num:02d} ({actual:.1f}s) -> {dst.name}")

    print(f"\nExported {len(delivered)} tracks to {out_dir} (source video untouched).")


def main():
    ap = argparse.ArgumentParser(description="OBS recording lossless audio splitter & tagger")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_det = sub.add_parser("detect")
    p_det.add_argument("video")
    p_det.add_argument("--noise", default="-45dB")
    p_det.add_argument("--min-sil", type=float, default=1.5)
    p_det.add_argument("--out", default="")

    p_sam = sub.add_parser("sample")
    p_sam.add_argument("video")
    p_sam.add_argument("--segments", required=True)
    p_sam.add_argument("--out", required=True)
    p_sam.add_argument("--offset", type=float, default=20.0)
    p_sam.add_argument("--dur", type=float, default=30.0)

    p_spl = sub.add_parser("split")
    p_spl.add_argument("video")
    p_spl.add_argument("--tracks", required=True)
    p_spl.add_argument("--out", required=True)
    p_spl.add_argument("--format", choices=["m4a", "mp3"], default="m4a")
    p_spl.add_argument("--lead-in", type=float, default=0.25)
    p_spl.add_argument("--tail", type=float, default=0.7)

    args = ap.parse_args()
    {"detect": cmd_detect, "sample": cmd_sample, "split": cmd_split}[args.cmd](args)


if __name__ == "__main__":
    main()
