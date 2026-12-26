# Default HTML Output

Use this by default after generating the Markdown standard/patent report(s),
unless the user explicitly declines HTML output.

## Goal

Generate a readable HTML version of the delivered 3GPP/patent report. Preserve
the report's current structure, table content, source links, Chinese text, and
standard/patent evidence boundaries.

For long 3GPP/patent reports, default to a report-reading page rather than a
slide deck:

- left fixed sidebar with metadata and a generated table of contents;
- right content pane preserving the Markdown report order;
- `h2` and `h3` headings become sidebar TOC entries;
- all Markdown tables are wrapped in horizontal-scroll containers;
- source links and patent/publication links remain clickable.

Use the bundled renderer when possible:

```bash
python3 <skill-dir>/scripts/render_report_html.py \
  /path/to/report.md \
  --out /path/to/report.html
```

## Skill Selection

Prefer an available HTML/report-generation skill that fits the user's requested
style:

- For a normal report page, use a Markdown-to-HTML capable skill or local
  Markdown rendering approach.
- For a presentation-like horizontal HTML deck, use a slide/deck-oriented skill
  only when the user explicitly asks for that format.
- If the user asks to use the Markdown/slide skill but the source is a long
  patent or standard report, keep the report-reading layout unless the user
  explicitly asks for slides. It should still be described as the Markdown-to-HTML
  route, not a PPT/deck output.

## Report Layout Rules

Avoid duplicating report content in decorative regions:

- Do not auto-extract `摘要结论` into hero cards or summary boxes.
- If `生成时间` and `检索主题` are shown in the sidebar metadata, remove those
  opening metadata paragraphs from the article body.
- Keep `检索主题` only once by default, preferably in the sidebar metadata.
- Keep the report's real `1. 摘要结论` section as the only summary section.
- Do not delete or rewrite substantive report sections only for styling.

## Output Location

By default, place generated HTML under the current study folder, such as:

`studies/<topic>/reports/<topic>-report.html`

If the output is a cross-study generated artifact, place it under:

`outputs/reports/`

## Verification

After generating HTML:

1. Open or render the HTML locally when feasible.
2. Check that tables are readable, links are preserved, and Chinese text is not
   garbled.
3. Check that the sidebar and TOC exist, TOC entries point to headings, and table
   wrapper count matches table count.
4. Check that there are no duplicate hero summary cards and no duplicate
   `检索主题` in both sidebar and article body.
5. For reports enriched from an optional commercial DB export (e.g., PatSnap/Zhihuiya `.xlsx`), check that the exported abstract and first-claim columns render cleanly, long text remains inside `<details>` blocks, and publication links are clickable.
6. Report the final HTML path and any limitations.
