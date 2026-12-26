---
name: 3gpp-patent-search
description: Plug-and-play 3GPP standards + global patent landscaping skill with selectable free databases (Google Patents, Lens.org, Espacenet, PatentsView, 3GPP official FTP) and optional commercial adapters (PatSnap/Zhihuiya, Innojoy). Outputs structured Markdown + clean HTML reports.
---

# 3GPP Standards & Global Patent Landscape (v2 — Plug-and-Play)

A portable, zero-lock-in workflow combining **3GPP RAN1/RAN2/RAN3 standard-discussion tracing** with **global patent landscaping**. Anyone can run this skill out of the box with **free public databases**, or opt into commercial patent databases when available.

---

## 1. Quick Kickoff Gate (1 Turn, No Bloat)

Before querying, present a compact **Confirmation Table** and ask the user to confirm:

1. **Technical Scope**: Core problem, solution boundary, target layers (`PHY / MAC / RLC / PDCP / RRC / SDAP`), and excluded adjacent features.
2. **Patent Data Source Selection (Pluggable)**:
   - **Option A — Free Public Mode (Default, Zero Login / Zero Cost)**:
     `Google Patents` + `Lens.org` + `EPO Espacenet` + `USPTO PatentsView` + `3GPP Official FTP`.
   - **Option B — Commercial Enhanced Mode (Optional)**:
     Add user's own commercial database (`PatSnap / Zhihuiya`, `Innojoy`, `Derwent`, or uploaded `.xlsx` export) for Chinese legal-status enrichment and full claim-1 recall.
3. **3GPP Scope**: Working group (`RAN1 / RAN2 / RAN3`), Release window, and optional local extracted TDoc directory (`--root <path>`, never hardcoded).

---

## 2. Two-Track Execution (Fast & Verifiable)

### Track A — 3GPP Standards Evidence
- Search official 3GPP FTP (`https://www.3gpp.org/ftp/tsg_ran/WG2_RL2/` or WG1/WG3) or the user-supplied local text mirror using `scripts/search_3gpp_local.py`.
- Always separate **company proposals** from **working-group agreements / Chairman's Notes / CRs**.
- Produce a concise **Top Relevant TDoc & Offline Summary Index** with direct clickable `3gpp.org` archive links.

### Track B — Patent Landscape (Free-First, Commercial-Optional)
1. **Query Formulation**: Build 2–3 layered English + Chinese query groups (Entity + Mechanism + Trigger/Effect), excluding noisy adjacent concepts.
2. **Recall & Clustering**:
   - In **Free Mode**: query Google Patents + Lens.org / Espacenet; deduplicate by patent family; classify retained families as **Class A** (direct core mechanism) or **Class B** (key supporting enabler); aim for 15–25 high-precision families.
   - In **Commercial Mode** (if user opts in): use user's commercial export `.xlsx` or MCP/API to enrich `摘要`, `第一权利要求`, and `CN 法律状态` (`Active / Pending / Inactive` + grant date + expiry). Never force desktop UI automation if the user doesn't have the app.
3. **Clickable Links**: Always link every publication number to its public URL (e.g., `https://patents.google.com/patent/CNxxxxxxxx/zh`) or commercial link if imported.

---

## 3. Standard Deliverables (4-Part Report + HTML)

Deliver both a clean **Markdown report** and a **readable standalone HTML report** (`scripts/render_report_html.py`):

1. **摘要结论 (Executive Summary)**: Core technical evolution, key standard milestones, top patent holders, and risk/whitespace summary.
2. **候选专利族表 (Grouped Patent Family Tables)**: Grouped by `### <技术分支/场景>` with columns:
   `相关性 (A/B) | 申请人 | 代表专利族/公开号 | 优先权日 | 法律状态与来源 | 核心技术方案`.
3. **3GPP 标准讨论结论 (Standards Track)**: Meeting timeline, controversy points, final WG agreements, and clickable TDoc table.
4. **附录与边界说明 (Appendix & Caveats)**: Exact query strings used, databases queried (Free vs Commercial), and any legal-status verification caveats.

---

## 4. Portability & Quality Rules

- **Zero Hardcoded Paths**: Accept all input/output paths via CLI arguments or current working directory.
- **No Forced Paid Dependencies**: Never block or fail a run because a commercial tool is missing; cleanly fall back to Free Public Mode and note the coverage boundary in the appendix.
- **Chinese-First Technical Style**: Write synthesis and explanations in clear Chinese while keeping exact English 3GPP terms, IE names, TDoc IDs, and patent numbers inline.
