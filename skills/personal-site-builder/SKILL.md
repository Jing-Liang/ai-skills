---
name: personal-site-builder
description: >-
  End-to-end playbook for building, polishing, and deploying a high-taste, fast,
  bilingual personal showcase website (Astro static architecture) with zero-overlap
  5-page IA, large-scale travel/media pipelines (faststart audio clips + <18MB
  interactive single-page media pickers), open-source AI Skill showcases, and
  Mainland China / WeChat fast-access deployment (Aliyun ECS + ESA Free + Personal ICP).
---

# Personal Showcase Website & China Deployment Playbook (`personal-site-builder`)

A battle-tested 5-stage engineering and editorial workflow for building a fast, memorable, zero-bloat personal website that opens cleanly both globally and inside Mainland China / WeChat.

## Core Principles & Guardrails

1. **Strict 5-Page Zero-Overlap Information Architecture**:
   - `/` (**Home**): Cover showcase (visual hook + 3 live "Now" items + 4–6 symmetric featured highlights).
   - `/work/` (**Work**): Verifiable professional record (career milestones, papers/contributions, patents, work-domain tools).
   - `/projects/` (**Projects**): Exhibition hall (AI skills & open-source tools with real screenshots + dual Skill/Prompt buttons, flagship media works with dual platform links, writing).
   - `/travel/` (**Travel**): Visual world map + postcards + fast-start audio clips + multi-visit dates.
   - `/about/` (**About**): Personal manual & B-side friendship card (personality/tests, values & friendship quirk, non-resume stories, culture shelf, letter/will, icebreakers) — **never repeat the resume or project list**.
2. **Performance & Cache Discipline**:
   - Ship static HTML (e.g., Astro 5) with inline tiny base64 LQIP thumbnails (`24px` WebP) + `480px` grid thumbs + `840px` main WebP images, plus neighbor prefetching so postcard switching feels instant (`0ms`).
   - Encode every web video with H.264 `yuv420p` + `-movflags +faststart` (`854px`, `580k` video + `80k` AAC stereo). Autoplay `muted` for Safari/WeChat compliance with a clear `🔇/🔊` original-audio toggle (`filmAudio` strictly verified against actual audio streams via `ffprobe`/`ffmpeg`).
   - Whenever CSS or media updates ship, **always bump both `<link href="site.css?v=...">` and `sw.js` `CACHE_STATIC` / `CACHE_MEDIA`** so returning visitors never get stuck on stale assets.
3. **Human-in-the-Loop Media Selection (`< 18 MB` Single-Page Picker Standard)**:
   - Never silently publish unapproved personal photos or audio clips (especially because original audio can leak private voices).
   - Build self-contained tabbed HTML pickers strictly `< 18 MB` (using `320px`, `15fps`, `58k` video + `26k` mono AAC inline micro previews while keeping `854px` HD audio clips locally for publishing).
   - Offer 6–8 candidates per city/item, side-by-side comparison with existing covers and pinned fallbacks (`📌 暂定保底`), unmuted audition, `🔇 上线静音`, manual clue input, 2-click inline reset (no `window.confirm`), and 1-click result copy.
4. **Mainland China & WeChat Accessibility (ICP Filing Compliance)**:
   - GitHub Pages alone often stalls or shows unverified-domain warnings inside WeChat.
   - Use **Domestic ECS (Nginx static hosting for MIIT access compliance) + Aliyun ESA Free Tier (global including Mainland China edge acceleration + free HTTPS)**.
   - **Personal ICP Filing Guardrails**: Remove all interactive comment forms / guestbooks (keep static email/social contact cards only), avoid company/commercial wording in personal site titles, display the exact primary ICP number format required by the provincial bureau (e.g., Guangdong personal sites display `粤ICP备XXXXXXXX号` without `-1`), wait the required hours after approval before switching ESA routing to Mainland China, and complete PSB filing within 30 days.

## 5-Stage Execution Workflow

1. **IA & Visual Identity Audit**: Define the 5-page boundary, bilingual data schema (`src/data/*.json`), and editorial visual grammar (magazine typography, restrained color palette, zero template bloat).
2. **Core Pages & Interactive Showcases**:
   - Build modular data-driven cards (`ProjectCard`, `DetailModal` with real output screenshot zoom, structured Input/Output cards, dual `GitHub Skill` + `1-Click Copy Full Prompt` + collapsible preview).
   - For media works, pair real covers + high-engagement stats + primary & secondary platform links (e.g., Douyin + Bilibili, Xiaohongshu + Bilibili).
3. **Media & Archive Pipeline (Strict Read-Only on Source NAS/Photos)**:
   - Audit source libraries strictly read-only, deduplicate across trips, verify visuals & audio via contact sheets and interactive HTML pickers, then batch-publish HD WebP + `faststart` MP4 + LQIP JSON.
4. **Desktop & Mobile Automated QA (Mandatory Before Deploy)**:
   - Serve `dist/` locally and run headless Chromium checks at both Desktop (`1440×960`) and Mobile (`390×844`): assert `0` console/page errors, `0` broken images (`naturalWidth === 0`), and `scrollWidth <= viewportWidth` (zero horizontal overflow on every route).
5. **Dual-Branch Deploy & China Cutover**:
   - Commit & push source branch (`astro`), build & deploy static branch (`main`), verify live CDN/SW cache busting, and after ICP approval execute the ECS Nginx + ESA Mainland routing checklist.
