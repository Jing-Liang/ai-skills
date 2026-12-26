#!/usr/bin/env python3
"""大白话报告的自包含回归测试。

不依赖任何真实 CR：用 `references/check-groups.json` + `references/rules.json` 现造一份合法的
review.json（24 个组齐全、finding 全部被引用、原件用临时文件占位），再走 draft -> 改写 -> render。
覆盖：骨架生成的归类、待确认项收集、HTML 结构、附录计数、风格 lint 的正反面、strict 与退出码。

运行（模块方式，见 references/pitfalls.md）：
    python -m test_render_plain            # 全绿则退出码 0
    python -m test_render_plain --out result.json
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile

import cr_review as cr
import render_plain as rp

RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append({'name': name, 'ok': bool(ok), 'detail': '' if ok else str(detail)})
    print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else '\n      ' + str(detail)))
    return ok


def make_review(doc_path):
    catalog = cr.read_json(cr.ROOT / 'references/rules.json')
    groups = cr.read_json(cr.ROOT / 'references/check-groups.json')
    rid = {r['id'] for r in catalog['rules']}
    gids = [g['id'] for g in groups['groups']]
    first_rules = {g['id']: [r for r in g['rules'] if r in rid] for g in groups['groups']}
    xrule = next(r for r in sorted(rid) if r.startswith('X'))

    records = []
    for gid in gids:
        records.append({'group': gid, 'status': '通过', 'note': '合成回归样例：无异常',
                        'evidence': ['test-fixture'], 'finding_ids': []})
    # 第 1 组：一条要动手改的问题；第 2 组：一条要问作者的技术疑点
    q_rule = first_rules[gids[0]][0]
    t_rule = first_rules[gids[1]][0]
    records[0].update(status='建议调整', note='合成：封面字段不完整', finding_ids=['M001'])
    records[1].update(status='待确认', note='合成：缺少可核验的外部记录',
                      finding_ids=['T001'], next_step='查官方会议清单后确认')
    review = {
        'schema_version': cr.SCHEMA,
        'handbook': '05/2026',
        'catalog_sha256': cr.chash(catalog),
        'groups_sha256': cr.chash(groups),
        'summary': '合成样例：1 处要改，1 处要问，2 处未能核验。',
        'sources': [
            {'title': 'R2 Handbook', 'path': 'references/r2-handbook-05-26.docx', 'version': '05/2026',
             'retrieved_at': '2026-12-01T00:00:00Z', 'sha256': 'a' * 64, 'use': '规则依据'},
            {'title': 'TS 38.322', 'path': '38322-j30.docx', 'version': 'v19.3.0',
             'retrieved_at': '2026-12-01T00:00:00Z', 'sha256': 'b' * 64, 'use': '基线比对'},
        ],
        'documents': [{
            'id': 'D001', 'name': 'R2-0000000_test.docx', 'path': str(doc_path),
            'sha256': cr.sha(str(doc_path)), 'groups': records,
            'rule_overrides': {xrule: {'status': '待确认', 'note': '合成：外部记录未发布',
                                       'next_step': '会议报告发布后核对', 'evidence': []}},
        }],
        'findings': [
            {'id': 'M001', 'kind': '建议调整', 'title': '封面 Category 缺失', 'document_ids': ['D001'],
             'location': '封面 Category', 'evidence': '封面 Category 为空',
             'basis': q_rule + ' 要求 Category 为 F/A/B/C/D 之一',
             'recommendation': '按实际改动性质填 F 或 A'},
            {'id': 'T001', 'kind': '技术疑点', 'title': '新增分支的作用范围没限定', 'document_ids': ['D001'],
             'location': 'p9 新增段', 'evidence': 'p9 新增句子未写范围',
             'basis': 'handbook 未覆盖，属实现相关；旁证 ' + t_rule,
             'recommendation': '请作者确认是全生命周期只加一次，还是每次重建都加'},
        ],
    }
    return review, catalog, groups, {'q_rule': q_rule, 't_rule': t_rule, 'xrule': xrule}


def fill_content(content, review):
    """把 draft 骨架里的 TODO 替换成可渲染内容（模拟审查者的改写步骤）。"""
    content['subtitle'] = '38.322 · CR0077 rev1 · Cat B · Rel-18 · WI X · 合成公司 · 基线 v19.3.0 · handbook 05/2026'
    content['footer_note'] = '合成样例'
    for sec in content['sections']:
        for it in sec['items']:
            it['chip'] = 'H010 用 shall（强制）' if it['class'] != 'ask' else '手册无对应条款，属技术判断'
            it['blocks'] = [
                {'type': 'quote', 'rule': 'X10', 'zh': '白话一句'},
                {'type': 'step', 'label': '情况', 'html': '现在写的是 <code>Architecure</code>，拼错了。'},
                {'type': 'diff', 'caption': '封面第一栏', 'lines': [
                    {'label': '现在', 'segs': [['s', 'All 5G '], ['x', 'architecure'], ['s', ' options']]},
                    {'label': '改成', 'segs': [['s', 'All 5G '], ['a', 'architecture'], ['s', ' options']]}]},
                {'type': 'note', 'text': '边界：不影响判定，只是表述。'},
            ]
    for row in content['quick']:
        row['now'] = '现状'
        row['to'] = '建议'
    return content


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', help='把结果写成 JSON')
    a = ap.parse_args()

    temp = Path(tempfile.mkdtemp(prefix='ran2-test-'))
    try:
        doc = temp / 'R2-0000000_test.docx'
        doc.write_bytes(b'PK\x03\x04 synthetic placeholder, never parsed')
        review, catalog, groups, ids = make_review(doc)
        review_path = temp / 'review.json'
        cr.write_json(review_path, review)

        # ---- 基线：合成 review.json 自身应通过校验
        check('Synthetic review.json passes validate', not cr.validate(review, catalog, groups),
              cr.validate(review, catalog, groups))

        # ---- draft
        content_path = temp / 'content.json'
        rc = rp.main(['draft', '--review', str(review_path), '--out', str(content_path)])
        draft = cr.read_json(content_path) if content_path.exists() else {}
        check('draft exits 0 and writes content.json', rc == 0 and bool(draft), rc)
        secs = draft.get('sections') or []
        check('draft produces two sections', [s.get('heading') for s in secs] == ['问题与修改建议', '需要讨论的技术点'], secs)
        check('draft puts 建议调整 into problems and 技术疑点 into questions',
              len(secs[0]['items']) == 1 and len(secs[1]['items']) == 1
              and secs[1]['items'][0]['class'] == 'ask', [len(s['items']) for s in secs])
        unchecked = draft.get('unchecked') or []
        check('draft collects 待确认 group and override into unchecked',
              [u['group'] for u in unchecked] == [groups['groups'][1]['id'], ids['xrule']], unchecked)
        check('unchecked entries carry next_step text',
              all('下一步' in u['body'] for u in unchecked), unchecked)
        check('draft carries handbook version and quick rows',
              draft.get('handbook') == '05/2026' and len(draft.get('quick') or []) == 2, draft.get('quick'))

        # ---- render
        fill_content(draft, review)
        cr.write_json(content_path, draft)
        html_path = temp / 'out.html'
        rc = rp.main(['render', '--review', str(review_path), '--content', str(content_path), '--out', str(html_path)])
        html = html_path.read_text('utf-8') if html_path.exists() else ''
        check('render exits 0 and writes HTML', rc == 0 and len(html) > 4000, (rc, len(html)))
        check('render is strict-warning-free on a filled content.json',
              not rp.lint(draft, review, 2)[1], rp.lint(draft, review, 2)[1])
        for needle, label in [('class="exec-banner ', 'executive verdict banner'),
                              ('一页修稿清单（边改 Word 边打勾）', 'interactive fix checklist'),
                              ('class="card item sev-card-shall"', 'shall card'),
                              ('class="card ask sev-card-ask"', 'ask card'),
                              ('class="copy-fix"', 'one-click copy rewrite button'),
                              ('class="x"', 'deletion span'), ('class="a"', 'addition span'),
                              ('<h2>未能核验</h2>', 'unchecked section'),
                              ('A. 24 个检查组的结果', 'group appendix'),
                              ('B. ', 'matrix appendix'), ('C. 用到的资料、版本与哈希', 'source appendix')]:
            check('HTML contains ' + label, needle in html, needle)
        rows = cr.rule_matrix(review['documents'][0], groups)
        check('footer counts match the expanded matrix',
              f'{len(rows)} 条规则' in html and '24 个检查组' in html and '3gpp-cr-review v2' in html,
              f'rows={len(rows)}')
        check('quote text comes from rules.json verbatim',
              catalog['rules'][[r['id'] for r in catalog['rules']].index('X10')]['text'][:40]
              in html.replace('&quot;', '"').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>'),
              'X10 text missing')
        check('executive verdict banner sits above findings',
              html.index('class="exec-banner ') < html.index('<h2>问题与修改建议'),
              'exec-banner should precede findings')

        batch = json.loads(json.dumps(review))
        second = json.loads(json.dumps(batch["documents"][0]))
        second.update(id="D002", name="R2-0000001_fixture.docx", rule_overrides={})
        for group in second["groups"]:
            group.update(status="通过", note="Test coverage", evidence=["fixture"], finding_ids=[])
        second["groups"][2].update(status="待确认", note="Second document missing revision evidence",
                                   next_step="Read original", evidence=[])
        batch["documents"].append(second)
        batch["findings"].reverse()
        batch_content = rp.build_draft(batch, catalog, groups)
        batch_content["unchecked"] = []
        batch_content["verdict"] = "Stale presentation value"
        batch_content["sections"][0]["items"][0]["blocks"].append(
            {"type": "raw", "html": '<img src="https://example.invalid"><b>Safe fragment</b>'})
        batch_html = rp.render_html(batch_content, batch, catalog, groups, cr)
        check("Both CRs and their uncertain items appear in the HTML",
              "D002" in batch_html and "R2-0000001_fixture.docx" in batch_html
              and "Second document missing revision evidence" in batch_html
              and "48 个检查组" in batch_html and "408 条规则" in batch_html)
        check("Conclusion comes from review.json only",
              batch["summary"] in batch_html and "Stale presentation value" not in batch_html)
        check("Quick links follow final card order",
              [row["finding_id"] for row in batch_content["quick"]] == ["M001", "T001"]
              and 'href="#finding-2"' in batch_html)
        check("Report style drops external HTML attributes and image tags",
              'https://example.invalid' not in batch_html and '<b>Safe fragment</b>' in batch_html)

        revised = json.loads(json.dumps(catalog))
        revised["handbook"] = "Handbook synthetic version"
        refdir = temp / "revised"
        cr.write_json(refdir / "rules.json", revised)
        revised_groups = dict(groups, catalog_handbook=revised["handbook"])
        cr.write_json(refdir / "check-groups.json", revised_groups)
        revised_review = dict(review, handbook=revised["handbook"], catalog_sha256=cr.chash(revised),
                              groups_sha256=cr.chash(revised_groups))
        revised_path = temp / "revised-review.json"
        cr.write_json(revised_path, revised_review)
        revised_args = ["--review", str(revised_path), "--rules", str(refdir / "rules.json")]
        revised_content = temp / "revised-content.json"
        check("Draft accepts the catalog selected by prepare", rp.main(
            ["draft", *revised_args, "--out", str(revised_content)]) == 0)
        check("Render accepts the catalog selected by prepare", rp.main(
            ["render", *revised_args, "--content", str(revised_content),
             "--out", str(temp / "revised.html")]) == 0)

        # ---- lint 反面
        bad = json.loads(json.dumps(draft))
        bad['summary'] = '总体来看还不错'
        check('lint rejects opening-summary field', any('summary' in e for e in rp.lint(bad, review, 2)[0]))
        bad = json.loads(json.dumps(draft))
        bad['quick'][0]['ref'] = 99
        check('lint rejects out-of-range quick reference', any('超出范围' in e for e in rp.lint(bad, review, 2)[0]))
        bad = json.loads(json.dumps(draft))
        bad['sections'][0]['items'][0]['blocks'][2]['lines'][0]['segs'] = [['q', 'x']]
        check('lint rejects bad diff segment kind', any('diff 段落格式错误' in e for e in rp.lint(bad, review, 2)[0]))
        bad = json.loads(json.dumps(draft))
        bad['sections'][0]['items'][0]['blocks'] = [b for b in bad['sections'][0]['items'][0]['blocks']
                                                    if b['type'] != 'diff']
        check('lint warns when a card has no diff',
              any('没有 diff' in w for w in rp.lint(bad, review, 2)[1]))
        bad = json.loads(json.dumps(draft))
        bad['sections'][0]['items'][0]['class'] = 'ask'
        check('lint warns when ask card sits in the first section',
              any('是 ask 类' in w for w in rp.lint(bad, review, 2)[1]))

        # ---- strict 与退出码
        warn_only = json.loads(json.dumps(draft))
        warn_only['sections'][0]['items'][0]['class'] = 'ask'      # 只是警告，不是错误
        cr.write_json(temp / 'warn-content.json', warn_only)
        rc = rp.main(['render', '--review', str(review_path), '--content', str(temp / 'warn-content.json'),
                      '--out', str(temp / 'warn.html')])
        check('warnings alone still render (exit 0)', rc == 0 and (temp / 'warn.html').exists(), rc)
        rc = rp.main(['render', '--review', str(review_path), '--content', str(temp / 'warn-content.json'),
                      '--out', str(temp / 'warn-strict.html'), '--strict'])
        check('--strict turns warnings into exit 1', rc == 1 and not (temp / 'warn-strict.html').exists(), rc)

        error_content = json.loads(json.dumps(draft))
        error_content['quick'][0]['ref'] = 99                    # 真错误
        cr.write_json(temp / 'bad-content.json', error_content)
        rc = rp.main(['render', '--review', str(review_path), '--content', str(temp / 'bad-content.json'),
                      '--out', str(temp / 'never.html')])
        check('render returns 1 on style error', rc == 1 and not (temp / 'never.html').exists(), rc)
        broken = dict(review, summary='')
        cr.write_json(temp / 'broken.json', broken)
        rc = rp.main(['draft', '--review', str(temp / 'broken.json'), '--out', str(temp / 'no.json')])
        check('draft returns 1 when review.json fails validate', rc == 1, rc)
        check('no output file is written on failure', not (temp / 'never.html').exists()
              and not (temp / 'no.json').exists())
    finally:
        shutil.rmtree(temp, ignore_errors=True)

    failed = [r for r in RESULTS if not r['ok']]
    payload = {'checks_passed': len(RESULTS) - len(failed), 'checks_failed': len(failed),
               'checks': RESULTS,
               'boundary': 'Tests cover rendering, classification and style lint on a synthetic review; '
                           'they do not judge technical correctness of a real CR.'}
    if a.out:
        cr.write_json(a.out, payload)
    print(json.dumps({k: payload[k] for k in ('checks_passed', 'checks_failed')}, ensure_ascii=False))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
