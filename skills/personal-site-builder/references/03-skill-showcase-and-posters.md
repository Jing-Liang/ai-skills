# 03 · AI Skill Showcases, Screenshot-Based Posters & Media Works

## 1. Real Output Screenshots → Magazine-Grade 16:10 Posters

Purely abstract CSS shapes don't show what an AI tool actually produces, while raw unframed screenshots look messy in a portfolio grid. Combine both:
1. **Render Sanitized Real Outputs (`1280×762`, exact `1.68:1`, 2× DPR WebP ~40–90 KB)**:
   - Render authentic, privacy-sanitized HTML/SVG/UI views of each tool's actual deliverable in headless Chromium (e.g., v2 CR diff report, 3GPP stance table, editable SVG topology, real `mov-audio-splitter` tracklist, Desktop + Mobile PWA Publish Studio, native SwiftUI AI Quota calendar + `ai-route` terminal).
   - Never leak real company secrets, personal IPs, webhook keys, or private accounts.
2. **Compose Stylized Editorial Posters (`1008×600`, exact `1.68:1`, WebP ~35–45 KB)**:
   - Place a subtly tilted macOS-chrome frame of the real output screenshot on the right over a curated editorial backdrop (deep navy, archival ivory, signature yellow, forest teal, midnight plum) with left-aligned bold typography + hand-lettered accent font + bottom capability chips (`Skill` / `完整提示词` / `实拍输出`).
   - Result: cohesive gallery grid on `/projects/` and `/work/`, with instant visual proof of real output.

## 2. Dual-Track AI Skill Detail Modal

Every AI Skill / Open-Source Tool card opens a structured `DetailModal` containing:
1. **Full Crisp Output Screenshot** at the top wrapped in a clickable zoom button (`🔍 真实输出效果 · 点击查看大图`) opening a full-viewport `<dialog id="img-zoom-modal">`.
2. **Structured 2-Column Spec Grid** (stacks 1-column `< 640px`):
   - **输入 / 前置条件 (Input & Prerequisites)** — explicitly separates human prerequisites from AI automation (e.g., `Audio MIDI routing + playlist + OBS capture` for `mov-audio-splitter`).
   - **输出成品 (Output Deliverables)** — concrete files/reports delivered.
3. **Dual-Track Action Bar**:
   - **Track 1 (`去 GitHub 下载 Skill / 查看开源代码 ↗`)**: For Coding Agent users (Codex / Antigravity / Claude Code / Cursor).
   - **Track 2 (`一键复制完整版提示词` + `展开查看提示词 ▾`)**: For Web Chat AI users (ChatGPT / Gemini / Claude / DeepSeek).
4. **Full-Fidelity Prompt Standard (Anti-Watered-Down Rule)**:
   - Never replace a rich Skill with a generic 20-line summary! Compile `PROMPT.md` directly from the complete `SKILL.md`, core reference checklists, exact parameters/thresholds, and edge-case guardrails, and load `projects.json`'s `promptText` straight from `PROMPT.md` as a single source of truth.
   - If a Skill also includes local automation scripts, state honestly in one top callout: *"Pasting this prompt runs the full methodology in web chat; download the Skill package for automated local script execution."*

## 3. Flagship Media Works & Document Previews

- **Media Works (`/projects/`)**: Feature 3–4 flagship creations in a balanced `2×2` grid with real engagement stats, optional in-modal playable highlight clip, and **dual platform buttons** (e.g., `去抖音看完整版 ↗` + `去 B站看 1080P 完整版 ↗` since Bilibili plays cleanly in desktop browsers without forcing mobile app login). Put additional posts in a compact 2-column `.media-ext-list` below.
- **Professional Document Previews (`/work/`)**: Never force blind `.zip`/`.pdf` downloads on click; open a readable inline preview modal first with an optional `下载官方原档 ↓` button, and strictly filter out co-authored or internal-only notes before publishing.
