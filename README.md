# Jing Liang's AI Skills & Creator Tools Pack

A curated, open-source collection of practical AI agent skills and local-first creator tools distilled from 10 years in **3GPP 5G/6G mobile communications standardization**, **independent video creation**, and **multi-AI daily collaboration**.

Built to be **fast, self-contained, and dual-use**:
- **For Coding / Agent Users** (Codex, Antigravity, Claude Code, Cursor, GrokBot): drop `skills/<name>/` into your local skills directory.
- **For Everyday Web Chat Users** (ChatGPT, Gemini, Claude, DeepSeek, Kimi): copy any `PROMPT.md` directly and paste into chat — zero install needed.

## Included AI Skills (7)

| Skill | Category | Skill / Universal Prompt | What It Solves | Zero-Lock-In Highlights |
| :--- | :--- | :--- | :--- | :--- |
| [`3gpp-cr-review`](skills/3gpp-cr-review/) | 3GPP Standards | [`SKILL.md`](skills/3gpp-cr-review/SKILL.md) · [`PROMPT.md`](skills/3gpp-cr-review/PROMPT.md) | Audits RAN2 Change Requests against the official Handbook & spec baseline with verbatim diffs | Upgraded v2 HTML report: top submission verdict banner, checkable fix list, 3-color severity (`shall`/recommended/ask), 1-click Copy rewrite |
| [`3gpp-agenda-analysis`](skills/3gpp-agenda-analysis/) | 3GPP Standards | [`SKILL.md`](skills/3gpp-agenda-analysis/SKILL.md) · [`PROMPT.md`](skills/3gpp-agenda-analysis/PROMPT.md) | Synthesizes multi-company 3GPP proposals into concise Chinese notes paired with exact English quotes & TDoc IDs | Fast folder mode works directly on any `.docx` folder; outputs editable Word + HTML |
| [`3gpp-patent-search`](skills/3gpp-patent-search/) | Standards & IP | [`SKILL.md`](skills/3gpp-patent-search/SKILL.md) · [`PROMPT.md`](skills/3gpp-patent-search/PROMPT.md) | Integrated 3GPP standard-tracking + global patent landscaping | **Pluggable DB architecture**: works out of the box with free Google Patents / Lens / Espacenet / 3GPP FTP; optional commercial DB enrichment |
| [`3gpp-diagram`](skills/3gpp-diagram/) | Engineering Visuals | [`SKILL.md`](skills/3gpp-diagram/SKILL.md) · [`PROMPT.md`](skills/3gpp-diagram/PROMPT.md) | Generates clean, white-background editable SVG protocol & topology figures + PNG previews | Zero external design dependencies; native editable `<text>` & `<g>` layers |
| [`creator-video-studio`](skills/creator-video-studio/) | Video & Media | [`SKILL.md`](skills/creator-video-studio/SKILL.md) · [`PROMPT.md`](skills/creator-video-studio/PROMPT.md) | HKR story discovery, A/B-roll timeline, 20s style-proof packaging, bilingual subtitles & 3-ratio covers | Editor-agnostic (CapCut/Jianying, Premiere, DaVinci, Remotion) |
| [`mov-audio-splitter`](skills/mov-audio-splitter/) | Creator Audio | [`SKILL.md`](skills/mov-audio-splitter/SKILL.md) · [`PROMPT.md`](skills/mov-audio-splitter/PROMPT.md) | **Human does Audio MIDI routing + playlist + OBS capture**; skill automates silence boundary checks, false-start filtering, track/artist ID, lossless `.m4a` splitting & tags | Pure `ffmpeg` stream-copy (`-c:a copy`), zero NLE import/export friction, source `.mov` strictly read-only |
| [`ai-hq-starter`](skills/ai-hq-starter/) | Multi-AI Workflow | [`SKILL.md`](skills/ai-hq-starter/SKILL.md) · [`PROMPT.md`](skills/ai-hq-starter/PROMPT.md) | Shared-brain Git repository protocol (`NOW.md` + `preferences/` + Handoff cards) across multiple AI agents | Pure Markdown + Git, zero API cost, fork and run in 2 minutes |

## Included Open-Source Tools (1)

| Tool | Category | Code / Architecture Prompt | What It Solves | Highlights |
| :--- | :--- | :--- | :--- | :--- |
| [`creator-publish-studio`](tools/creator-publish-studio/) | Multi-Platform Ops | [`README.md`](tools/creator-publish-studio/README.md) · [`PROMPT.md`](tools/creator-publish-studio/PROMPT.md) | Local-first multi-platform cover factory, Mode B+ draft-only uploader, read-only analytics & comment aggregator across Bilibili / Douyin / WeChat Channels / Xiaohongshu / Jike | Desktop single-window app + mobile 3-Tab PWA (PIN-protected), WeCom/Bark 6-line push alerts, double-locked **never auto-publishes** |

## Quick Install

Copy any folder from `skills/<skill-name>` into your agent's skills directory:

- **Codex**: `~/.codex/skills/`
- **Antigravity / Shared Agents**: `~/.agents/skills/` or `~/.gemini/config/skills/`
- **Claude Code**: `~/.claude/skills/`
- **Cursor**: `~/.cursor/skills/`

Or open any `PROMPT.md`, click copy, and paste straight into your favorite AI chat.

## License

MIT — use, adapt, and build on them freely.
