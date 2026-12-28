---
name: mov-audio-splitter
description: >-
  Turn continuous OBS screen/audio recordings (.mov/.mp4/.mkv) into cleanly split,
  accurately titled, lossless standalone audio files (.m4a by default, optional .mp3/.wav)
  with full track metadata. Designed as the automated second half of a creator audio workflow
  after human setup (Audio MIDI routing + playlist + OBS capture).
---

# Creator Audio Recording Splitter & Tagger (`mov-audio-splitter`)

Automates everything **after** recording a multi-track audio session in OBS—eliminating the tedious loop of importing giant `.mov` captures into an NLE (CapCut/Jianying/Premiere), manually finding track cuts, exporting one song at a time, and typing metadata by hand.

## Human Prerequisites (What You Do First)

This skill intentionally keeps playback and capture in the creator's hands and automates the post-recording pipeline. Before triggering the skill, complete these three setup/capture steps:

1. **Audio MIDI Setup (`音频 MIDI 设置`)**: Configure macOS Audio MIDI Setup (e.g., a Multi-Output Device with a virtual loopback driver such as BlackHole, or your OS system-audio capture device) so system playback routes cleanly into OBS while remaining audible if needed.
2. **Curate a Playlist (`播放列表`)**: Line up the songs, OSTs, or BGM tracks you want to capture in your media player.
3. **Record with OBS (`OBS 录制`)**: Capture the playback session into a single continuous `.mov` (or `.mp4` / `.mkv`) file—even if multiple tracks are recorded back-to-back or a track is accidentally replayed/scrubbed.

Once the recording stops, hand the file (or folder) to your AI agent and this skill takes over.

---

## Core Principles & Guardrails

- **Original Files Are Strictly Read-Only**: Never delete or modify the source `.mov` automatically; only clean it up after explicit user confirmation.
- **Lossless Stream Copy by Default**: Extract directly from the original audio stream (`-vn -c:a copy` to `.m4a`) with zero generational compression loss. Only transcode to `.mp3` or `.wav` when explicitly requested.
- **Verify Boundaries—Never Blind-Split on Silence**: Silence detection only yields *candidate* cuts. Always inspect/audition around boundaries to distinguish:
  - True track transitions,
  - **Genuine musical pauses inside a track** (must stay intact within the song), and
  - **Accidental short replays, false starts, or scrubber-seek artifacts** (must be skipped cleanly).
- **Accurate Naming & Complete Tags**: Identify exact track titles, version/edition suffixes (e.g., `<Gv>`, `<TFSv>`, `Remix`, `Live`), and artists. Sanitize filesystem-unsafe characters (`/`, `:`, `<`, `>`), and embed complete `title`, `artist`, `album`, and `track` tags.

## Reusable CLI Helper (`scripts/split_mov_audio.py`)

Run directly to automate detection, preview sampling, and lossless metadata export:

```bash
# 1. Detect candidate silence boundaries (-45dB / 1.5s) and flag short (<60s) segments
python3 scripts/split_mov_audio.py detect ~/Movies/session.mov --out segs.json

# 2. Extract 30s lossless preview clips per segment for audition & song identification
python3 scripts/split_mov_audio.py sample ~/Movies/session.mov --segments segs.json --out ./samples

# 3. Losslessly split confirmed tracks (.m4a stream-copy) with 0.25s lead-in / 0.7s tail & full tags
python3 scripts/split_mov_audio.py split ~/Movies/session.mov --tracks tracks.json --out ./OST_Audio
```

## Standard Workflow

1. **Locate the Source Recording**
   - Use the user-provided file path; if the user only says *"the latest recording in Movies"*, inspect the default capture folder (e.g., `~/Movies/*.mov`) by modification time.
   - For incremental *"append one more track"* requests, detect the existing themed output folder and continue track numbering seamlessly.
2. **Probe Audio Streams & Detect Candidate Silence Boundaries**
   - Locate `ffmpeg` from `PATH` (or bundled app binaries if unavailable on macOS).
   - Run audio-only silence detection (`-vn -af silencedetect=noise=-45dB:d=1.5`, refining tricky edges at `-50dB:d=0.2`) to map total duration, codec, and candidate segment boundaries.
3. **Identify Each Track & Confirm Exact Cuts**
   - If the recording video shows player titles, sample 1–2 frames; for black/static OBS scenes, extract lightweight 25–35s preview clips (`-c:a copy`) to identify lyrics/melody and cross-check official titles, version tags, and runtimes online.
   - Always spot-check suspiciously short segments (`< 60s`) or mid-track dips so stray seeks are removed while dramatic rests stay inside the track.
4. **Lossless Split, Tagging & Verification**
   - Create a tidy sibling folder (e.g., `YYYY-MM-DD_<Theme>_Audio/`) and export numbered files (`01 - <Title> - <Artist>.m4a`).
   - Pad cuts gently (~`0.2–0.3s` lead-in, `0.6–0.8s` reverb tail) to avoid clipped attacks or abrupt fade cutoffs.
   - Verify every exported file's duration and `title / artist / album / track` metadata with `ffmpeg -i`.
5. **Concise Delivery**
   - Present a clean tracklist table (track #, title, artist, source timestamp range, duration, file link), explicitly noting any skipped false starts or preserved mid-track pauses.
   - Offer optional next steps: `.mp3` conversion, metadata tweaks, or cleaning up the large source `.mov`.
