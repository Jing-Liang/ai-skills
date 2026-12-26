---
name: 3gpp-diagram
description: Unified 3GPP & wireless communications vector diagram skill. Turns protocol drafts or technical specs into crisp, editable white-background SVG diagrams (topology, sequence, state, comparison) plus high-res PNG previews and English figure captions. Zero external dependencies.
---

# 3GPP Technical Diagrams (Unified SVG Skill)

Turns complex 3GPP / wireless protocol concepts into clean, publication-ready vector figures suitable for TDocs, technical blogs, and slides. Merges topology/scenario drawing and RAN2 signaling diagrams into one zero-dependency workflow.

## 1. Choosing the Right Diagram Type

| Content to Explain | Recommended Diagram |
| --- | --- |
| Coverage, DU/CU split, Relay hops, mobility path | **Topology / Scenario Diagram** (optional numbered movement steps) |
| Who sends which RRC/MAC/F1 message and when | **Multi-Node Sequence Diagram** (UE / Relay / gNB-DU / gNB-CU) |
| Timer states, activation/release, retention window | **State Machine or Timeline** |
| Option A vs Option B mechanism comparison | **Side-by-Side Comparison** (identical nodes & scale) |

Skip drawing diagrams for trivial restatements or pure decoration.

## 2. Visual & Editability Contract (Editable SVG First)

- **Clean Engineering Aesthetic**: White background (`#ffffff`), dark ink lines (`#1f2328`), one restrained accent blue (`#1d4ed8` / soft `#eff6ff` fill) and optional warm highlight (`#f59e0b`). No 3D gradients, shadows, or cluttered clipart. Readable in grayscale print.
- **Native Editable Vectors**: Use native `<rect>`, `<line>`, `<path>`, `<text>`, and `<tspan>` grouped in semantic `<g id="...">` layers so engineers can edit labels directly in Illustrator, Inkscape, or PowerPoint. Never embed raster PNGs or convert text to outlines.
- **Self-Contained**: Explicit `viewBox`, Arial/Helvetica font stack, inline styles (no external CSS/fonts/JS). Check legibility at **14–16 cm** Word insertion width (labels >= 9–11 pt).
- **Technical Accuracy**: Separate `Baseline` vs `Proposed` vs `Illustrative example`; preserve exact spec conditions (`while valid`, `when configured`) and IE spelling. Never invent message names not in the source text.

## 3. Rendering & Verification

1. Save `figure-NN-<topic>.svg` (reference style in `assets/sample-mobility-topology.svg`).
2. Render high-res PNG (2400–3000 px wide, white background) using whichever local renderer is available (`resvg`, `inkscape`, `rsvg-convert`, `cairosvg`, or `scripts/render_figure.py`).
3. Visually inspect the rendered PNG at document width: verify zero text clipping, zero overlapping arrows, and 100% alignment with source text.
4. Deliver: `.svg` source + `.png` preview + concise English `Figure X:` caption + suggested insertion section.
