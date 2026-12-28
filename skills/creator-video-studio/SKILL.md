---
name: creator-video-studio
description: >-
  Complete, editor-agnostic creator video production Skill package covering HKR
  story discovery, A/B-roll timeline co-creation, rough cut & timecoded review,
  20-30s style-proof packaging, WhisperX bilingual subtitles, camera Log/LUT
  color verification, -14 LUFS stereo loudness & anti-phase-cancellation audio,
  3-ratio real-frame covers, and automated local media QC scripts.
---

# Creator Video Studio Workflow

An editor-agnostic, creator-first AI production Skill designed to keep creative voice and authentic pacing in the creator's hands while automating media indexing, audio/video QC, bilingual ASS/SRT subtitles, and multi-platform packaging.

## Package Structure (Read On Demand)

| Module | Path | Role |
| :--- | :--- | :--- |
| **Editing Styles & A/B-Roll** | [references/styles.md](references/styles.md) | 7 genre playbooks (talking-head, tech, travel, documentary, live music, annual recap, personal brand), A/B-roll timeline schema, documentary storytelling checklist |
| **Hooks, Subtitles & Camera Logs** | [references/presets.md](references/presets.md) | HKR hook patterns, 80%/15%/5% bilingual subtitle baseline, DJI D-Log / D-Log M / Apple Log 2 verification table |
| **Packaging, Audio & Delivery QC** | [references/finish.md](references/finish.md) | 20–30s style-proof gate, WhisperX alignment, 48kHz/24-bit stereo anti-phase-cancellation, -14 LUFS loudness, free commercial music licensing (NCS/Uppbeat), 4K non-destructive NLE delivery checklist |
| **Local Tooling Guide** | [references/tools.md](references/tools.md) | Usage guide for `scripts/studio.py` (`doctor / scan / qc / subs / demo`) and dynamic graphics (HTML/CSS/SVG, HyperFrames, Remotion) |
| **Media & Subtitle CLI** | [scripts/studio.py](scripts/studio.py) | Reusable Python CLI for cached `ffprobe`/`exiftool` media scanning, EBU R128 loudness + black/freeze/silence QC, bilingual SRT + dual-style ASS generation, and subtitle layout demo rendering |
| **Subtitle Templates** | [assets/base.ass](assets/base.ass), [assets/cues.json](assets/cues.json) | Bilingual ASS styling template and JSON cue schema |
| **Full Standalone Prompt** | [PROMPT.md](PROMPT.md) | Complete 12 KB battle-tested 5-stage prompt for web chat AIs |

## Core Principles & Guardrails

1. **Preserve Originals & 4K Editability**: Never overwrite raw footage, source NLE projects, or hidden tracks. Prefer direct-linked raw clips per cut over baking the entire timeline into a single flattened video + audio track.
2. **Prove on 20–30s First**: Before packaging a full video, always produce a representative **20–30 second style proof** covering the hardest scenes to lock in pacing, LUTs, bilingual subtitle layout, and audio balance.
3. **Verify Every Camera Curve & Audio Track**: Never trust container `BT.709` tags blindly — inspect frames/metadata per clip for D-Log / D-Log M / Apple Log 2. Standardize stems to **48kHz / 24-bit stereo** so embedded camera audio and external vocal tracks never phase-cancel.
4. **Human-in-the-Loop Publishing**: Automate 3-ratio real-frame covers (`16:9` / `3:4` / `6:7`), de-AI-ified platform copy, and draft prep (pairs seamlessly with `tools/creator-publish-studio/`), while leaving the final Publish click to the creator.

## 5-Stage Production Pipeline

1. **Story Discovery (HKR)**: Surface **H**umor/contrast, **K**nowledge/takeaway, and **R**esonance/emotion; lock one sentence of viewer value and pick opening hooks (`references/presets.md`).
2. **A/B-Roll Timeline & Optional Cutaway Menu**: Pair spoken script with B-roll intents, privacy checks, and an explicit "optional add-ons" checklist (cold open hooks, cutaways, callbacks) for creator sign-off (`references/styles.md`).
3. **Continuous Rough Cut & Timecoded Review**: Trim stumbles while preserving breath pauses and full musical phrases; deliver `MM:SS | observation | impact | concrete fix` for review passes.
4. **Packaging, Subtitles, Color & Loudness**: Run `scripts/studio.py scan` & `qc`, build bilingual SRT/ASS (`scripts/studio.py subs`), verify LUTs and `-14 LUFS / -1 dBTP` loudness, check faces against blur/masks (`references/finish.md`).
5. **3-Ratio Covers & Multi-Platform Copy**: Real high-clarity frames (no plastic AI faces), distinct platform positioning, authentic human voice, human-clicked publish.
