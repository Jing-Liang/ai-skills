#!/usr/bin/env python3
"""Behavioral regression: revision semantics, separators, group mapping, auto checks, validation gates and optional real CRs."""
import argparse
import copy
import json
from pathlib import Path
import tempfile
from lxml import etree as E
import cr_review as c


def run(case_dir=None, out=None):
    results = []

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        results.append({'check': name, 'result': 'pass'})

    # ---- revision semantics
    p = E.fromstring(('<w:p xmlns:w="'+c.N['w']+'"><w:r><w:t>base </w:t></w:r><w:del><w:r><w:delText>old</w:delText></w:r></w:del><w:ins><w:r><w:t>new</w:t></w:r></w:ins><w:moveFrom><w:r><w:t> from</w:t></w:r></w:moveFrom><w:moveTo><w:r><w:t> to</w:t></w:r></w:moveTo></w:p>').encode())
    check('Original excludes inserted and moved-to text', c.tx(p, 'original') == 'base old from')
    check('Accepted excludes deleted and moved-from text', c.tx(p) == 'base new to')
    table = E.fromstring(('<w:tbl xmlns:w="'+c.N['w']+'"><w:tr><w:trPr><w:del/></w:trPr><w:tc><w:p><w:r><w:t>deleted row</w:t></w:r></w:p></w:tc></w:tr><w:tr><w:trPr><w:ins/></w:trPr><w:tc><w:p><w:r><w:t>new row</w:t></w:r></w:p></w:tc></w:tr></w:tbl>').encode())
    check('Tracked table rows remain distinct in Original/Accepted', c.row_values(table, 'original') == [['deleted row']] and c.row_values(table, 'accepted') == [['new row']])

    # ---- change separators used by different companies
    for s in ['==============First change==============', '=====Start of change=====', '*** Next change ***', '<<<End of changes>>>',
              '--- Start of change 2 ---', 'End of the first change', '===== Change #3 =====', '** Second Change **']:
        check('Separator recognised: '+s, c.SEP.match(s))
    for s in ['The first change is needed because', '5.3.2 Retransmission', '', 'Change Request']:
        check('Not a separator: '+repr(s), not c.SEP.match(s))

    # ---- catalog and groups
    catalog = c.read_json(c.ROOT/'references/rules.json')
    groups = c.read_json(c.ROOT/'references/check-groups.json')
    check('182 handbook blocks retained once', [r['id'] for r in catalog['rules'] if r['id'].startswith('H')] == ['H%03d' % i for i in range(1, 183)])
    c.verify_groups(catalog, groups)
    check('Every rule mapped exactly once to a group or reference', True)
    broken = copy.deepcopy(groups); broken['groups'][0]['rules'].append(broken['groups'][1]['rules'][0])
    try:
        c.verify_groups(catalog, broken); dup_rejected = False
    except SystemExit:
        dup_rejected = True
    check('Duplicate rule mapping rejected', dup_rejected)

    # ---- auto checks on synthetic evidence
    def ev(**cover):
        base = {'Spec': '38.331', 'CR number': '1234', 'Rev': '-', 'Current version': '19.3.0', 'Title': 'Correction on X',
                'Source to WG': 'Company A', 'Source to TSG': 'R2', 'Work item code': 'NR_X-Core', 'Category': 'F', 'Release': 'Rel-19',
                'Clauses affected': '5.1', '_header_lines': ['3GPP TSG-RAN WG2 Meeting #136\tR2-2600001'], '_header_tdoc': 'R2-2600001'}
        base.update(cover)
        return {'path': 'R2-2600001 x.docx', 'first_change_paragraph': 10, 'cover_fields': base, 'comments': [],
                'revision_counts_by_region': {'body': 1},
                'revisions': [{'region': 'body', 'nested': False, 'author': 'a', 'paragraph': 12, 'type': 'ins', 'text': 'x'}],
                'paragraphs': [{'p': 11, 'region': 'body', 'accepted': '5.1\tGeneral', 'original': '5.1\tGeneral', 'style_name': 'heading 3', 'style_id': 'Heading3', 'direct_runs': []},
                               {'p': 12, 'region': 'body', 'accepted': 'text new', 'original': 'text', 'style_name': 'Normal', 'style_id': 'Normal', 'direct_runs': []}]}
    auto, cond = c.auto_checks(ev())
    check('Clean synthetic CR passes cover checks', all(auto[k]['status'] == '通过' for k in ('H004', 'H006', 'H009', 'H010', 'H064', 'H014', 'H114') if k in auto) and 'H114' not in auto)
    check('Cat F triggers magic-sentence group', cond['magic_sentence'] and not cond['asn1'])
    auto, _ = c.auto_checks(ev(Title='Correction on X (Rel-19)', Spec='TS 38.331'))
    check('Release in title flagged (H064)', auto['H064']['status'] == '建议调整')
    check('TS prefix in spec field flagged (H004)', auto['H004']['status'] == '问题')
    unknown = ev(); unknown['first_change_paragraph'] = None
    unknown['revisions'] = []
    auto, _ = c.auto_checks(unknown)
    check('Unknown cover/body boundary never yields definite no-revision problem', auto['H114']['status'] == '待确认' and auto['H060']['status'] == '待确认')

    # ---- validation gates and rendering
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp)/'sample.docx'; source.write_bytes(b'validation-source')
        review = c.initialize([source], catalog, groups)
        check('Fresh review cannot be issued as completed report', bool(c.validate(review, catalog, groups)))
        review['summary'] = 'Validation fixture: all groups deliberately pending.'
        for g in review['documents'][0]['groups']:
            g.update(status='待确认', note='Validation fixture; source not reviewed.', next_step='Read source and obtain evidence.')
        check('Transparent pending report accepted', not c.validate(review, catalog, groups))
        bad = copy.deepcopy(review); bad['documents'][0]['groups'].pop()
        check('Missing group is rejected', any('missing/extra' in e for e in c.validate(bad, catalog, groups)))
        bad = copy.deepcopy(review); bad['documents'][0]['groups'][0].update(status='通过', evidence=[])
        check('Passing without evidence is rejected', any('evidence required' in e for e in c.validate(bad, catalog, groups)))
        bad = copy.deepcopy(review); bad['documents'][0]['groups'][0]['next_step'] = ''
        check('Pending without next step is rejected', any('next_step' in e for e in c.validate(bad, catalog, groups)))
        bad = copy.deepcopy(review); bad['documents'][0]['groups'][0].update(status='问题', evidence=['x'])
        check('Problem without finding is rejected', any('finding_ids' in e for e in c.validate(bad, catalog, groups)))
        bad = copy.deepcopy(review); bad['findings'].append({'id': 'M1', 'kind': '确定问题', 'title': 't', 'document_ids': ['D001'], 'location': 'l', 'evidence': ['e'], 'basis': 'b', 'recommendation': 'r'})
        check('Orphan finding is rejected', any('not referenced' in e for e in c.validate(bad, catalog, groups)))
        bad = copy.deepcopy(review); bad['documents'][0]['rule_overrides'] = {'H999': {'status': '通过', 'note': 'x', 'evidence': ['x']}}
        check('Unknown rule override is rejected', any('unknown rule' in e for e in c.validate(bad, catalog, groups)))
        ok = copy.deepcopy(review)
        ok['findings'].append({'id': 'M1', 'kind': '确定问题', 'title': 'Issue <b>', 'document_ids': ['D001'], 'location': 'p1', 'evidence': ['<script>'], 'basis': 'H064', 'recommendation': 'fix'})
        ok['documents'][0]['groups'][0].update(status='问题', evidence=['p1'], finding_ids=['M1'])
        check('Group linked to finding accepted', not c.validate(ok, catalog, groups))
        html = c.render(dict(ok, summary='<script>'), catalog, groups)
        check('Rendered HTML escapes input content', '<script>' not in html and '&lt;script&gt;' in html)
        check('Report puts findings before group table and matrix in collapsed appendix',
              html.index('<h2>问题与修改建议') < html.index('<h2>检查组结果') < html.index('完整规则覆盖矩阵') and '<details>' in html)
        rows = c.rule_matrix(ok['documents'][0], groups)
        check('Coverage matrix expands to every catalog rule', sorted(r[0] for r in rows) == sorted(r['id'] for r in catalog['rules']))
        source.write_bytes(b'changed')
        check('Changed source is rejected', any('changed' in e for e in c.validate(review, catalog, groups)))

    # ---- optional real CR case: directory with <TDoc>/*.docx and specs/<name>/<name>.docx
    if case_dir:
        root = Path(case_dir)
        pairs = [(root/'R2-2608328', root/'specs/38331-hi0/38331-hi0.docx'), (root/'R2-2608332', root/'specs/38322-j30/38322-j30.docx')]
        with tempfile.TemporaryDirectory() as temp:
            args = []
            for crdir, base in pairs:
                args.append([str(next(crdir.glob('*.docx'))), str(base)])
            before = [c.sha(a[0]) for a in args]
            c.prepare(args, temp, str(c.ROOT/'references/rules.json'))
            review = c.read_json(Path(temp)/'review.json')
            for i, crdir in enumerate(pairs, 1):
                cmp = c.read_json(Path(temp)/f'evidence/cr{i}-baseline-comparison.json')
                check(f'Real CR {i}: all Original paragraphs match baseline', set(cmp['summary']['paragraphs']) == {'exact-text-candidate'})
            d1, d2 = review['documents']
            check('Real CR 1: only H064 auto issue', [k for k, a in d1['auto_checks'].items() if a['status'] != '通过'] == ['H064'])
            check('Real CR 2: no auto issue', all(a['status'] == '通过' for a in d2['auto_checks'].values()))
            check('Real CRs untouched', before == [c.sha(a[0]) for a in args])
    payload = {'checks_passed': len(results), 'checks': results, 'case_dir': str(case_dir) if case_dir else None,
               'boundary': 'Tests validate extraction, auto checks and report gates. They do not establish technical correctness of future CR reviews.'}
    if out:
        c.write_json(out, payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case-dir'); parser.add_argument('--out')
    args = parser.parse_args(); run(args.case_dir, args.out)
