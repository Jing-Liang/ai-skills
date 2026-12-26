#!/usr/bin/env python3
"""Validate and render concise agenda notes; technical judgements are authored inputs."""
import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path

CURRENT = {'company-proposal', 'explicit-proposal', 'implicit-position'}


def evidence_canonical(text):
    """Ignore markup and layout, never arithmetic operators inside expressions."""
    text = unicodedata.normalize('NFKC', text or '')
    text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', text)
    text = text.replace('\\_', '_').replace('*', '').replace('`', '')
    text = re.sub(r'(?m)^[ \t]*[-+][ \t]+', '', text)
    return re.sub(r'\s+', ' ', text).strip(' |[]')


def validate(manifest, inventory, brief):
    errors = []
    docs = {d['tdoc']: d for d in manifest['documents']}
    proposals = {p['proposal_id']: p for p in inventory['items'] if p['source_kind'] in CURRENT}
    reviews = {r['tdoc']: r for r in inventory.get('document_reviews', [])}
    sources = {}
    for tdoc, doc in docs.items():
        if reviews.get(tdoc, {}).get('semantic_review_status') != 'reviewed':
            errors.append(f'{tdoc}: full document review incomplete')
        path = Path(doc['clean_markdown'])
        if not path.is_file():
            errors.append(f'{tdoc}: source file missing')
            continue
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != doc['clean_sha256']:
            errors.append(f'{tdoc}: source hash changed')
        sources[tdoc] = evidence_canonical(raw.decode('utf-8'))
    if brief.get('schema_version') not in {'brief-1', 'brief-2', 'brief-3'}:
        errors.append('schema_version must be brief-1, brief-2 or brief-3')
    strict_scope = brief.get('schema_version') == 'brief-3'
    if strict_scope and not str(brief.get('analysis_scope', '')).strip():
        errors.append('brief-3 requires the user analysis_scope')
    if not brief.get('title') or not brief.get('scope_note') or not brief.get('sections'):
        errors.append('title, scope_note and sections are required')
    used, seen_items, quoted = set(), set(), 0
    for section in brief.get('sections', []):
        if not section.get('title') or not section.get('items'):
            errors.append('section requires title and items')
        for item in section.get('items', []):
            iid = item.get('id')
            if not iid or iid in seen_items:
                errors.append(f'duplicate or empty item id: {iid}')
            seen_items.add(iid)
            if not item.get('label') or not item.get('points'):
                errors.append(f'{iid}: label and points required')
            for point in item.get('points', []):
                refs = point.get('sources', [])
                tdocs = {r.get('tdoc') for r in refs}
                if not point.get('text') or not refs or not point.get('proposal_ids'):
                    errors.append(f'{iid}: text, sources and proposal_ids required')
                for r in refs:
                    if r.get('tdoc') not in docs or not r.get('company'):
                        errors.append(f'{iid}: invalid source {r}')
                for pid in point.get('proposal_ids', []):
                    if pid not in proposals:
                        errors.append(f'{iid}: unknown current proposal {pid}')
                    elif proposals[pid]['tdoc'] not in tdocs:
                        errors.append(f'{iid}: proposal source not attributed: {pid}')
                    elif proposals[pid].get('review_status') != 'reviewed':
                        errors.append(f'{pid}: inventory review incomplete')
                    used.add(pid)
                linked_docs = {proposals[p]['tdoc'] for p in point.get('proposal_ids', []) if p in proposals}
                if tdocs - linked_docs:
                    errors.append(f'{iid}: attributed source has no linked proposal')
                for q in point.get('excerpts', []):
                    quoted += 1
                    text = evidence_canonical(q.get('text', ''))
                    if q.get('tdoc') not in tdocs or not text or text not in sources.get(q.get('tdoc'), ''):
                        errors.append(f'{iid}: English excerpt missing or wrongly attributed: {q}')
                    if brief.get('schema_version') in {'brief-2', 'brief-3'}:
                        anchor = q.get('after', '')
                        if not anchor or point.get('text', '').count(anchor) != 1:
                            errors.append(f'{iid}: excerpt needs one unambiguous local after anchor')
                        if q.get('purpose') not in {'mechanism', 'condition', 'rationale', 'example', 'boundary'} or not q.get('adds_detail', '').strip():
                            errors.append(f'{iid}: excerpt needs purpose and incremental-detail review')
    omitted = brief.get('omitted_positions', {})
    for pid, reason in omitted.items():
        if pid not in proposals or pid in used or not str(reason).strip():
            errors.append(f'invalid omission: {pid}')
        elif proposals[pid].get('review_status') != 'reviewed':
            errors.append(f'{pid}: omitted inventory item not reviewed')
        if strict_scope:
            if not isinstance(reason, dict) or not str(reason.get('reason', '')).strip():
                errors.append(f'{pid}: omission requires structured scope or duplicate evidence')
                continue
            if reason.get('kind') == 'out_of_scope':
                if not str(reason.get('scope_basis', '')).strip():
                    errors.append(f'{pid}: out_of_scope omission requires user scope_basis')
            elif reason.get('kind') == 'duplicate':
                covered = reason.get('covered_by', [])
                if (not isinstance(covered, list) or not covered or
                        any(not isinstance(ref, str) or ref not in used or
                            proposals.get(ref, {}).get('tdoc') != proposals.get(pid, {}).get('tdoc')
                            for ref in covered)):
                    errors.append(f'{pid}: duplicate requires retained same-document proposal IDs')
            else:
                errors.append(f'{pid}: omission kind must be out_of_scope or duplicate')
    missing = set(proposals) - used - set(omitted)
    if missing:
        errors.append(f'unreviewed disposition: {sorted(missing)}')
    warnings = []
    if omitted and not strict_scope:
        warnings.append('Legacy omission reasons do not establish scope or retained duplicate coverage; review before reuse.')
    for tdoc, review in reviews.items():
        if 'selected_position_ids' in review:
            expected = {p for p in used if proposals.get(p, {}).get('tdoc') == tdoc}
            if set(review['selected_position_ids']) != expected:
                warnings.append(f'{tdoc}: selected_position_ids is stale; synchronize it with the brief')
    return {'errors': errors, 'warnings': warnings, 'sections': len(brief.get('sections', [])),
            'items': len(seen_items), 'excerpts': quoted, 'positions_grouped': len(used),
            'secondary_positions_omitted': len(omitted)}


def source_label(ref):
    return f"{ref['company']}（{ref['tdoc']}）"


def inline_chunks(point):
    """Place each evidence group immediately after its authored claim anchor."""
    text = point['text']
    groups = {}
    for q in point.get('excerpts', []):
        anchor = q.get('after')
        if anchor and text.count(anchor) != 1:
            raise ValueError('Ambiguous or missing evidence anchor')
        offset = text.index(anchor) + len(anchor) if anchor else len(text)
        groups.setdefault(offset, []).append(q)
    cursor = 0
    for offset, quotes in sorted(groups.items()):
        yield False, text[cursor:offset]
        rendered = []
        for q in quotes:
            attribution = '' if len(point['sources']) == 1 else q['tdoc'] + '：'
            label = q.get('label', '')
            if label:
                attribution += label + '：'
            rendered.append(f"{attribution}“{q['text']}”")
        yield True, '（' + '；'.join(rendered) + '）'
        cursor = offset
    if cursor < len(text):
        yield False, text[cursor:]


def point_text(point):
    return '、'.join(source_label(s) for s in point['sources']) + '：' + ''.join(t for _, t in inline_chunks(point))


def coverage_review(manifest, inventory, brief):
    """Expose source-to-summary meaning for manual review, without scoring it."""
    mapped = {}
    for section in brief['sections']:
        for item in section['items']:
            for index, point in enumerate(item['points'], 1):
                for pid in point['proposal_ids']:
                    mapped.setdefault(pid, []).append(
                        (f"{section['title']} / {item['label']} / {item['id']}.{index}", point))
    docs = {d['tdoc']:d for d in manifest['documents']}
    lines = ['# 原文与总结逐项复核底稿', '',
             '仅用于内部回看；编号映射和程序通过均不证明语义完整。', '',
             '范围：' + brief.get('analysis_scope', brief['scope_note']), '',
             '核对各原文独立动作、选项、条件是否在对应句中出现；引文是否属于当前方案；省略是否确属范围外或同稿重复。', '']
    for proposal in inventory['items']:
        if proposal['source_kind'] not in CURRENT:
            continue
        pid = proposal['proposal_id']
        doc = docs[proposal['tdoc']]
        lines.extend([f"## {proposal['company']} {proposal['tdoc']} {proposal['label']} ({pid})", '',
                      f"来源：{doc['clean_markdown']}，行 {proposal.get('source_line_start', '?')}–{proposal.get('source_line_end', '?')}", ''])
        for warning in proposal.get('extraction_warnings', []):
            lines.extend(['提取提醒：' + warning, ''])
        lines.extend(['**原文候选**', ''])
        lines.extend('> ' + line for line in proposal['proposal_text'].splitlines())
        lines.append('')
        for location, point in mapped.get(pid, []):
            lines.extend(['**正文对应：' + location + '**', '', point_text(point), ''])
        if pid in brief.get('omitted_positions', {}):
            lines.extend(['**省略依据**', '',
                          json.dumps(brief['omitted_positions'][pid], ensure_ascii=False), ''])
        elif pid not in mapped:
            lines.extend(['**没有正文对应或省略记录，须处理。**', ''])
    return '\n'.join(lines)


def markdown(brief):
    lines = ['# ' + brief['title'], '', brief['scope_note'], '']
    for n, section in enumerate(brief['sections'], 1):
        lines.extend([f"## {n}、{section['title']}", ''])
        for item in section['items']:
            lines.extend(['**' + item['label'] + '**', ''])
            for p in item['points']:
                lines.extend(['- ' + point_text(p), ''])
    return '\n'.join(lines)


def docx(brief, output):
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    d = Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.top_margin = sec.bottom_margin = Inches(0.78)
    sec.left_margin = sec.right_margin = Inches(0.85)
    for name in ('Normal', 'Title', 'Heading 1', 'Heading 2', 'Header', 'Footer'):
        st = d.styles[name]
        st.font.name = 'Arial'
        st.font.size = Pt(10)
        st.font.color.rgb = RGBColor(0, 0, 0)
        fonts = st.element.get_or_add_rPr().get_or_add_rFonts()
        fonts.set(qn('w:eastAsia'), '宋体')
        fonts.set(qn('w:cs'), 'Arial')
        size_cs = OxmlElement('w:szCs')
        size_cs.set(qn('w:val'), '20')
        st.element.get_or_add_rPr().append(size_cs)
        for attr in ('asciiTheme', 'hAnsiTheme', 'eastAsiaTheme', 'cstheme'):
            fonts.attrib.pop(qn('w:' + attr), None)
        for b in st.element.xpath('.//w:pBdr'):
            b.getparent().remove(b)
    normal = d.styles['Normal']
    normal.font.size = Pt(10)
    normal.paragraph_format.line_spacing = 1.10
    normal.paragraph_format.space_after = Pt(4)
    d.styles['Title'].font.size = Pt(10)
    d.styles['Title'].font.bold = True
    d.styles['Title'].paragraph_format.space_after = Pt(5)
    d.styles['Heading 1'].font.size = Pt(10)
    d.styles['Heading 1'].paragraph_format.space_before = Pt(12)
    d.styles['Heading 1'].paragraph_format.space_after = Pt(6)
    d.styles['Heading 2'].font.size = Pt(10)
    d.styles['Heading 2'].paragraph_format.space_before = Pt(7)
    d.styles['Heading 2'].paragraph_format.space_after = Pt(3)
    d.add_paragraph(brief['title'], 'Title')
    note = d.add_paragraph(brief['scope_note'])
    for r in note.runs:
        r.font.size = Pt(10)
        r.font.color.rgb = RGBColor.from_string('555555')
    for n, section in enumerate(brief['sections'], 1):
        d.add_paragraph(f"{n}、{section['title']}", 'Heading 1')
        for item in section['items']:
            d.add_paragraph(item['label'], 'Heading 2')
            for point in item['points']:
                p = d.add_paragraph()
                p.paragraph_format.left_indent = Inches(.12)
                p.paragraph_format.first_line_indent = Inches(-.12)
                p.paragraph_format.widow_control = True
                p.paragraph_format.keep_together = True
                p.add_run('• ')
                # Native editable text; bold only the company/TDoc search keys.
                p.add_run('、'.join(source_label(s) for s in point['sources']) + '：').bold = True
                for is_quote, text in inline_chunks(point):
                    r = p.add_run(text)
                    if is_quote:
                        r.font.color.rgb = RGBColor.from_string('333333')
    footer = sec.footer.paragraphs[0]
    footer.alignment = 2
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'PAGE')
    footer._p.append(field)
    d.core_properties.title = brief['title']
    d.core_properties.subject = '按技术方向归类的简明文稿笔记'
    d.save(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--proposal-inventory', type=Path, required=True)
    parser.add_argument('--brief', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--validation-report', type=Path)
    parser.add_argument('--coverage-review', type=Path,
                        help='Write an internal source-to-summary review, not a completeness certificate')
    args = parser.parse_args()
    m, inv, b = [json.loads(p.read_text()) for p in (args.manifest, args.proposal_inventory, args.brief)]
    result = validate(m, inv, b)
    if inv.get('manifest_sha256') != hashlib.sha256(args.manifest.read_bytes()).hexdigest():
        result['errors'].append('Inventory was prepared against a different source manifest')
    if args.validation_report:
        args.validation_report.parent.mkdir(parents=True, exist_ok=True)
        args.validation_report.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False))
    if result['errors']:
        raise SystemExit(1)
    if args.coverage_review:
        args.coverage_review.parent.mkdir(parents=True, exist_ok=True)
        args.coverage_review.write_text(coverage_review(m, inv, b), encoding='utf-8')
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        if args.output.suffix == '.docx':
            docx(b, args.output)
        elif args.output.suffix == '.md':
            args.output.write_text(markdown(b))
        else:
            raise SystemExit('Output must be .docx or .md')


if __name__ == '__main__':
    main()
