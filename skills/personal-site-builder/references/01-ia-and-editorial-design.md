# 01 · Information Architecture & Editorial Design

## 1. Strict 5-Page Zero-Overlap Blueprint

The #1 failure mode of personal websites is repeating the same bio and bullet points across Home, Work, Projects, and About. Enforce a strict single responsibility per route:

| Route | Metaphor | Owns | Explicitly Excludes |
| :--- | :--- | :--- | :--- |
| `/` (**Home**) | Magazine Cover | Strong visual hero, 2-sentence intro, interactive floating story objects, **3 live "Now" items** (numbered `01/02/03`), **4 or 6 symmetric featured picks** (balanced across career, AI tools, media, and creative builds) | Full lists, long resumes, outdated "Now" counts |
| `/work/` (**Work**) | Verifiable Career Record | Timeline, measurable outputs, **inline document preview modal** (preview first, optional download; exclude co-authored or internal-only notes), searchable patent directory, work-domain tools | Personal hobbies, travel clips, casual social posts |
| `/projects/` (**Projects**) | Exhibition Hall | **AI & Tools** (Skills + open-source apps with real output screenshots & dual Skill/Prompt buttons), **Flagship Media Works** (2×2 top cards with real stats + dual platform links + compact 2-column external link directory), **Writing** | Duplicate 5-second scenic travel clips (keep those on `/travel/`) |
| `/travel/` (**Travel**) | Living World Atlas | Interactive vector world map, region filter tabs, postcard viewer with multi-visit date tags (`visitedZh`/`visitedEn`), fast-start audio clip modal paired with **mini postcard thumbnail card**, lazy-loaded postcard wall | Work credentials |
| `/about/` (**About**) | Personal Manual & B-Side Card | Personality/self-tests (e.g., MBTI split bar + extensible test slots), values + honest friendship quirk (e.g., slow-reply disclaimer), **stories usually cut from a resume**, culture shelf (music / film / games + Douban link), archival letter / will, compact education, icebreaker contact card | Repeating job stats, patent counts, or tool lists already shown elsewhere |

## 2. Editorial Visual Grammar (Anti-Template Principles)

- **Typography Pairing**: Pair a warm serif display voice (e.g., `"Songti SC", STSong, serif`) with crisp system sans body copy, monospace metadata (`tabular-nums`), and one signature hand-lettered accent font (e.g., Permanent Marker) used sparingly for hero titles and poster accents.
- **Restrained Color System**: Pure white/ivory paper ground (`#ffffff` / `#faf7ef`), deep ink (`#141519`), muted slate gray (`#595f65`), deep navy (`#0e2747`), and one warm editorial highlight (`#ffce19`).
- **Grid Symmetry Rule**: Never leave orphan cards dangling on desktop rows when avoidable — match grid columns to item counts (e.g., `2×3` for 6 Homepage picks; `2×2` for 4 flagship Media works; `3×N` for AI Tools).
- **Compact "Now" Section**: Avoid chunky tilted graphic boxes next to "Now" accordion rows; use sleek numbered index badges (`01`, `02`, `03`) + category kicker + bold title so the section breathes cleanly.

## 3. Data-Driven Bilingual Architecture (Astro 5)

- Keep every domain in clean JSON under `src/data/` (`projects.json`, `travel.json`, `travel-lqip.json`, `about.json`, `patents.json`, `copybook.json`) with paired `*Zh` / `*En` fields.
- Implement instant zero-reload language toggling via `data-zh` / `data-en` / `data-aria-zh` / `data-placeholder-zh` attributes synced with `localStorage` and `?lang=en|zh` query parameters.
- Put all static copy updates into JSON so adding new movies, personal tests, cities, or skills requires zero layout edits.
