Only use this mode when requested; the default concise mode is defined in ../SKILL.md.

# Detailed analysis workflow — optional v2 mode

For an explicitly requested detailed report, use DOCX or requested HTML. Retain exact English
Proposal and supporting Observation/body quotations. Organize by technical
questions and Options, not by company or a sequence of document summaries.
User-specified language, scope and format override defaults.

Read [references/technical-analysis.md](technical-analysis.md) before
classifying positions and [references/analysis-schema.md](analysis-schema.md)
before constructing `analysis.json`. These define the v2 analysis and evidence contract.

## 1. Acquire and reconcile sources

Use `3gpphelper-cli` for discovery, downloads and conversion. For existing local
sources, reuse valid Markdown and convert missing formats; do not redownload
unnecessarily. Discover uncertain meeting roots with
`search run --kind meeting --action list --show-url`.

For a meeting agenda:

```bash
"<3GPPHelper-executable>" cli agenda fetch \
  --source "<meeting-root>" --agenda "<agenda>" \
  --save-folder "<TDocsFolder>/<meeting-token>" \
  --unzip --markdown --no-skip-fl-summary --skip-withdrawn --skip-revised
```

Do not add `--excel` for ordinary meeting URLs. Verify exit status and reconcile
original DOC/DOCX/PDF/PPT/PPTX files against converted Markdown by TDoc and revision.
Record failed conversions and withdrawn/superseded exclusions. A Conclusion file
is a navigation aid, never the source universe or evidence of complete coverage.
Do not modify downloaded originals or append to the user's Conclusion files.

Inspect original figures, tables or pages when conversion loses technical content,
formulae, labels or reading order. Empty/garbled conversions are failures, not
“no distinct position.” If evidence is irrecoverable, disclose partial coverage
and identify the affected positions; do not claim complete analysis.

## 2. Prepare and review the complete source set

```bash
python <skill-dir>/scripts/prepare_agenda.py \
  --agenda-folder "<agenda-folder>" --meeting "<meeting>" --agenda "<agenda>"
python <skill-dir>/scripts/extract_proposal_inventory.py \
  --manifest analysis-work/source_manifest.json \
  --output analysis-work/proposal_inventory.json
```

Use `--work-folder` on preparation when a separate workspace is appropriate.
Keep `source_manifest.json`, `proposal_inventory.json`, clean `sources/*.md`,
`analysis.json`, and `validation-report.json` together in `analysis-work/`.
Reconcile the manifest with the original source set before analysis: the preparation
script scans one Markdown directory and cannot itself prove conversion completeness.
Exclude aggregate Conclusion/summary files from that source directory; they can
contain unrelated TDoc mentions and are not individual submissions.

Read every source in full, including body, numbered lists, tables and conclusions.
The extractor supplies candidates, not semantic completeness. Confirm each item,
merge body/TOC/Conclusion duplicates, and add unlabeled substantive recommendations
as `implicit-position`. Keep historical quotes, company proposals and meeting-level
sources distinct. Mark a document reviewed only after the full read. Preserve
original proposal numbering and source locations.

Every current company Proposal and confirmed implicit position needs exactly one
primary report position. A multi-dimensional Proposal retains its complete original
text once and may be referenced by its `position_id` in several Options/decision
points. Such cross-references do not create additional proposals or votes.
Relevant Observations support the associated positions; do not treat all observations
as design recommendations. Record unused but substantive contrary evidence in the
semantic review; if an exhaustive Observation catalogue is requested, include it in
an appendix rather than padding the main analysis.

## 3. Analyze, then structure

Apply the technical-analysis reference. LLM reasoning must determine dimensions,
mechanisms, stance, and rationale. Scripts may extract, retrieve, validate and
render text; keyword/template rules must not generate technical judgements.

Write schema v2 `analysis.json`. Each decision point needs:
- the concrete design question and Options with explicit mechanism differences;
- company/TDoc/position references with stance and exact source basis;
- comparison of relevant conditions, dependencies and trade-offs;
- whether Options are alternatives, compatible features or conditional variants;
- an explicit basis for any judgement of distribution or disagreement.

Each primary position needs source-based Chinese `reason_zh`, its support status,
and evidence references, or an explicit explanation that justification is limited.
An optional analyst hypothesis must be separately labelled and cannot fill this gap.

Check the relevant specification version/clauses when conclusions depend on current
normative behaviour. Record verified sources or state that the baseline is unverified;
do not silently assume the latest release or expand every summary into a full CR audit.

## 4. Validate and review the meaning

```bash
python <skill-dir>/scripts/validate_analysis.py \
  --manifest analysis-work/source_manifest.json \
  --proposal-inventory analysis-work/proposal_inventory.json \
  --analysis analysis-work/analysis.json --report analysis-work/validation-report.json
```

Fix errors before building. Resolve warnings or disclose them. The validator checks
source hashes, full Proposal equality against the reviewed inventory, exact excerpt
presence, coverage, stance references and required analysis fields. It normalizes
Unicode/whitespace and Markdown formatting; it is not a byte-for-byte proof against
the original Word file. Compare ambiguous conversions against that original.

A pass does not prove valid classification, entailed rationale, correct attribution,
or technical correctness. Conduct the six semantic checks in the schema and record
specific findings/corrections. Avoid empty declarations such as “checked, all passed.”
Do not mark a known unread document reviewed just to satisfy a validator: incomplete
sources require a disclosed partial result and remain a limitation.

## 5. Build and visually verify

For HTML, use `scripts/build_html.py` with the same four input/output arguments as
the DOCX builder. It validates the same v2 data, embeds all styles/scripts locally,
and places original evidence in expandable sections with stable anchors. Inspect
the HTML at desktop/mobile widths and verify search, navigation, expansion and print
behaviour. The documents skill and DOCX rendering are needed only for Word output.

For Word:

When the host offers the `documents` skill, use its dependencies, artifact-operation
marker and DOCX QA. Otherwise use Python with python-docx and an available document
renderer, following [portable-use.md](portable-use.md). A host-specific plugin is
not required on other agents.

```bash
python <skill-dir>/scripts/build_report.py \
  --manifest analysis-work/source_manifest.json \
  --proposal-inventory analysis-work/proposal_inventory.json \
  --analysis analysis-work/analysis.json \
  --output "<meeting-token>_agenda-<agenda>_文稿分析.docx"
python <skill-dir>/scripts/render_report.py "<report.docx>" --output-dir "<qa-folder>"
```

The builder revalidates its inputs, preventing a stale validation pass from being
reused after edits. The renderer discovers installed SimSun, or accepts an explicit preview font.
Inspect every rendered page. Fix clipping, dense tables, CJK glyphs, wrapping and
excessive whitespace, then rebuild and render. Disclose if rendering is unavailable.

When the reader needs to edit/add notes, prefer Word with native paragraphs/tables;
use `include_notes: true` and optionally `evidence_placement: "appendix"` to keep
comparisons readable while retaining the full evidence. Do not add editing protection.

Within each topic: short synthesis → decision questions and compact Option tables →
full evidence and rationale → concise synthesis of the outcome. Keep long quotations
out of table cells. Print each primary quotation once with its original label and
stable position ID; cross-references identify where to find it. Put methodology,
coverage, baseline details and source-derived follow-up questions in appendices.
No front-loaded executive-summary chapter unless requested. Do not repeat the same
Proposal in both a solution table and a company-original section.

## 6. Deliver

Return the DOCX link and concise coverage/validation/rendering counts, with material
limitations. Distinguish programmatic checks, analyst semantic review and visual QA.
Do not flood the user with a script-compliance checklist. A failed conversion, missing
agreement source or unverified baseline must remain visible, even when scripts pass.
