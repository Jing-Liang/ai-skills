# Jing Liang's AI Skills & Creator Tools Pack

A curated, open-source collection of practical AI agent skills and local-first tools distilled from 10 years in **3GPP 5G/6G mobile communications standardization**, **independent video creation**, **personal web engineering**, and **multi-AI daily collaboration**.

Built to be **fast, self-contained, and dual-use**:
- **For Coding / Agent Users** (Codex, Antigravity, Claude Code, Cursor, GrokBot): drop `skills/<name>/` into your local skills directory.
- **For Everyday Web Chat Users** (ChatGPT, Gemini, Claude, DeepSeek, Kimi): copy any **full-fidelity `PROMPT.md`** directly and paste into chat — preserving the complete workflow, parameters, and guardrails with zero install needed.

## Included AI Skills (8)

| Skill | Category | Skill / Full Prompt | What It Solves | Zero-Lock-In Highlights |
| :--- | :--- | :--- | :--- | :--- |
| [`3gpp-cr-review`](skills/3gpp-cr-review/) | 3GPP Standards | [`SKILL.md`](skills/3gpp-cr-review/SKILL.md) · [`PROMPT.md`](skills/3gpp-cr-review/PROMPT.md) | Audits RAN2 Change Requests against the official Handbook & spec baseline with verbatim diffs | v2 HTML report: top verdict banner, checkable fix list, 3-color severity (`shall`/rec./ask), 1-click Copy |
| [`3gpp-agenda-analysis`](skills/3gpp-agenda-analysis/) | 3GPP Standards | [`SKILL.md`](skills/3gpp-agenda-analysis/SKILL.md) · [`PROMPT.md`](skills/3gpp-agenda-analysis/PROMPT.md) | Synthesizes multi-company 3GPP proposals into concise Chinese notes paired with exact English quotes & TDoc IDs | Fast folder mode works directly on any `.docx` folder; bidirectional coverage check; editable Word + HTML |
| [`3gpp-patent-search`](skills/3gpp-patent-search/) | Standards & IP | [`SKILL.md`](skills/3gpp-patent-search/SKILL.md) · [`PROMPT.md`](skills/3gpp-patent-search/PROMPT.md) | Integrated 3GPP standard-tracking + global patent landscaping | **Pluggable DB architecture**: works free out of the box (Google Patents / Lens / Espacenet / 3GPP FTP) |
| [`3gpp-diagram`](skills/3gpp-diagram/) | Engineering Visuals | [`SKILL.md`](skills/3gpp-diagram/SKILL.md) · [`PROMPT.md`](skills/3gpp-diagram/PROMPT.md) | Generates clean, white-background editable SVG protocol & topology figures + 3000px PNG previews | Zero external design dependencies; native editable `<text>` & `<g>` layers |
| [`creator-video-studio`](skills/creator-video-studio/) | Video & Media | [`SKILL.md`](skills/creator-video-studio/SKILL.md) · [`PROMPT.md`](skills/creator-video-studio/PROMPT.md) | Complete 5-stage creator video workflow (HKR, A/B-roll, 20–30s style proof, WhisperX bilingual subtitles, LUTs, -14 LUFS audio, 3-ratio covers) | Full-fidelity 11 KB battle-tested prompt; editor-agnostic (CapCut/Jianying, Premiere, DaVinci, Remotion) |
| [`mov-audio-splitter`](skills/mov-audio-splitter/) | Creator Audio | [`SKILL.md`](skills/mov-audio-splitter/SKILL.md) · [`PROMPT.md`](skills/mov-audio-splitter/PROMPT.md) | **Human does Audio MIDI routing + playlist + OBS capture**; skill automates silence detection, false-start filtering, track/artist ID & lossless `.m4a` export | Pure `ffmpeg` stream-copy (`-c:a copy`), exact boundary padding, source `.mov` strictly read-only |
| [`ai-hq-starter`](skills/ai-hq-starter/) | Multi-AI Workflow | [`SKILL.md`](skills/ai-hq-starter/SKILL.md) · [`PROMPT.md`](skills/ai-hq-starter/PROMPT.md) | Shared-brain Git repository protocol (`NOW.md` + `preferences/` + 4-line Handoff cards) across multiple AI agents | Pure Markdown + Git, zero API cost, fork and run in 2 minutes |
| [`personal-site-builder`](skills/personal-site-builder/) | Web & China Deploy | [`SKILL.md`](skills/personal-site-builder/SKILL.md) · [`PROMPT.md`](skills/personal-site-builder/PROMPT.md) | 5-page zero-overlap personal showcase site (Astro 5 + 90-city media & `<18MB` picker workflow + Desktop/Mobile QA + Aliyun ECS/ESA & Personal ICP guide) | Full China/WeChat fast-open playbook & SW cache-busting discipline |

## Included Open-Source Tools (2)

| Tool | Category | Code / Full Prompt | What It Solves | Highlights |
| :--- | :--- | :--- | :--- | :--- |
| [`creator-publish-studio`](tools/creator-publish-studio/) | Multi-Platform Ops | [`README.md`](tools/creator-publish-studio/README.md) · [`PROMPT.md`](tools/creator-publish-studio/PROMPT.md) | Local-first cover factory, Mode B+ draft-only uploader, read-only analytics & comment aggregator across Bilibili / Douyin / WeChat Channels / Xiaohongshu / Jike | Desktop single-window app + mobile 3-Tab PWA (PIN-protected), WeCom/Bark 6-line push, double-locked **never auto-publishes** |
| [`ai-quota-router`](tools/ai-quota-router/) | Multi-AI Ops | [`README.md`](tools/ai-quota-router/README.md) · [`PROMPT.md`](tools/ai-quota-router/PROMPT.md) | Native macOS SwiftUI quota reset calendar (`AI Quota.app`) + dynamic quota-aware cross-AI CLI router (`ai-route`) across Codex / Antigravity / Grok | Zero hardcoded keys (queries local official CLIs), Vision OCR paste fallback, `AI_ROUTED=1` single-hop loop guard & transparent ledger |

## Quick Install

Copy any folder from `skills/<skill-name>` into your agent's skills directory:

- **Codex**: `~/.codex/skills/`
- **Antigravity / Shared Agents**: `~/.agents/skills/` or `~/.gemini/config/skills/`
- **Claude Code**: `~/.claude/skills/`
- **Cursor**: `~/.cursor/skills/`

Or open any `PROMPT.md`, click copy, and paste straight into your favorite AI chat.

## License

MIT — use, adapt, and build on them freely.
