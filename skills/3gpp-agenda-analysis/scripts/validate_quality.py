"""Mechanical gates for v2. These do not evaluate semantic correctness."""
from hashlib import sha256
from pathlib import Path

STANCES = {"propose", "support", "oppose", "conditional", "study", "unclear", "reserve"}
REVIEW_FIELDS = {"dimension_boundaries", "stance_attribution", "reason_entailment",
                 "cross_dimension_coverage", "baseline_and_agreements", "readability"}


def validate_quality(analysis, docs, canonical):
    errors, warnings = [], []
    sources = {}
    for tdoc, doc in docs.items():
        text = Path(doc['clean_markdown']).read_text(encoding='utf-8')
        sources[tdoc] = canonical(text)
        if not doc.get('clean_sha256') or sha256(text.encode('utf-8')).hexdigest() != doc['clean_sha256']:
            errors.append(f'{tdoc}: missing or changed clean source hash; reprepare and review')
    def require(obj, key, prefix):
        if not isinstance(obj.get(key), str) or not obj[key].strip():
            errors.append(f'{prefix}: missing {key}')

    baseline = analysis.get('baseline_check', {})
    if baseline.get('status') not in {'verified', 'not-needed', 'unverified'}:
        errors.append('baseline_check: invalid or missing status')
    require(baseline, 'note_zh', 'baseline_check')
    if baseline.get('status') == 'verified' and not baseline.get('references'):
        errors.append('baseline_check: verified requires exact specification versions/clauses and sources')
    if baseline.get('status') == 'unverified':
        warnings.append('Specification baseline is unverified; no verified compliance conclusions allowed')
    require(analysis, 'limitations_zh', 'analysis')
    review = analysis.get('semantic_review', {})
    for key in sorted(REVIEW_FIELDS):
        require(review, key, 'semantic_review (record checks and findings, not a boolean)')

    positions = {}
    locations = {}
    for ti, topic in enumerate(analysis.get('topics', []), 1):
        for si, solution in enumerate(topic.get('solutions', []), 1):
            pp = list(solution.get('positions', []))
            for scheme in solution.get('sub_schemes', []):
                pp.extend(scheme.get('positions', []))
            for position in pp:
                pid = position.get('position_id')
                positions[pid] = position
                locations[pid] = (ti, si)
                prefix = f'Position {pid}'
                require(position, 'reason_zh', prefix)
                status = position.get('reason_status')
                if status not in {'source-supported', 'limited'}:
                    errors.append(f'{prefix}: invalid or missing reason_status')
                indices = position.get('reason_evidence_indices', [])
                evidence = position.get('evidence_quotes', [])
                quotes = [canonical(e.get('quote', '')) for e in evidence]
                if len(quotes) != len(set(quotes)):
                    errors.append(f'{prefix}: duplicated supporting evidence; deduplicate and remap indices')
                if status == 'source-supported' and not indices:
                    errors.append(f'{prefix}: source-supported reason requires evidence indices')
                for index in indices:
                    if type(index) is not int or index < 0 or index >= len(evidence):
                        errors.append(f'{prefix}: invalid reason evidence index {index}')
                if status == 'limited':
                    warnings.append(f'{prefix}: technical justification is limited')
    referenced = set()
    for ti, topic in enumerate(analysis.get('topics', []), 1):
        for si, solution in enumerate(topic.get('solutions', []), 1):
            prefix = f'Topic {ti} solution {si}'
            for key in ('decision_question_zh', 'comparison_zh', 'option_relation_zh', 'status_basis_zh'):
                require(solution, key, prefix)
            if solution.get('positions') and solution.get('sub_schemes'):
                errors.append(f'{prefix}: do not mix solution and sub-scheme positions (renderer would omit some)')
            local_refs = set()
            for oi, option in enumerate(solution.get('option_rows', []), 1):
                if not option.get('company_refs'):
                    errors.append(f'{prefix} option {oi}: must reference source positions')
                seen = set()
                for ref in option.get('company_refs', []):
                    pid = ref.get('position_id')
                    if pid in seen:
                        errors.append(f'{prefix} option {oi}: duplicate position reference {pid}')
                    seen.add(pid)
                    position = positions.get(pid)
                    if not position:
                        errors.append(f'{prefix}: unknown option position_id {pid}')
                        continue
                    referenced.add(pid)
                    local_refs.add(pid)
                    tdoc = str(ref.get('tdoc', '')).upper()
                    if tdoc != str(position.get('tdoc', '')).upper() or ref.get('company') != position.get('company'):
                        errors.append(f'{prefix}: option attribution differs from position {pid}')
                    if ref.get('stance') not in STANCES:
                        errors.append(f'{prefix}: invalid or missing stance for {pid}')
                    require(ref, 'basis_quote', f'{prefix} reference {pid}')
                    quote = canonical(ref.get('basis_quote', ''))
                    if not quote or quote not in sources.get(tdoc, ''):
                        errors.append(f'{prefix}: stance basis_quote not found for {pid}')
                    if ref.get('stance') == 'conditional':
                        require(ref, 'condition_zh', f'{prefix} reference {pid}')
            for pid, location in locations.items():
                if location == (ti, si) and pid not in local_refs:
                    errors.append(f'{prefix}: primary position {pid} missing from local Option references')
    for pid in positions.keys() - referenced:
        errors.append(f'Position {pid}: missing Option reference')
    return errors, warnings
