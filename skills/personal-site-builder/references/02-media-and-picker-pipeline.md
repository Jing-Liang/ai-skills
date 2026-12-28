# 02 · Media Archive Auditing, Encoding & `<18 MB` Interactive Picker Pipeline

## 1. Strict Read-Only Archive Auditing

When curating across personal NAS drives (`/Volumes/sata*`), old phone backups, and macOS Photos (`~/Pictures/Photos Library.photoslibrary`):
- **Never write, rename, or delete inside source directories.**
- **macOS `Photos.sqlite` iCloud Derivative Recovery**: For iCloud-optimized photos where `originals/` is missing locally, inspect local high-res derivatives at:
  - `resources/derivatives/{UUID[0]}/{UUID}_1_105_c.jpeg` (primary high-res)
  - `resources/derivatives/{UUID[0]}/{UUID}_1_102_o.jpeg`
  - `resources/derivatives/masters/{UUID[0]}/{UUID}_4_5005_c.jpeg` (thumbnail fallback — flag resolution transparently and export full-res before publishing if selected!)
- **Multi-City Mixed Trip Trap**: Travel folders frequently mix two cities from the same trip (e.g., Malta + Dubai, Chongqing + Chengdu, Zurich + Prague). Always separate by capture date/GPS AND visually inspect contact sheets before presenting candidates.
- **Privacy & Identity Guardrails**: Never include colleagues' private closeups, private weddings, passports/IDs, or wrong-person shots; verify the creator's visual identity (outfit/face) across frames.

## 2. Three-Tier Image Pipeline (0ms Perceived Switching)

Use `scripts/encode_web_media.py` to generate 3 tiers per postcard:
1. **Inline LQIP** (`24px` WebP q=45, ~150 bytes base64 in `travel-lqip.json`) — instant blur placeholder on first paint.
2. **Grid Thumbnail** (`480px` max side WebP q=78, ~18–25 KB in `public/assets/travel/thumbs/<id>.webp`) — fast wall loading + immediate swap fallback.
3. **Main Postcard** (`840px` max side WebP q=84, ~40–90 KB in `public/assets/travel/<id>.webp`) — preloaded quietly for neighbors (`[+1, -1, +2]`) 120ms after idle so clicking Next/Prev feels instantaneous.

## 3. Original-Audio Fast-Start Web Video Pipeline

- **HD Publishing Spec**: `854px` long edge (even dimensions `trunc(iw/2)*2`), H.264 `yuv420p`, `-b:v 580k -maxrate 820k -bufsize 1200k`, **`-movflags +faststart`** (critical so playback starts immediately without downloading the whole MP4!).
- **Original Audio Spec**: Keep original stereo audio by default (`-c:a aac -b:a 80k -ac 2`) with smooth fade-in/out (`afade=t=in:st=0:d=0.18,afade=t=out:st=<dur-0.25>:d=0.25`). If the user marks a clip "Mute on publish", strip audio cleanly via `-c:v copy -an -movflags +faststart`.
- **Strict `filmAudio` Audit**: Before deploy, probe every published MP4 with `ffmpeg -i` / `ffprobe` and set `filmAudio: true` **only if an actual Audio stream exists** — prevents showing a broken `🔇 Tap for Sound` button on silent drone/timelapse clips.
- **Modal UX**: Autoplay `muted = true` (Safari/WeChat compliant) with a clear `🔇 点击开启原声 / 🔊 已开启原声` pill synced to `volumechange`. Beneath the video, render a **paired mini postcard thumbnail + caption card** (`.vid-postcard-ref`) so postcard copy never feels mismatched with a different video scene from the same city.

## 4. The `<18 MB` Single-Page Interactive HTML Media Picker Pattern

Because artifact/preview viewers often enforce a **20 MB hard display limit** (and multi-batch pickers exhaust the user), consolidate review rounds into **one self-contained tabbed HTML picker strictly under 18 MB**:
- **Dual-Bitrate Strategy**: Keep `854px` `580k+80k` HD MP4s locally for publishing, while encoding HTML-inline micro previews at **`320px` long edge, `15fps`, `58k` H.264 + `26k` mono 22kHz AAC** (~50 KB per 5s clip!) and `380px` WebP q=74 thumbnails (~10 KB).
- **On-Demand Video Mounting**: Render lightweight poster `<img>` cards initially and inject `<video autoplay controls>` only when clicked (auto-pausing any previously playing video) so 60–200 clips scroll at 60fps.
- **Essential Picker Features**:
  - **6–8 candidates per city** with side-by-side comparison (`当前线上` live cover + `📌 上轮保底` pinned fallback right in slot #1).
  - **`📌 暂定所选保底，再看更多`** toggle so the user never loses a "pretty good" candidate when asking for more options.
  - **`🔇 上线时静音`**, **`都不满意` / `先不配影像` / `保留原图`**, and a **`💡 手动线索`** text input per city.
  - **`localStorage` auto-save**, sticky bottom 1-click Copy bar + modal textarea view, and **2-click inline reset** (`再点一次确认清空`, never `window.confirm()`, which sandboxed iframes block!).
  - Use semantic CSS variables only (zero `:root` overrides when embedding inside host artifact viewers).
