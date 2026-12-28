---
name: personal-site-builder
description: >-
  Complete, production-grade engineering & editorial Skill package for building,
  polishing, media-curating, QA-testing, and deploying a fast bilingual personal
  showcase website (Astro static architecture + 5-page zero-overlap IA + large-scale
  photo/original-audio video pipelines + <18MB interactive media pickers +
  screenshot-based editorial posters + automated Desktop/Mobile QA + Mainland China
  & WeChat fast-open deployment with Aliyun ECS + ESA Free + Personal ICP compliance).
---

# Personal Showcase Website & China Deployment (`personal-site-builder`)

A modular, battle-tested Skill distilled from building a real **90+ city, 60+ original-audio clip, 10+ open-source tool bilingual Astro 5 personal site** with Mainland China / WeChat fast-open architecture.

Unlike generic SaaS landing-page templates, this package encodes **editorial taste, non-overlapping information architecture, real media-engineering pipelines, human-in-the-loop curation guardrails, automated Desktop/Mobile QA scripts, and China ICP/CDN deployment pitfalls**.

## Package Structure (Read On Demand)

| Module | Path | When to Read / Run |
| :--- | :--- | :--- |
| **1. IA & Editorial Design** | [references/01-ia-and-editorial-design.md](references/01-ia-and-editorial-design.md) | Designing pages, preventing content overlap between Home / Work / Projects / Travel / About, bilingual data schemas |
| **2. Media Archive & `<18MB` Picker** | [references/02-media-and-picker-pipeline.md](references/02-media-and-picker-pipeline.md) | Auditing NAS/iCloud archives read-only, 3-tier WebP+LQIP images, `faststart` AAC video clips, building `<18MB` interactive HTML pickers |
| **3. Skill & Media Showcase** | [references/03-skill-showcase-and-posters.md](references/03-skill-showcase-and-posters.md) | Rendering real output screenshots → 16:10 editorial posters, dual-track `SKILL.md` + Full-Fidelity `PROMPT.md`, zoom lightbox, dual-link media works, document previews |
| **4. Performance, SW & Mobile QA** | [references/04-perf-sw-and-mobile-qa.md](references/04-perf-sw-and-mobile-qa.md) | Service Worker `Range`-safe caching, cache busting, CSS Grid mobile overflow prevention, Playwright QA gate |
| **5. China Deploy & Personal ICP** | [references/05-china-deploy-and-icp.md](references/05-china-deploy-and-icp.md) | Making the site open in 20–40ms in Mainland China & cleanly inside WeChat via Domestic ECS + Aliyun ESA Free + Personal ICP & PSB filing |
| **Script: Web Media Encoder** | [scripts/encode_web_media.py](scripts/encode_web_media.py) | Reusable Pillow + `ffmpeg` CLI for 3-tier WebP/LQIP + `faststart` AAC MP4 + `filmAudio` verification |
| **Script: Dual-Viewport QA** | [scripts/qa_verify.py](scripts/qa_verify.py) | Reusable Playwright Desktop (`1440×960`) + Mobile (`390×844`) zero-overflow, zero-broken-image, zero-console-error gate |
| **Standalone Full Prompt** | [PROMPT.md](PROMPT.md) | Copy-paste full-fidelity prompt for web chat AIs (ChatGPT / Gemini / Claude / DeepSeek) |

## Non-Negotiable Guardrails

1. **Zero Page Overlap**: Every page owns a distinct question. `/about/` is a *personal manual & B-side friendship card* — never a repeat of `/work/` or `/projects/`.
2. **Source Media Strictly Read-Only**: Never edit, move, or delete files inside NAS volumes or macOS `Photos Library.photoslibrary`.
3. **Human-in-the-Loop Curation**: Never silently publish unapproved personal photos or original-audio videos (audio can leak private conversations). Always present visual/audio candidates in a compact `<18 MB` interactive HTML picker first.
4. **Verify Before Shipping**: Run `scripts/qa_verify.py` against the built `dist/` on BOTH Desktop and `390px` Mobile before every deploy, and always bump `site.css?v=...` alongside `sw.js` cache names.
5. **ICP Compliance Before Filing**: Strip all interactive comment/guestbook forms during personal ICP review (use static email/social cards) and follow exact provincial footer rules.

## Standard 5-Stage Workflow

1. **Scope & 5-Page Blueprint**: Align on page boundaries, visual voice, and modular `src/data/*.json` schemas (`references/01`).
2. **Core Static Architecture**: Build Astro 5 bilingual static site with zero heavy client runtime, modular cards, and `DetailModal` (`references/01`, `03`).
3. **Media Harvesting, Curation & Encoding**: Scan archives read-only → build `<18 MB` tabbed picker with pinned fallback comparison → encode HD WebP + LQIP + `faststart` AAC MP4 via `scripts/encode_web_media.py` (`references/02`).
4. **Showcase Polish & Automated QA**: Generate sanitized real output screenshots + 16:10 editorial posters (`references/03`), wire versioned `sw.js` (`references/04`), and pass `scripts/qa_verify.py` with `0` errors and `scrollWidth <= 390` on every route.
5. **Deploy & China Cutover**: Commit & push source branch (`astro`) → publish static branch (`main`) → once Personal ICP approves, execute ECS Nginx + ESA Mainland routing + 30-day PSB filing (`references/05`).
