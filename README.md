# Jing Liang's AI Skills Pack

A curated collection of practical, battle-tested AI agent skills distilled from 10 years in **3GPP 5G/6G mobile communications standardization**, **independent video creation**, and **multi-AI daily collaboration**.

Built to be **fast, self-contained, and plug-and-play** across Codex, Antigravity, Claude Code, Cursor, and GrokBot.

## Included Skills (7)

| Skill | Category | What It Solves | Zero-Lock-In Highlights |
| :--- | :--- | :--- | :--- |
| [`3gpp-cr-review`](skills/3gpp-cr-review/) | 3GPP Standards | Audits RAN2 Change Requests against the official Handbook & spec baseline with verbatim diffs | Upgraded v2 HTML report: top submission verdict banner, checkable fix list, 3-color severity (`shall`/recommended/ask), 1-click Copy rewrite |
| [`3gpp-agenda-analysis`](skills/3gpp-agenda-analysis/) | 3GPP Standards | Synthesizes multi-company 3GPP proposals into concise Chinese notes paired with exact English quotes & TDoc IDs | Fast folder mode works directly on any `.docx` folder; outputs editable Word + HTML |
| [`3gpp-patent-search`](skills/3gpp-patent-search/) | Standards & IP | Integrated 3GPP standard-tracking + global patent landscaping | **Pluggable DB architecture**: works out of the box with free Google Patents / Lens / Espacenet / 3GPP FTP; optional PatSnap/Zhihuiya adapter |
| [`3gpp-diagram`](skills/3gpp-diagram/) | Engineering Visuals | Generates clean, white-background editable SVG protocol & topology figures + PNG previews | Zero external design dependencies; native editable `<text>` & `<g>` layers |
| [`creator-video-studio`](skills/creator-video-studio/) | Video & Media | HKR story discovery, A/B-roll timeline, 20s style-proof packaging, bilingual subtitles & 3-ratio covers | Editor-agnostic (CapCut/Jianying, Premiere, DaVinci, Remotion) |
| [`mov-audio-splitter`](skills/mov-audio-splitter/) | Creator Audio | **Human does Audio MIDI routing + playlist + OBS capture**; skill automates silence boundary checks, false-start filtering, track/artist ID, lossless `.m4a` splitting & metadata tagging | Pure `ffmpeg` stream-copy (`-c:a copy`), zero NLE import/export friction, source `.mov` strictly read-only |
| [`ai-hq-starter`](skills/ai-hq-starter/) | Multi-AI Workflow | Shared-brain Git repository protocol (`NOW.md` + `preferences/` + Handoff cards) across multiple AI agents | Pure Markdown + Git, zero API cost, fork and run in 2 minutes |

## Quick Install

Copy any folder from `skills/<skill-name>` into your agent's skills directory:

- **Codex**: `~/.codex/skills/`
- **Antigravity / Shared Agents**: `~/.agents/skills/` or `~/.gemini/config/skills/`
- **Claude Code**: `~/.claude/skills/`
- **Cursor**: `~/.cursor/skills/`

## License

MIT — use, adapt, and build on them freely.
