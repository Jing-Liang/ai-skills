# Technical analysis and semantic review

## Adopted from the supplied xuanbing v1.1 workflow

Retain technical-dimension-first grouping, source-based reasoning, original numbering,
and cross-format coverage. These are reasoning and audit principles; concise output
does not reproduce the full decision-point/Options structure or a Reason per Proposal.
Adapt its English/Windows/Conclusion-centred multi-pass implementation to this
Chinese-first macOS/3GPPHelper workflow. Do not import its assumptions that fixed
500-character context is sufficient, every Observation is a solution, or passing
script execution proves analytical quality.

## Dimensions and Options

Start with the actual design questions after reading the sources. A dimension is
one independently decidable question, not a company, buzzword, or a sentence cluster.
Options are materially different answers to that question. Do not merge different
questions simply because both mention the same signal/procedure. Do not split an
identical mechanism just because names differ.

Compare only technically relevant axes, such as:
- scenario/applicability, trigger and preconditions;
- decision maker, information needed and measurement timing;
- signalling direction/content and state/transition changes;
- release/baseline dependencies and compatibility;
- claimed gains, costs and failure cases actually supported by the sources.

Do not require every axis for every topic. State missing parameters rather than
inventing them. Keep a distinct minority option even if only one company proposes
it. Merge by mechanism, never by a minimum company count. Keep cross-cutting
constraints as a clearly named constraint decision point when substantive; do not
hide difficult-to-classify proposals in an unexplained “Others” bucket.

Distinguish mutually exclusive baseline choices, combinable features, conditional
variants and unresolved relationships. Source v1.1's “sub-scheme means OR” is not a
universal truth: a threshold and a timer can be combined. Explain the relationship.
In the detailed audit representation, a Proposal addressing several dimensions has one complete primary quote and
cross-references under each relevant question, with a different stance basis where
needed. Do not truncate it to the bullet fitting one preferred Option.

## Attribution and opinion distribution

Stance is relative to a particular Option, not a permanent company property:
`propose`, `support`, `oppose`, `conditional`, `study`, `reserve`, or `unclear`.
Use `reserve` for an explicit reservation about scope/need without claiming
stronger opposition than the source states.
Back it with an exact excerpt from that position's source. Mentioning an Option
or comparing it is not endorsement. “Further study” is not support for adoption.
Conditional support includes its condition. A company's silence is not opposition.
Do not infer agreement from shared vocabulary or non-conflicting proposals.

Prefer descriptive statements: “A/B propose X; C supports X only under Y.” Avoid
“mainstream”, “consensus” and “minority” without a stated denominator, deduplication
rule and scope. Company/TDoc counts are not votes and never establish meeting
agreement. Joint submissions list their co-signatories without counting each as an
independent additional proposal. Where counts are used, distinguish unique TDocs,
unique named companies and jointly submitted documents; never silently mix them.
The schema's legacy status field may remain `open` while the actual distribution
is described in `status_basis_zh`. `split` needs actual incompatible positions;
`mainstream`/`minority` need explicit counts, scope and caveats in that field.
Meeting agreement requires a cited meeting-level source, not a company sentence
stating what “RAN2 agreed.” If unavailable, say agreement has not been verified.

## Technical Reason and synthesis

For each Proposal, read its surrounding argument, supporting Observations and any
relevant tables/figures. A short retrieval window is a navigation aid; expand to the
full section when context, negation or antecedents are missing.

A useful Reason connects: source-described problem/constraint → proposed mechanism
→ expected consequence and any source-stated qualification. Usually 1–3 Chinese
sentences suffice. Do not merely restate the Proposal, copy generic textbook
benefits, or invent latency/overhead/reliability advantages. Bind the reason to
specific `evidence_quotes` indices. If only some claims are justified, mark the
reason `limited`, cite what is available, and identify the unsupported portion.
The Proposal itself normally establishes what is requested, not why it is beneficial.
Check the selected excerpt itself: a matching phrase in an introduction/contents
list or a lead-in ending in a colon is not the supporting argument. Include the
relevant following list or choose the substantive body occurrence.

At decision-point level explain what differs and why the choice matters using those
source-based reasons. Separate company claims from analyst deductions. When a
normative claim matters, verify the exact TS/TR version and clause (and release)
from an authoritative source; document retrieval identifiers/URLs. No verified source
means no verified compliance conclusion. Do not call an absent feature impossible.

## Six semantic checks (record findings in work notes, or analysis.json for detailed mode)

1. `dimension_boundaries`: Try placing each Option under another decision question.
   Merge overlapping questions; split mixed dimensions. Record the boundary checked.
2. `stance_attribution`: Compare Option references to exact source passages,
   especially opposition, conditional support and requests for study. Check joint sources.
3. `reason_entailment`: For each Reason, confirm its evidence entails the causal
   explanation and retains qualifications; record limited cases rather than patching gaps.
4. `cross_dimension_coverage`: Trace every Proposal to its primary position and all
   relevant Option references. Check body-only and multi-bullet positions, repetitions,
   and all source formats. Verify Observation evidence is not selectively misleading.
5. `baseline_and_agreements`: Separate verified normative behaviour, company claims,
   history, actual meeting agreements and analyst inference. Record unresolved sources.
6. `readability`: Read the concise category headings and bullets (or detailed Option matrices): can a standards
   engineer identify the question, mechanism differences, actual stances and remaining
   uncertainty? Then ensure the source detail adds evidence rather than repetition.

This is semantic self-review, not an independent expert endorsement. Programmatic
validation checks structure and source presence; it cannot certify these findings.
