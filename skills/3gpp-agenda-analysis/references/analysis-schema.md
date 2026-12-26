# Analysis schema v2

## Migration and source inventory

Set `schema_version: 2`. Legacy v1 analysis must be reviewed and upgraded before
building; no old file is automatically rewritten. Retain the existing manifest and
Proposal inventory formats. Each manifest document has `tdoc`, `company`,
`clean_markdown` and `clean_sha256` from preparation. Do not edit a clean source
without regenerating its manifest and reviewing dependent evidence.

Each inventory item has a stable `proposal_id`, `tdoc`, `company`, original `label`,
`proposal_text`, source line start/end, occurrences and `review_status: reviewed`.
Use `source_kind`: `company-proposal` (or legacy `explicit-proposal`),
`implicit-position`, `meeting-context`, or `false-positive`. A short Conclusion
variant does not replace the complete body Proposal. Merge repeated occurrences.
Historical quotes and false positives require `review_note_zh`.

Each document review has `tdoc`, `semantic_review_status: reviewed`,
`company_proposal_ids`, `implicit_position_ids`, `meeting_context_ids`,
`false_positive_ids`, and `historical_proposal_references` when applicable. Lists
must match the reviewed items. Historical reference records require exact `text`,
`review_status: reviewed`, and `review_note_zh`. Read the entire document, not just
labels, before completing review. Regex extraction is not completeness proof.

## Top-level fields

```json
{
  "schema_version": 2,
  "meeting": "RAN2#135",
  "meeting_token": "TSGR2_135",
  "agenda": "9.3.2.3",
  "report_title_zh": "RAN2#135 Agenda 9.3.2.3 文稿分析",
  "agenda_title_en": "System information",
  "background_zh": [],
  "executive_summary_zh": [],
  "baseline_check": {
    "status": "unverified",
    "note_zh": "本次未核对相关 TS 版本，不作规范符合性结论。",
    "references": []
  },
  "limitations_zh": "说明来源覆盖、图表转换及会议结论核查的实际局限；若无已知缺口，明确说明核查范围。",
  "semantic_review": {
    "dimension_boundaries": "记录实际检查的维度边界及修正。",
    "stance_attribution": "记录立场核查及条件支持、研究请求等特殊情况。",
    "reason_entailment": "记录理由证据核查和论证不足的观点编号。",
    "cross_dimension_coverage": "记录多维提案映射、正文观点和重复去除的检查。",
    "baseline_and_agreements": "记录规范与会议结论的核查情况、未验证项。",
    "readability": "记录仅看摘要与方案表时能否理解分歧及所作调整。"
  },
  "topics": [],
  "meeting_evidence": [],
  "document_coverage": []
}
```

`baseline_check.status`: `verified`, `not-needed`, or `unverified`. `verified`
requires reference strings identifying exact specification/release/version/clauses
and retrieval source (URL or local path). These references are manually checked,
not automatically fetched or verified. All statuses require a truthful note.
`executive_summary_zh` remains an empty compatibility field unless requested; the
builder does not render a front-loaded summary chapter. `limitations_zh`, baseline
and references are printed in the appendix. Record acquisition/conversion exclusions
there; failed originals must not vanish from the declared scope.

## Topics, questions and Options

```json
{
  "topic_zh": "触发与测量",
  "topic_en": "Trigger and measurement",
  "overview_zh": "该主题的实际技术分歧与局部摘要。",
  "conclusion_zh": "对该主题的简短综合判断，注明分析性质。",
  "solutions": [
    {
      "solution_zh": "触发条件",
      "decision_question_zh": "由什么可观测条件触发该过程？",
      "comparison_zh": "比较不同条件所需的信息与适用边界；仅写来源能支持的差异。",
      "option_relation_zh": "说明各路径互斥、可组合还是取决于场景。",
      "status": "open",
      "status_basis_zh": "说明明确立场与待定项；无会议结论来源时不称已达成共识。",
      "option_rows": [
        {
          "option_zh": "基于服务小区测量的条件",
          "mechanism_zh": "简述需要测量什么、如何触发；指出尚未明确的门限。",
          "company_refs": [
            {
              "company": "Example Company",
              "tdoc": "R2-2600001",
              "position_id": "pos-r2-2600001-p001",
              "stance": "propose",
              "basis_quote": "Exact contiguous English source passage establishing this stance."
            }
          ]
        }
      ],
      "positions": [],
      "sub_schemes": []
    }
  ],
  "open_issues_zh": []
}
```

Fill `positions` with the primary position objects below. Every Option reference
must match that position's exact `company` and `tdoc`, use a valid `position_id`,
and supply a source-matching `basis_quote`. The excerpt must actually establish
stance toward that Option; substring presence alone cannot establish this.

Allowed stances: `propose`, `support`, `oppose`, `conditional`, `study`, `reserve`, `unclear`. `reserve` denotes an explicit source-based reservation about need or scope, not outright opposition.
`conditional` additionally requires `condition_zh`. Stance is relative to an Option;
one position can refer to multiple Options with different stances/basis excerpts.
The builder prints stance, condition and position ID next to the company/TDoc.
The full stance basis is kept in the audit JSON rather than repeated in each table.

Each primary position appears exactly once in `positions` under one solution, or
under its `sub_schemes[].positions`. Never mix both placements. A sub-scheme can
have `scheme_zh`, `scheme_en`, `positions`; Option rows remain the canonical compact
comparison. Cross-dimension references can point to primary positions anywhere in
the report; do not duplicate position objects. Every primary position must also
appear in its local Option table. A multi-bullet Proposal remains one complete quote.

Allowed legacy statuses: `mainstream`, `split`, `minority`, `open`; prefer `open`
unless `status_basis_zh` justifies stronger classification under technical-analysis.md.
No automated majority/consensus inference is provided. Mechanism comparisons, status
bases and scheme relationships are printed, so write reader-facing content.

## Primary positions and source-based Reason

```json
{
  "position_id": "pos-r2-2600001-p001",
  "proposal_ids": ["R2-2600001-P001"],
  "company": "Example Company",
  "tdoc": "R2-2600001",
  "proposal_quote": "Complete exact English Proposal from its substantive body occurrence.",
  "evidence_quotes": [
    {"type": "Observation", "quote": "Exact contiguous English supporting observation or body passage."}
  ],
  "reason_status": "source-supported",
  "reason_zh": "基于证据归纳原文的问题、机制与预期作用；保留原文限制。",
  "reason_evidence_indices": [0],
  "analysis_note_zh": "可选的进一步分析；推断须明示，不能冒充公司原话。"
}
```

`proposal_quote` must equal the reviewed inventory's complete substantive
`proposal_text` after formatting normalization, not merely contain a matching
fragment. The inventory itself still needs manual completeness review against the
original source. Normally one inventory item maps to one position. Do not combine
multiple distinct Proposals into an invented quote.

`reason_status`: `source-supported` or `limited`. `reason_evidence_indices` are
zero-based indices into that position's `evidence_quotes`. Source-supported reasons
require at least one valid index. Limited reasons state which causal justification
is absent/partial; they must not invent benefits and produce a validation warning.
Evidence indices prove a connection exists in the data, not semantic entailment.

For an `implicit-position`, replace `proposal_quote` with `brief_position_zh` and
exact `body_quote` matching the inventory. Keep the same Reason fields. The report
labels this as a body position, not an original Proposal.

## Meeting sources and coverage

`meeting_evidence` items use `source_type` (FLS, Chair note, Meeting report), `tdoc`,
`title`, exact `quote`, and Chinese `interpretation_zh`. If mapping an inventory ID,
include `proposal_ids` and use only `meeting-context` IDs from that same TDoc.
Never place company proposals here or equate a historical quotation with a new
meeting agreement. These quotes are checked against the manifest source.

`document_coverage` contains one record per manifest TDoc:
`{"tdoc": "R2-2600001", "status": "used", "note_zh": "所有确认观点均已纳入。"}`.
Allowed statuses: `used`, `reviewed-no-distinct-position`, `unreadable`.
`used` requires every company Proposal/implicit position mapped exactly once.
`reviewed-no-distinct-position` requires no confirmed company positions and a reason.
An unavailable/unconverted original cannot be called reviewed: first recover it, or
produce an explicitly partial report on the readable subset and list excluded TDocs
and reasons in `limitations_zh`. Do not claim full agenda coverage in that case.

## Reader layout options

`evidence_placement: "appendix"` puts primary source blocks and rationale after the
main comparisons in Word. Default is inline; HTML keeps expandable evidence near
each decision point. `include_notes: true` adds editable personal-note areas after
each topic in Word; enable when requested, not for every report.
`opening_note_zh` describes the actual dated scope and material limitations.
Option references may have `label` (e.g. `P3`) for readable internal links; the
underlying `position_id` remains authoritative. Word links target bookmarks at
primary source blocks; all text/tables remain editable and no document protection
is set.
