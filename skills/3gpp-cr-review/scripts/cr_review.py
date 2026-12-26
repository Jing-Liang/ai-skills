#!/usr/bin/env python3
"""Read-only DOCX evidence, automatic mechanical checks, grouped review and issue-first reports.

Python 3.9+ and lxml. This is not a complete Word revision/layout engine.
Typical use: `prepare` (inspect + compare + auto checks + digest + review skeleton), fill review.json groups, `report`.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import difflib
import hashlib
import html
import json
from pathlib import Path
import re
import sys
import time
from zipfile import ZipFile
try:
    from lxml import etree as E
except ImportError:
    E = None

N = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
W = '{' + N['w'] + '}'
ROOT = Path(__file__).resolve().parents[1]
REV = {'ins', 'del', 'moveFrom', 'moveTo', 'rPrChange', 'pPrChange',
       'tblPrChange', 'tblGridChange', 'trPrChange', 'tcPrChange',
       'sectPrChange', 'cellIns', 'cellDel', 'cellMerge', 'numberingChange'}
STATES = {'通过', '问题', '建议调整', '待确认', '不适用', '说明', '提交前补齐'}
ACTIONABLE = {'问题', '建议调整', '提交前补齐'}
SEVERITY = ['确定问题', '提交前补齐', '模板建议', '建议调整', '技术疑点']
_SEP_CORE = re.compile(
    r'^(?:(?:start|begin(?:ning)?|end)\s+of\s+(?:the\s+)?(?:(?:first|next|last|second|third|\d+(?:st|nd|rd|th)?)\s+)?changes?(?:\s*#?\s*\d+)?'
    r'|(?:first|next|last|second|third|fourth|fifth|\d+(?:st|nd|rd|th)?|end)\s+changes?(?:\s*#?\s*\d+)?'
    r'|changes?\s*#?\s*\d+|(?:start|end)\s+of\s+(?:the\s+)?(?:cr|modifications?|text\s+proposal))$', re.I)


class _Sep:
    """Change separators vary between companies: '=== First change ===', '*** Start of change 2 ***', '<<<Next change>>>'."""
    @staticmethod
    def match(s):
        core = re.sub(r'^[\s=*\-_<>#~+\[\]]+|[\s=*\-_<>#~+\[\]]+$', '', s or '')
        core = re.sub(r'\s+', ' ', core).strip().rstrip('.:')
        return bool(core) and len(core) < 60 and bool(_SEP_CORE.match(core))


SEP = _Sep()
TDOC = re.compile(r'\bR2\s*-\s*\d{7}\b')
SCHEMA = 2
TEXT_TAGS = (W+'t', W+'delText', W+'tab', W+'br', W+'cr', W+'noBreakHyphen')
PENDING_NEXT = '在所属检查组中人工确认；结论与自动提示不同时用 rule_overrides 记录。'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read_json(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def write_json(p, value, indent=1):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=indent), encoding='utf-8')
    if not p.is_file() or p.stat().st_size == 0:
        raise SystemExit('Failed to write '+str(p))
    return p


def write_text(p, text):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding='utf-8')
    if not p.is_file() or p.stat().st_size == 0:
        raise SystemExit('Failed to write '+str(p))


def chash(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def tag(x):
    return E.QName(x).localname


def attrs(x):
    return {E.QName(k).localname: v for k, v in x.attrib.items()}


def tx(el, mode='accepted'):
    """Logical text. accepted: drop deleted/moved-from; original: drop inserted/moved-to; all: everything."""
    out = []
    for t in el.iter(*TEXT_TAGS):
        if mode != 'all':
            anc = {a.tag for a in t.iterancestors()}
            if mode == 'accepted' and anc & {W+'del', W+'moveFrom'}:
                continue
            if mode == 'original' and anc & {W+'ins', W+'moveTo'}:
                continue
        out.append({'tab': '\t', 'br': '\n', 'cr': '\n', 'noBreakHyphen': '\u2011'}.get(tag(t), t.text or ''))
    return ''.join(out)


def has_rev(el):
    return next(el.iter(W+'ins', W+'del', W+'moveFrom', W+'moveTo'), None) is not None


def xml(z, name):
    if E is None:
        raise SystemExit('缺少依赖 lxml（解析 .docx 时需要）：请先执行 pip install lxml')
    return E.fromstring(z.read(name), E.XMLParser(resolve_entities=False, no_network=True, huge_tree=True))


def row_values(table, mode):
    rows = []
    for row in table.findall('w:tr', N):
        prop = row.find('w:trPr', N)
        if prop is not None:
            if mode == 'original' and prop.find('w:ins', N) is not None:
                continue
            if mode == 'accepted' and prop.find('w:del', N) is not None:
                continue
        rows.append(['\n'.join(tx(p, mode) for p in cell.findall('.//w:p', N)) for cell in row.findall('w:tc', N)])
    return rows


def clean(s):
    return re.sub(r'\s+', ' ', s or '').strip()


def cover_fields(paragraphs, tables):
    """Semantic cover fields from the CR-Form tables: a label cell ending with ':' and the next non-empty cell."""
    f = {}
    ctabs = [t for t in tables if t['region'] in {'cover', 'unknown'}]
    for t in ctabs:
        for row in t['accepted_rows']:
            cells = [clean(c) for c in row]
            low = [c.lower() for c in cells]
            if 'cr' in low and any(c.startswith('current version') for c in low):
                i = low.index('cr')
                f['Spec'] = next((c for c in reversed(cells[:i]) if c), '')
                f['CR number'] = next((c for c in cells[i+1:] if c and c.lower() != 'rev'), '')
                for j, c in enumerate(low):
                    if c == 'rev':
                        f['Rev'] = next((x for x in cells[j+1:] if x), '')
                    if c.startswith('current version'):
                        f['Current version'] = next((x for x in cells[j+1:] if x), '')
                continue
            if low and low[0].startswith('proposed change affects'):
                rest = cells[1:]
                f['Proposed change affects'] = '; '.join(rest[i]+'='+('X' if i+1 < len(rest) and rest[i+1] else '-')
                                                         for i in range(0, len(rest), 2) if rest[i])
                continue
            hit = next((c for c in cells if re.search(r'other core specifications|test specifications|o&m specifications', c, re.I)), None)
            if hit and len(cells) >= 3:
                f.setdefault('Other specs affected', []).append(hit+': '+('Y' if cells[1] else '')+('N' if cells[2] else '')
                                                               + (' | '+cells[4] if len(cells) > 4 else ''))
                continue
            for j, c in enumerate(cells):
                if c.endswith(':') and len(c) < 45:
                    label = c[:-1].strip()
                    raw = ''
                    for k in range(j+1, len(row)):
                        if clean(row[k]):
                            raw = row[k]
                            break
                    if clean(raw).endswith(':') and len(clean(raw)) < 45:
                        raw = ''
                    if label and label not in f:
                        f[label] = raw.strip() if '\n' in raw.strip() else clean(raw)
    start = min([t['paragraph_start'] for t in ctabs if t['paragraph_start']] or [3])
    head = [p['accepted'] for p in paragraphs if p['p'] < start][:6]
    f['_header_lines'] = head
    m = TDOC.search(head[0]) if head else None
    f['_header_tdoc'] = m.group(0) if m else ''
    return f


def inspect(path, profile='full'):
    """profile=full for CRs; profile=baseline keeps only paragraph text, styles and table rows (fast, small)."""
    path = Path(path).resolve()
    full = profile == 'full'
    warnings = ['Logical text only: paragraph-mark revisions, cell merges/deletions, field evaluation and layout require Word/render review.',
                'Direct formatting and style XML are evidence, not a fully resolved Word/theme formatting engine.']
    with ZipFile(path) as z:
        main = xml(z, 'word/document.xml')
        pp = main.findall('.//w:p', N)
        if not pp:
            raise ValueError('No supported Word paragraphs found; empty or unsupported/Strict OOXML document. Do not mark checks as passed.')
        tracked = has_rev(main)
        indexes = {p: i+1 for i, p in enumerate(pp)}
        if tracked:
            acc = {p: tx(p) for p in pp}
            org = {p: tx(p, 'original') for p in pp}
        else:
            acc = {p: tx(p, 'all') for p in pp}
            org = acc
        separators = [(indexes[p], acc[p]) for p in pp if len(acc[p]) < 150 and SEP.match(acc[p])]
        first = next((n for n, s in separators if re.search(r'first\s+change', s, re.I)), None)
        if first is None and full:
            first = next((n for n, s in separators if not re.search(r'end', s, re.I)), None)
        if full and first is None:
            warnings.append('No First change separator: cover/body assignment is unknown; inspect manually.')

        def region(p):
            if not full:
                return 'body'
            if first is None:
                return 'unknown'
            return 'cover' if indexes.get(p, first) < first else 'body'

        style_names, styles = {}, {}
        if 'word/styles.xml' in z.namelist():
            for s in xml(z, 'word/styles.xml').findall('w:style', N):
                n = s.find('w:name', N)
                sid = s.get(W+'styleId')
                style_names[sid] = n.get(W+'val') if n is not None else sid
                if full:
                    styles[sid] = {'name': style_names[sid], 'type': s.get(W+'type'), 'custom': s.get(W+'customStyle') == '1'}
        paragraphs = []
        for p in pp:
            ps = p.find('w:pPr/w:pStyle', N)
            sid = ps.get(W+'val') if ps is not None else 'Normal'
            item = {'p': indexes[p], 'accepted': acc[p], 'style_name': style_names.get(sid, sid)}
            if full:
                ppr = p.find('w:pPr', N)
                item.update({'region': region(p), 'original': org[p], 'style_id': sid,
                             'pPr_xml': E.tostring(ppr, encoding='unicode') if ppr is not None else None,
                             'direct_runs': [{'text': tx(run, 'all'), 'properties': {tag(a): attrs(a) for a in run.find('w:rPr', N)},
                                              'revision_ancestry': [tag(a) for a in run.iterancestors() if tag(a) in REV]}
                                             for run in p.iter(W+'r') if run.find('w:rPr', N) is not None]})
            paragraphs.append(item)
        tables = []
        for i, t in enumerate(main.iter(W+'tbl'), 1):
            first_p = next(t.iter(W+'p'), None)
            if full:
                item = {'table': i, 'paragraph_start': indexes.get(first_p), 'region': region(first_p) if first_p is not None else 'unknown',
                        'original_rows': row_values(t, 'original'), 'accepted_rows': row_values(t, 'accepted')}
            else:
                item = {'table': i, 'paragraph_start': indexes.get(first_p),
                        'accepted_rows': row_values(t, 'accepted') if tracked else
                        [['\n'.join(tx(p, 'all') for p in cell.findall('.//w:p', N)) for cell in row.findall('w:tc', N)] for row in t.findall('w:tr', N)]}
            tables.append(item)
        result = {'schema_version': SCHEMA, 'profile': profile, 'path': str(path), 'sha256': sha(path),
                  'checked_at': datetime.now(timezone.utc).isoformat(), 'tracked_changes': tracked,
                  'first_change_paragraph': first, 'separators': separators, 'paragraphs': paragraphs, 'tables': tables, 'warnings': warnings}
        if not full:
            return result
        revisions, parts = [], {}
        for name in z.namelist():
            if not re.match(r'word/(document|header\d+|footer\d+|footnotes|endnotes|comments)\.xml$', name):
                continue
            root = main if name == 'word/document.xml' else xml(z, name)
            paras = root.findall('.//w:p', N)
            parts[name] = {'paragraph_count': len(paras), 'accepted_text': '\n'.join(tx(p) for p in paras)[:5000]}
            for rev in root.iter():
                if not isinstance(rev.tag, str) or tag(rev) not in REV:
                    continue
                parent_p = next((a for a in rev.iterancestors() if a.tag == W+'p'), None)
                if parent_p is None:
                    parent_p = next(rev.iter(W+'p'), None)
                doc = name == 'word/document.xml'
                revisions.append({'part': name, 'paragraph': indexes.get(parent_p) if doc else None,
                                  'region': region(parent_p) if parent_p is not None and doc else 'other-or-structural',
                                  'type': tag(rev), **attrs(rev), 'text': tx(rev, 'all'),
                                  'nested': any(tag(a) in REV for a in rev.iterancestors())})
        structural = [r for r in revisions if r['type'] not in {'ins', 'del', 'moveFrom', 'moveTo', 'rPrChange', 'pPrChange'}]
        if structural:
            warnings.append('Structural revisions present: verify Original/Accepted tables and section layout in Word.')
        if next(main.iter(W+'txbxContent'), None) is not None:
            warnings.append('Text boxes present: reading order and duplicate paragraph inclusion need manual review.')
        if next(main.iter(W+'fldChar', W+'instrText'), None) is not None:
            warnings.append('Fields present: stored display text is not recalculated by this extractor.')
        if next(main.iter('{urn:schemas-microsoft-com:vml}imagedata', '{http://schemas.openxmlformats.org/drawingml/2006/main}blip'), None) is not None:
            warnings.append('Figures/images present: check them visually (Draft view visibility, legibility).')
        comments = []
        if 'word/comments.xml' in z.namelist():
            comments = [{'id': c.get(W+'id'), 'author': c.get(W+'author'), 'text': tx(c, 'all')}
                        for c in xml(z, 'word/comments.xml').findall('w:comment', N)]
        relationships = []
        for name in z.namelist():
            if name.endswith('.rels'):
                for rel in xml(z, name):
                    if rel.get('TargetMode') == 'External':
                        relationships.append({'part': name, 'target': rel.get('Target'), 'type': rel.get('Type', '').rsplit('/', 1)[-1]})
        macros = [n for n in z.namelist() if n.lower().endswith('vbaproject.bin')]
        if macros:
            warnings.append('Macro project present; never execute it.')
        cover = '\n'.join(p['accepted'] for p in paragraphs if p['region'] != 'body')
        result.update({'template_labels': sorted(set(re.findall(r'CR-Form-v[\d.]+', cover))),
                       'cover_fields': cover_fields(paragraphs, tables), 'revisions': revisions,
                       'revision_counts_by_region': dict(Counter(r['region'] for r in revisions)), 'comments': comments,
                       'parts': parts, 'styles': styles, 'external_relationships': relationships})
        return result


def load_doc(path, profile):
    path = Path(path)
    return inspect(path, profile) if path.suffix.lower() == '.docx' else read_json(path)


def heading(p):
    return bool(re.search(r'heading|标题', p['style_name'], re.I))


def compare(cr, baseline):
    """Conservative candidates anchored by exact heading; never an automatic pass."""
    bp = baseline['paragraphs']
    by_text = {}
    for i, x in enumerate(bp):
        by_text.setdefault(x['accepted'], []).append(i)
    heads = [i for i, x in enumerate(bp) if heading(x)]
    results = []
    lo, hi, anchor, anchor_state = 0, len(bp), None, 'unanchored'
    for p in cr['paragraphs']:
        if p['region'] != 'body' or SEP.match(p['accepted']):
            continue
        old = p['original']
        if heading(p) and old.strip():
            key = re.match(r'^\s*([A-Z]?\d*(?:\.\d+)*[a-zA-Z]?)\s', old)
            cand = [i for i in heads if bp[i]['accepted'] == old or (key and key[1] and re.match(r'^\s*'+re.escape(key[1])+r'\s', bp[i]['accepted']))]
            if len(cand) == 1:
                lo = cand[0]
                hi = next((i for i in heads if i > lo), len(bp))
                anchor, anchor_state = bp[lo]['accepted'], 'unique-heading'
            else:
                lo, hi, anchor, anchor_state = 0, len(bp), old, 'ambiguous-or-missing-heading (%d)' % len(cand)
        if not old.strip():
            continue
        exact = [bp[i]['p'] for i in by_text.get(old, []) if lo <= i < hi]
        if exact:
            results.append({'cr_paragraph': p['p'], 'anchor': anchor, 'anchor_state': anchor_state,
                            'status': 'exact-text-candidate', 'baseline_paragraphs': exact})
            continue
        best = None
        if hi - lo <= 5000:
            for x in bp[lo:hi]:
                if not x['accepted'].strip():
                    continue
                sm = difflib.SequenceMatcher(None, old, x['accepted'], autojunk=False)
                if best and sm.real_quick_ratio() <= best[0]:
                    continue
                r = sm.ratio()
                if not best or r > best[0]:
                    best = (r, x)
        results.append({'cr_paragraph': p['p'], 'anchor': anchor, 'anchor_state': anchor_state,
                        'status': 'no-exact-text-match', 'original': old,
                        'nearest': {'score': round(best[0], 4), 'paragraph': best[1]['p'], 'text': best[1]['accepted']} if best else None})
    table_results = []
    for t in cr['tables']:
        if t['region'] != 'body' or not t['original_rows']:
            continue
        cands = [b for b in baseline['tables'] if b['accepted_rows'] and b['accepted_rows'][0] == t['original_rows'][0]]
        table_results.append({'cr_table': t['table'], 'status': 'unique-header-candidate' if len(cands) == 1 else 'ambiguous-or-missing-header (%d)' % len(cands),
                              'candidates': [{'baseline_table': b['table'], 'exact_rows': t['original_rows'] == b['accepted_rows'],
                                              'diff': [] if t['original_rows'] == b['accepted_rows'] else list(difflib.unified_diff(
                                                  json.dumps(b['accepted_rows'], ensure_ascii=False, indent=0).splitlines(),
                                                  json.dumps(t['original_rows'], ensure_ascii=False, indent=0).splitlines(),
                                                  fromfile='baseline', tofile='CR Original', lineterm=''))[:200]} for b in cands[:3]]})
    tsum = Counter('exact' if len(t['candidates']) == 1 and t['candidates'][0]['exact_rows'] else
                   'differs' if len(t['candidates']) == 1 else 'unmatched-or-ambiguous' for t in table_results)
    return {'cr_sha256': cr['sha256'], 'baseline_sha256': baseline['sha256'], 'baseline_path': baseline.get('path'),
            'summary': {'paragraphs': dict(Counter(r['status'] for r in results)), 'tables': dict(tsum)},
            'paragraphs': results, 'tables': table_results,
            'warning': 'Candidate comparison only. Verify clause/table correspondence, structural revisions, new material and intentionally omitted context.'}


# ------------------------------------------------------------------ automatic mechanical checks

def clause_no(text):
    m = re.match(r'^\s*(\d+(?:\.\d+)*[a-zA-Z]?)\s', text)
    return m.group(1) if m else None


def clause_key(c):
    return [int(x) if x.isdigit() else x for x in re.findall(r'\d+|[a-zA-Z]', c)]


def auto_checks(d):
    """Mechanical checks on an inspect(full) result -> ({rule_id: record}, {condition: applicable})."""
    f = d.get('cover_fields', {})
    res = {}

    def put(ids, status, note, evidence):
        for i in ids.split(','):
            r = {'status': status, 'note': note, 'evidence': evidence if isinstance(evidence, list) else [evidence]}
            if status == '待确认':
                r['next_step'] = PENDING_NEXT
            res[i] = r

    def fld(name):
        v = f.get(name) or ''
        return clean(v if isinstance(v, str) else ' '.join(v))

    known = d.get('first_change_paragraph') is not None
    spec, crn, rev, ver = fld('Spec'), fld('CR number'), fld('Rev'), fld('Current version')
    put('H004,H058', '通过' if re.fullmatch(r'\d{2}\.\d{3}', spec) else '问题',
        '规范号字段为 xx.xxx 且无 TS/TR 前缀' if re.fullmatch(r'\d{2}\.\d{3}', spec) else '规范号字段格式不符：须为 xx.xxx，无 TS/TR 前缀', '封面 Spec 字段：'+repr(spec))
    if re.fullmatch(r'\d{4}', crn):
        put('H006,H055,H056', '通过', 'CR 号为 4 位数字，无额外文字', '封面 CR 字段：'+repr(crn))
    elif re.fullmatch(r'[\s\-]*|x+|X+', crn):
        put('H006,H055,H056', '提交前补齐', 'CR 号尚未分配/填写（draftCR 或预约前占位）', '封面 CR 字段：'+repr(crn))
    else:
        put('H006,H055,H056', '问题', 'CR 号须为 4 位数字（补零），字段内不加 "CR" 等文字', '封面 CR 字段：'+repr(crn))
    put('H007,H059', '通过' if rev == '-' or re.fullmatch(r'[1-9]\d*', rev) else '问题',
        'Rev 字段：首版为 "-"，修订版为正整数' if rev == '-' or re.fullmatch(r'[1-9]\d*', rev) else 'Rev 字段须为 "-" 或正整数，不用 "0"', '封面 rev 字段：'+repr(rev))
    put('H005', '通过' if re.fullmatch(r'\d+\.\d+\.\d+', ver) else '问题',
        'Current version 格式为 x.y.z（是否为最新版本见 G15）' if re.fullmatch(r'\d+\.\d+\.\d+', ver) else 'Current version 缺失或格式不符', '封面 Current version：'+repr(ver))
    rel = fld('Release')
    put('H009,H062', '通过' if re.fullmatch(r'Rel-\d+', rel) else '问题', 'Release 为 Rel-XX 形式' if re.fullmatch(r'Rel-\d+', rel) else 'Release 须为 Rel-XX 形式', '封面 Release：'+repr(rel))
    cat = fld('Category')
    put('H010', '通过' if cat in list('FABCD') else '问题', 'Category 为 F/A/B/C/D 之一（是否恰当见 G07）' if cat in list('FABCD') else 'Category 须为 F/A/B/C/D 之一', '封面 Category：'+repr(cat))
    title = fld('Title')
    put('H011', '通过' if title else '问题', 'CR 标题已填写' if title else 'CR 标题为空', '封面 Title：'+repr(title))
    bad = re.findall(r'\bCR\b|\bT[SR]\s?\d{2}\.\d{3}|\b\d{2}\.\d{3}\b|\bRel-?\d+|\bRelease[\s-]?\d+|\bCat(?:egory)?\.?\s?[FABCD]\b', title)
    put('H064', '建议调整' if bad else '通过',
        ('标题含封面已有的冗余信息（'+'、'.join(bad)+'），handbook 要求不在标题中重复规范号、CR、Release、Category 等') if bad else '标题未含规范号/CR/Release/Category 等冗余信息',
        '封面 Title：'+repr(title))
    src = fld('Source to WG')
    put('H012', '通过' if src else '问题', 'Source to WG 已填写' if src else 'Source to WG 为空', '封面 Source to WG：'+repr(src))
    tsg = fld('Source to TSG')
    put('H013,H057', '通过' if tsg == 'R2' else '待确认', 'Source to TSG 为 R2' if tsg == 'R2' else 'Source to TSG 不是 R2；除非公司直接向 RAN 提交，应为 R2',
        '封面 Source to TSG：'+repr(tsg))
    head = ' | '.join(clean(x) for x in f.get('_header_lines', []))
    draft = re.findall(r'\bdraft\b|agenda\s*item|\bAI\s*[:#]?\s*\d', head+' | '+title+' | '+fld('Other comments'), re.I)
    put('H036', '问题' if draft else '通过', ('封面出现 Draft/议题号：'+'、'.join(draft)+'；handbook 要求不加') if draft else '封面未出现 Draft 或议题号',
        '文首：'+head[:200])
    cov = d.get('revision_counts_by_region', {}).get('cover', 0)
    put('H060', ('问题' if cov else '通过') if known else '待确认',
        (f'封面有 {cov} 处修订标记，须去除' if cov else '封面无修订标记') if known else '未找到 First change 分隔符，封面范围未知', 'revisions（region=cover）')
    com = d.get('comments', [])
    put('H035,H134', '问题' if com else '通过', f'残留 {len(com)} 条 Word 批注，须删除' if com else '无 Word 批注',
        [('批注 '+str(c['id'])+' '+str(c.get('author'))+'：'+c['text'][:80]) for c in com] or 'word/comments.xml 无批注')
    tdoc = f.get('_header_tdoc', '')
    line0 = clean((f.get('_header_lines') or [''])[0])
    if not tdoc:
        put('H003,H029,H030', '待确认', '文首第一行未识别到 R2-xxxxxxx 形式的 TDoc 号（可能为占位或其他 WG）', '文首第一行：'+repr(line0))
    else:
        put('H029', '通过' if line0.endswith(tdoc) else '问题', 'TDoc 号是顶行最后一段文字' if line0.endswith(tdoc) else 'TDoc 号后还有其他文字，须为顶行最后一段文字', '文首第一行：'+repr(line0))
        put('H030', '通过' if re.fullmatch(r'R2-\d{7}', tdoc) else '问题', 'TDoc 连字符前后无空格' if re.fullmatch(r'R2-\d{7}', tdoc) else 'TDoc 连字符前后有空格', '文首 TDoc：'+repr(tdoc))
    name = Path(d['path']).name
    tn = tdoc.replace(' ', '')
    if tn:
        ok = name.startswith(tn)
        put('H065', '通过' if ok else '问题', '文件名以 TDoc 号开头' if ok else '文件名未以文首 TDoc 号开头（或与文首不一致）', '文件名：'+name+'；文首 TDoc：'+tdoc)
    body_revs = [r for r in d.get('revisions', []) if r['region'] == ('body' if known else 'unknown')]
    nested = [r for r in d.get('revisions', []) if r['nested']]
    if nested:
        put('H032,H136', '问题', '存在嵌套修订（修订上的修订），须清除 changes-on-changes', [f"p{r['paragraph']} {r['type']} {r['text'][:60]!r}" for r in nested[:10]])
    else:
        put('H032,H136', '通过', '未发现嵌套修订（同一处先插后删的情况已由 XML 层排除）', 'revisions.nested 全为 false')
    authors = sorted({r.get('author', '') for r in body_revs})
    put('H138', '通过' if len(authors) <= 1 else '建议调整',
        ('正文修订作者：'+('、'.join(authors) or '无')) + ('' if len(authors) <= 1 else '；建议用 Word 比较功能合并为单一修订用户'), '正文 revisions.author')
    if not body_revs:
        put('H114,H129,H130', '问题' if known else '待确认',
            '正文没有任何修订标记，修改须以修订标记呈现' if known else '未识别到变更分隔符且全文未见修订标记，需在 Word 中确认',
            'revisions（region=body）为空' if known else 'revisions 为空；separators 未识别')
    marks = []
    for p in d['paragraphs']:
        if p['region'] != 'body':
            continue
        for r in p.get('direct_runs', []):
            pr = r['properties']
            col = (pr.get('color') or {}).get('val', 'auto')
            hl = (pr.get('highlight') or {}).get('val', 'none')
            shd = (pr.get('shd') or {}).get('fill', 'auto')
            u = (pr.get('u') or {}).get('val', 'none')
            if r['text'].strip() and (hl != 'none' or u != 'none' or col.lower() not in {'auto', '000000'} or shd.lower() not in {'auto', 'ffffff'}):
                marks.append(f"p{p['p']} {r['text'][:40]!r} " + json.dumps({k: pr[k] for k in ('highlight', 'u', 'color', 'shd') if k in pr}, ensure_ascii=False))
    put('H033,H137', '待确认' if marks else '通过', '正文有高亮/下划线/彩色字体/底纹，需判断是否用来标示修改（规范原有格式可接受）' if marks else '正文未见高亮、下划线、彩色字体或底纹',
        marks[:12] or '正文 direct_runs')
    num = [p['p'] for p in d['paragraphs'] if p['region'] == 'body' and p.get('pPr_xml') and '<w:numPr' in p['pPr_xml'] and p['accepted'].strip()]
    put('H173', '待确认' if num else '通过', '正文段落带自动编号属性，需在 Word 确认是否为自动列表' if num else '正文未见段落级自动编号',
        [f'p{x}' for x in num[:12]] or '正文 pPr/numPr')
    notes, pseudo = [], []
    for p in d['paragraphs']:
        if p['region'] != 'body':
            continue
        a = p['accepted']
        m = re.match(r'^(NOTE\s*\d*:)([ \t]*)', a)
        if m and m.group(2) != '\t':
            notes.append(f"p{p['p']} {a[:50]!r}")
        m = re.match(r'^(\d>)([ \t]*)', a)
        if m and m.group(2) != '\t':
            pseudo.append(f"p{p['p']} {a[:50]!r}")
    put('H172', '问题' if notes else '通过', '"NOTE:" 后须为单个 tab' if notes else '"NOTE:" 后均为单个 tab（或无 NOTE）', notes[:12] or '正文 NOTE 段落')
    put('H171', '问题' if pseudo else '通过', '伪代码 "n>" 后须为单个 tab' if pseudo else '伪代码 "n>" 后均为单个 tab（或无伪代码）', pseudo[:12] or '正文 n> 段落')
    heads = [(p['p'], clause_no(p['accepted'])) for p in d['paragraphs'] if p['region'] == 'body' and heading(p) and clause_no(p['accepted'])]
    keys = [clause_key(c) for _, c in heads]
    put('H037,H135,H175', '通过' if keys == sorted(keys) else '问题', '正文条款按数字顺序排列' if keys == sorted(keys) else '正文条款未按数字顺序排列',
        '正文标题顺序：'+', '.join(c for _, c in heads[:40]))
    changed = set()
    for r in body_revs:
        prev = [c for n, c in heads if r['paragraph'] and n <= r['paragraph']]
        if prev:
            changed.add(prev[-1])
    listed = set(re.findall(r'\b\d+(?:\.\d+)+[a-zA-Z]?\b|\b\d+\b', fld('Clauses affected')))
    cover_of = lambda x: any(x == c or x.startswith(c+'.') for c in listed)
    missing = sorted(c for c in changed if not cover_of(c))
    extra = sorted(c for c in listed if not any(x == c or x.startswith(c+'.') for x in changed)) if changed else []
    if changed and not missing and not extra:
        put('H014', '通过', f'Clauses affected 与修订所在条款一致：{sorted(changed)}', '封面 Clauses affected：'+fld('Clauses affected'))
    else:
        put('H014', '待确认', f'Clauses affected={sorted(listed)}；修订所在条款={sorted(changed)}；未列出={missing}；列出但未见修订={extra}（表格/ASN.1/新增条款可能导致误差）',
            '封面 Clauses affected；revisions 最近标题')
    body = '\n'.join(p['accepted'] for p in d['paragraphs'] if p['region'] == 'body')
    alltext = body + '\n' + '\n'.join(str(v) for v in f.values())
    conditions = {
        'asn1': bool(re.search(r'ASN1START|::=\s*(SEQUENCE|CHOICE|ENUMERATED|INTEGER|BIT STRING|OCTET STRING)', body)),
        'tei': bool(re.match(r'TEI\d', fld('Work item code'))) or bool(re.search(r'\[[^\]]+\]\s*$', title)),
        'iab_aiot': bool(re.search(r'IAB-MT|NCR-MT|\bA-IoT\b|ambient IoT', alltext, re.I)),
        'magic_sentence': bool(re.search(r'will not cause compatibility issues', alltext, re.I)) or cat == 'F',
    }
    return res, conditions


# ------------------------------------------------------------------ grouped review

def groups_path(rules_path):
    return Path(rules_path).with_name('check-groups.json')


def verify_groups(catalog, groups):
    ids = [r['id'] for r in catalog['rules']]
    gids = [g['id'] for g in groups['groups']]
    if len(ids) != len(set(ids)) or len(gids) != len(set(gids)):
        raise SystemExit('Duplicate rule or check-group ID.')
    if groups.get('catalog_handbook') and groups['catalog_handbook'] != catalog.get('handbook'):
        raise SystemExit('Rule catalog and check groups declare different handbook versions.')
    mapped = groups['reference']['rules'] + [i for g in groups['groups'] for i in g['rules']]
    dup = [k for k, v in Counter(mapped).items() if v > 1]
    if dup or set(mapped) != set(ids):
        raise SystemExit(f'check-groups.json must map every catalog rule exactly once: dup={dup} '
                         f'missing={sorted(set(ids)-set(mapped))} extra={sorted(set(mapped)-set(ids))}')


COND_NA = {'asn1': '正文未发现 ASN.1', 'tei': 'WI 不是 TEIx 且标题无 [标识]', 'iab_aiot': '未涉及 IAB-MT/NCR-MT/A-IoT',
           'magic_sentence': '非 Cat F 且封面未使用 magic sentence'}


def initialize(inputs, catalog, groups, evidences=None, prepared_checks=None):
    verify_groups(catalog, groups)
    documents, findings = [], []
    for n, path in enumerate(inputs, 1):
        path = Path(path).resolve()
        did = 'D%03d' % n
        auto, cond = {}, {}
        ev = evidences[n-1] if evidences and n <= len(evidences) else None
        if ev:
            if ev.get('sha256') != sha(path):
                raise SystemExit(f'{path.name}: evidence JSON does not belong to this file')
            if ev.get('profile') != 'full' or 'cover_fields' not in ev:
                raise SystemExit(f'{path.name}: evidence must come from inspect --profile full of this script version')
            auto, cond = prepared_checks[n - 1] if prepared_checks is not None else auto_checks(ev)
        dedup = {}
        for rid, a in auto.items():
            if a['status'] in ACTIONABLE:
                if a['note'] not in dedup:
                    fid = 'A%03d' % (len(findings)+1)
                    dedup[a['note']] = fid
                    findings.append({'id': fid, 'kind': {'问题': '确定问题', '建议调整': '建议调整', '提交前补齐': '提交前补齐'}[a['status']],
                                     'auto': True, 'title': a['note'], 'document_ids': [did],
                                     'location': '；'.join(a['evidence'])[:300], 'evidence': a['evidence'],
                                     'basis': [], 'recommendation': '按 handbook 依据手动修改；自动检查生成，审查者须核实，误报时删除本问题并以 rule_overrides 记录。'})
                fid = dedup[a['note']]
                a['finding_ids'] = [fid]
                fb = next(x for x in findings if x['id'] == fid)
                fb['basis'].append('R2 Handbook '+rid)
        for fb in findings:
            if isinstance(fb['basis'], list):
                fb['basis'] = '、'.join(fb['basis'])
        gl = []
        for g in groups['groups']:
            item = {'group': g['id'], 'status': '未检查', 'note': '', 'evidence': [], 'finding_ids': []}
            ar = [auto[r] for r in g['rules'] if r in auto]
            if auto and len(ar) == len(g['rules']):
                bad = [a for a in ar if a['status'] != '通过']
                if not bad:
                    item.update(status='通过', note='自动检查全部通过（明细见附录矩阵）。', evidence=['自动检查：'+'、'.join(g['rules'])])
                elif all(a['status'] in ACTIONABLE for a in bad):
                    st = '问题' if any(a['status'] == '问题' for a in bad) else bad[0]['status']
                    item.update(status=st, note='自动检查发现问题，见关联问题；其余子项通过。', evidence=['自动检查：'+'、'.join(g['rules'])],
                                finding_ids=sorted({x for a in bad for x in a['finding_ids']}))
            c = g.get('condition')
            if c in cond and not cond[c]:
                item.update(status='不适用', note='自动判定：'+COND_NA[c]+'。如判断有误请改写本组。', evidence=['条件检测：'+c+'=false'])
            gl.append(item)
        documents.append({'id': did, 'path': str(path), 'name': path.name, 'sha256': sha(path),
                          'groups': gl, 'auto_checks': auto, 'rule_overrides': {}})
    return {'schema_version': SCHEMA, 'title': 'CR 审查报告', 'summary': '', 'scope': catalog['scope'],
            'catalog_sha256': chash(catalog), 'groups_sha256': chash(groups), 'handbook': catalog['handbook'],
            'checked_at': datetime.now(timezone.utc).isoformat(), 'sources': [], 'documents': documents, 'findings': findings}


def check_record(key, c, findings, did, errors):
    if c.get('status') not in STATES:
        errors.append(key+': unreviewed/invalid status ('+str(c.get('status'))+')')
        return
    if not str(c.get('note', '')).strip():
        errors.append(key+': note required')
    if c['status'] in {'通过'} | ACTIONABLE and not c.get('evidence'):
        errors.append(key+': evidence required')
    if c['status'] == '待确认' and not str(c.get('next_step', '')).strip():
        errors.append(key+': 待确认 requires next_step')
    if c['status'] in ACTIONABLE and not c.get('finding_ids'):
        errors.append(key+': actionable result requires finding_ids')
    for fid in c.get('finding_ids', []):
        if fid not in findings or did not in findings[fid].get('document_ids', []):
            errors.append(key+': invalid finding reference '+fid)


def validate(review, catalog, groups):
    if review.get('schema_version') != SCHEMA:
        return ['review.json schema_version must be %d; regenerate with prepare/init.' % SCHEMA]
    errors = []
    if review.get('catalog_sha256') != chash(catalog) or review.get('groups_sha256') != chash(groups):
        errors.append('Rule catalog or check groups differ from initialization; regenerate.')
    if not str(review.get('summary', '')).strip():
        errors.append('Missing summary.')
    if not review.get('documents'):
        errors.append('No documents.')
    docids = [d['id'] for d in review.get('documents', [])]
    if len(docids) != len(set(docids)):
        errors.append('Duplicate document IDs.')
    findings = {f['id']: f for f in review.get('findings', [])}
    if len(findings) != len(review.get('findings', [])):
        errors.append('Duplicate finding IDs.')
    used = set()
    for f in review.get('findings', []):
        for k in ['title', 'location', 'evidence', 'basis', 'recommendation', 'document_ids', 'kind']:
            if not f.get(k):
                errors.append(f"{f.get('id')}: missing {k}")
        if f.get('kind') not in SEVERITY:
            errors.append(f"{f.get('id')}: kind must be one of {SEVERITY}")
        if not set(f.get('document_ids', [])).issubset(set(docids)):
            errors.append(f"{f.get('id')}: unknown document")
    gids = [g['id'] for g in groups['groups']]
    rule_ids = {r['id'] for r in catalog['rules']}
    for d in review.get('documents', []):
        got = [g.get('group') for g in d.get('groups', [])]
        if sorted(got) != sorted(gids):
            errors.append(d['id']+': missing/extra/duplicate group records')
        if not Path(d['path']).is_file() or sha(d['path']) != d['sha256']:
            errors.append(d['id']+': original file missing or changed')
        for g in d.get('groups', []):
            check_record(d['id']+'/'+str(g.get('group')), g, findings, d['id'], errors)
            used |= {(x, d['id']) for x in g.get('finding_ids', [])}
        for rid, c in d.get('rule_overrides', {}).items():
            if rid not in rule_ids:
                errors.append(d['id']+'/'+rid+': unknown rule override')
            check_record(d['id']+'/override/'+rid, c, findings, d['id'], errors)
            used |= {(x, d['id']) for x in c.get('finding_ids', [])}
        for rid, c in d.get('auto_checks', {}).items():
            if rid not in d.get('rule_overrides', {}):
                check_record(d['id']+'/auto/'+rid, c, findings, d['id'], errors)
                used |= {(x, d['id']) for x in c.get('finding_ids', [])}
    for f in review.get('findings', []):
        for did in f.get('document_ids', []):
            if (f['id'], did) not in used:
                errors.append(f"{f['id']}: not referenced by any group/rule record of {did}")
    return errors


def rule_matrix(d, groups):
    """Expand to every catalog rule. Priority: manual override > definite auto result > group decision."""
    gs = {g['group']: g for g in d['groups']}
    rows = []
    for rid in groups['reference']['rules']:
        rows.append((rid, '参考', '说明', groups['reference']['note'], [], []))
    for g in groups['groups']:
        gd = gs[g['id']]
        for rid in g['rules']:
            a = d.get('auto_checks', {}).get(rid)
            if rid in d.get('rule_overrides', {}):
                c, note = d['rule_overrides'][rid], '[人工] '+d['rule_overrides'][rid]['note']
            elif a and a['status'] != '待确认' and gd['status'] != '不适用':
                c, note = a, '[自动] '+a['note']
            else:
                c, note = gd, '[组 '+g['id']+'] '+gd['note'] + (('；自动提示：'+a['note']) if a else '')
            rows.append((rid, g['id'], c['status'], note, c.get('evidence', []), c.get('finding_ids', [])))
    return rows


COLOR = {'通过': '#2e7d32', '问题': '#c62828', '确定问题': '#c62828', '建议调整': '#e65100', '模板建议': '#e65100',
         '提交前补齐': '#ad1457', '待确认': '#6a1b9a', '技术疑点': '#6a1b9a', '不适用': '#78909c', '说明': '#78909c'}


def render(review, catalog, groups):
    esc = lambda x: html.escape(str(x), quote=True)

    def fmt(x):
        if isinstance(x, list):
            return '<br>'.join(fmt(v) for v in x) or '无'
        if isinstance(x, dict):
            labels = {'title': '资料', 'version': '版本', 'retrieved_at': '核验时间', 'path': '文件', 'url': '网址', 'sha256': 'SHA-256', 'id': '编号', 'use': '用途'}
            return '；'.join(esc(labels.get(k, k))+'：'+fmt(v) for k, v in x.items())
        return esc(x)
    badge = lambda s: '<span class="b" style="background:'+COLOR.get(s, '#555')+'">'+esc(s)+'</span>'
    rules = {r['id']: r for r in catalog['rules']}
    gmeta = {g['id']: g for g in groups['groups']}
    docs = {d['id']: d for d in review['documents']}
    css = ('*{box-sizing:border-box}body{font:15px/1.65 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;background:#f4f6f9;color:#1f3344;overflow-wrap:anywhere}'
           'main{max-width:1100px;padding:24px 18px;margin:auto}section,article{background:#fff;padding:14px 16px;border:1px solid #dde4ec;border-radius:8px;margin:10px 0}'
           'h1{font-size:24px;margin:0 0 4px}h2{font-size:19px;margin:24px 0 6px;border-left:4px solid #1764a0;padding-left:8px}h3{font-size:16px;margin:6px 0}'
           'small,.m{color:#5f7385}.b{display:inline-block;color:#fff;border-radius:4px;padding:0 7px;font-size:12px;line-height:20px;white-space:nowrap}'
           'table{border-collapse:collapse;width:100%;font-size:14px}td,th{border-bottom:1px solid #e6ecf2;padding:6px;text-align:left;vertical-align:top}th{background:#f7f9fb}'
           'summary{cursor:pointer;color:#1764a0}pre{white-space:pre-wrap;font:13px/1.5 Consolas,monospace;background:#f6f8fa;padding:8px;margin:4px 0}'
           'article dl{display:grid;grid-template-columns:5.5em 1fr;gap:2px 10px;margin:6px 0}article dt{color:#5f7385}article dd{margin:0}'
           '.cards{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}.card{flex:1;min-width:96px;background:#fff;border:1px solid #dde4ec;border-radius:8px;padding:8px;text-align:center;font-size:13px}'
           '.card b{display:block;font-size:22px}@media(max-width:640px){main{padding:12px 8px}article dl{grid-template-columns:1fr}td,th{padding:4px}}')
    out = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>',
           esc(review['title']), '</title><style>', css, '</style><main><h1>', esc(review['title']), '</h1><div class="m">',
           esc(review['handbook']), ' · 生成于 ', esc(review['checked_at'][:19].replace('T', ' ')), ' UTC</div>',
           '<section><b>结论</b><div>', esc(review['summary']).replace('\n', '<br>'), '</div></section>']
    fs = sorted(review['findings'], key=lambda f: (SEVERITY.index(f['kind']) if f['kind'] in SEVERITY else 99, f['id']))
    kinds = Counter(f['kind'] for f in fs)
    pend = [(d, g) for d in review['documents'] for g in d['groups'] if g['status'] == '待确认']
    out.append('<div class="cards">'+''.join('<div class="card"><b style="color:'+COLOR[k]+'">'+str(kinds.get(k, 0))+'</b>'+esc(k)+'</div>' for k in SEVERITY)
               + '<div class="card"><b style="color:#6a1b9a">'+str(len(pend))+'</b>待确认项</div></div>')
    out.append('<h2>文稿</h2><section><table><tr><th>ID</th><th>文稿</th><th>检查组结果（共 '+str(len(groups['groups']))+' 组）</th></tr>')
    for d in review['documents']:
        cnt = Counter(g['status'] for g in d['groups'])
        out.append('<tr><td>'+esc(d['id'])+'</td><td>'+esc(d['name'])+'<br><small>SHA-256 '+esc(d['sha256'][:16])+'…</small></td><td>'
                   + ' '.join(badge(k)+' '+str(v) for k, v in cnt.most_common())+'</td></tr>')
    out.append('</table></section><h2>问题与修改建议（按严重程度）</h2>')
    if not fs:
        out.append('<section>未发现需要修改的问题。</section>')
    for f in fs:
        names = '、'.join(docs[x]['name'] if len(docs) > 1 else x for x in f['document_ids'])
        out.append('<article id="'+esc(f['id'])+'">'+badge(f['kind'])+' <small>'+esc(f['id'])+(' · 自动检查' if f.get('auto') else '')+'</small><h3>'
                   + esc(f['title'])+'</h3><dl><dt>文稿</dt><dd>'+esc(names)+'</dd>')
        for label, key in [('位置', 'location'), ('证据', 'evidence'), ('依据', 'basis'), ('建议', 'recommendation')]:
            out.append('<dt>'+label+'</dt><dd>'+fmt(f[key])+'</dd>')
        out.append('</dl></article>')
    if pend:
        out.append('<h2>待确认事项</h2><section><table><tr><th>文稿</th><th>检查组</th><th>现状</th><th>需要的证据 / 下一步</th></tr>')
        for d, g in pend:
            out.append('<tr><td>'+esc(d['id'])+'</td><td>'+esc(g['group']+' '+gmeta[g['group']]['title'])+'</td><td>'+esc(g['note'])+'</td><td>'+esc(g.get('next_step', ''))+'</td></tr>')
        out.append('</table></section>')
    out.append('<h2>检查组结果</h2>')
    for d in review['documents']:
        out.append('<section><b>'+esc(d['id']+' · '+d['name'])+'</b><table><tr><th style="width:26%">检查组</th><th style="width:10%">结果</th><th>说明与证据</th></tr>')
        for g in d['groups']:
            m = gmeta[g['group']]
            links = ' '.join('<a href="#'+esc(x)+'">'+esc(x)+'</a>' for x in g.get('finding_ids', []))
            ev = g.get('evidence') or []
            out.append('<tr><td>'+esc(g['group']+' '+m['title'])+'</td><td>'+badge(g['status'])+'</td><td>'+esc(g['note'])+(' '+links if links else '')
                       + ('<br><small>'+fmt(ev)+'</small>' if ev else '')+'</td></tr>')
        out.append('</table></section>')
    out.append('<h2>附录</h2><details><summary>审查依据与来源</summary><section>'+(fmt(review['sources']) if review['sources'] else '未记录')+'</section></details>')
    for d in review['documents']:
        rows = rule_matrix(d, groups)
        cnt = Counter(r[2] for r in rows)
        out.append('<details><summary>'+esc(d['id'])+' 完整规则覆盖矩阵：'+str(len(rows))+' 个 handbook/补充原文块（'
                   + esc('，'.join(f'{k} {v}' for k, v in cnt.most_common()))+'）</summary><section><table><tr><th style="width:24%">原文块</th><th>组</th><th>结果</th><th>判断依据</th></tr>')
        for rid, gid, st, note, ev, fids in rows:
            r = rules[rid]
            out.append('<tr><td><details><summary>'+esc(rid+' '+r['section'])+'</summary><pre>'+esc(r['text'][:1200])+'</pre></details></td><td>'+esc(gid)+'</td><td>'
                       + badge(st)+'</td><td>'+esc(note)+''.join(' <a href="#'+esc(x)+'">'+esc(x)+'</a>' for x in fids)+'</td></tr>')
        out.append('</table></section></details>')
    out.append('<p><small>说明：参考性原文块（引导语、图示、界面操作步骤、背景）不构成独立要求；矩阵行数不等于问题数。自动检查只判定机械格式项，技术与流程结论由审查者依据证据给出；“通过”仅限本次可获得证据的范围。</small></p></main></html>')
    return ''.join(out)


# ------------------------------------------------------------------ reviewer digest

def mark_diff(o, a):
    parts = []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, o, a, autojunk=False).get_opcodes():
        if op == 'equal':
            parts.append(o[a1:a2])
        else:
            if a2 > a1:
                parts.append('[-'+o[a1:a2]+'-]')
            if b2 > b1:
                parts.append('[+'+a[b1:b2]+'+]')
    return ''.join(parts)


def digest(cr, auto, cond, comparison=None):
    f = cr.get('cover_fields', {})
    L = ['# 证据摘要：'+Path(cr['path']).name, '', '- SHA-256: '+cr['sha256'], '- 模板标签: '+(', '.join(cr.get('template_labels', [])) or '未识别'),
         '- First change 段落: '+str(cr['first_change_paragraph'])+'；分隔符: '+'; '.join(f'p{n} {s.strip()}' for n, s in cr['separators']),
         '', '## 文首', *['    '+repr(x) for x in f.get('_header_lines', [])], '', '## 封面字段']
    for k, v in f.items():
        if not k.startswith('_'):
            v = '; '.join(v) if isinstance(v, list) else v
            L.append('- **'+k+'**: '+str(v).replace('\n', '\n    '))
    revp = {r['paragraph'] for r in cr['revisions'] if r['region'] == 'body'}
    L += ['', '## 正文（Accepted 视图；修订段落标 [-删除-][+插入+]）']
    for p in cr['paragraphs']:
        if p['region'] != 'body' or not (p['accepted'].strip() or p['original'].strip()):
            continue
        if p['p'] in revp or p['original'] != p['accepted']:
            L.append(f"- p{p['p']} `{p['style_name']}` **修订** {mark_diff(p['original'], p['accepted'])!r}")
        else:
            L.append(f"- p{p['p']} `{p['style_name']}` {p['accepted']!r}")
    L += ['', '## 修订清单'] + [f"- {r['type']} p{r['paragraph']} {r['region']} {r.get('author', '')} {r.get('date', '')} {r['text'][:120]!r}" for r in cr['revisions']]
    L += ['', '## 批注 / 外链 / 解析警告'] + ['- 批注：'+c['text'][:200] for c in cr['comments']] \
        + ['- 外链('+r['type']+')：'+r['target'] for r in cr['external_relationships']] + ['- 警告：'+w for w in cr['warnings']]
    L += ['', '## 自动检查（机械项）']
    for rid, a in sorted(auto.items()):
        L.append(f"- {rid} **{a['status']}** {a['note']} | {'; '.join(a['evidence'])[:220]}")
    L.append('- 条件适用性：'+json.dumps(cond, ensure_ascii=False))
    if comparison:
        L += ['', '## 基线比对', '- 基线: '+str(comparison.get('baseline_path')), '- 汇总: '+json.dumps(comparison['summary'], ensure_ascii=False)]
        for r in comparison['paragraphs']:
            if r['status'] != 'exact-text-candidate':
                n = r.get('nearest') or {}
                L.append(f"- p{r['cr_paragraph']} 无完全匹配（{r['anchor_state']}: {str(r['anchor'])[:60]!r}）\n    CR Original: {r['original'][:400]!r}\n"
                         f"    基线最近({n.get('score')}) p{n.get('paragraph')}: {str(n.get('text'))[:400]!r}\n    差异: {mark_diff(str(n.get('text') or ''), r['original'])[:600]!r}")
        for t in comparison['tables']:
            if not t['candidates']:
                L.append(f"- 表 {t['cr_table']}：基线中无同表头（{t['status']}），须人工定位")
            for c in t['candidates']:
                if not c['exact_rows']:
                    L.append(f"- 表 {t['cr_table']} 与基线表 {c['baseline_table']} 不一致：\n```\n"+'\n'.join(c['diff'][:80])+'\n```')
    else:
        L += ['', '## 基线比对', '- 未提供基线：G15 须记待确认或补充基线后重跑 prepare。']
    return '\n'.join(L)+'\n'


def checklist(catalog, groups):
    rules = {r['id']: r for r in catalog['rules']}
    L = ['# 检查组清单（'+catalog['handbook']+'）', '', '只需处置每个检查组；已由自动检查判定的组在 review.json 中已预填。参考性原文块（'
         + str(len(groups['reference']['rules']))+' 个）无需处置。', '']
    for g in groups['groups']:
        L.append('## '+g['id']+' '+g['title'] + (('（条件：'+g['condition_text']+'）') if g.get('condition') else ''))
        L.append('要点：'+g['guide'])
        for rid in g['rules']:
            excerpt = re.sub(r'\s+', ' ', rules[rid]['text'])[:260]
            L.append(f"- {rid} [{rules[rid]['kind']}] {excerpt}")
        L.append('')
    return '\n'.join(L)


def prepare(pairs, outdir, rules_path):
    t0 = time.time()
    outdir = Path(outdir).resolve()
    ev = outdir/'evidence'
    if outdir.exists() and (not outdir.is_dir() or any(outdir.iterdir())):
        raise SystemExit('prepare requires a fresh or empty output directory.')
    catalog, groups = read_json(rules_path), read_json(groups_path(rules_path))
    verify_groups(catalog, groups)
    crs, evidences, baselines, prepared_checks = [], [], {}, []
    for i, pair in enumerate(pairs, 1):
        crp = Path(pair[0]).resolve()
        if crp.suffix.lower() != '.docx':
            raise SystemExit(f'{crp.name}: only .docx CRs are supported; convert a copy and record the conversion.')
        cr = inspect(crp)
        write_json(ev/f'cr{i}.json', cr, indent=None)
        comparison = None
        if len(pair) > 1:
            bpath = str(Path(pair[1]).resolve())
            if bpath not in baselines:
                tb = time.time()
                baselines[bpath] = load_doc(bpath, 'baseline')
                print(f'baseline {Path(bpath).name}: {len(baselines[bpath]["paragraphs"])} paragraphs in {time.time()-tb:.1f}s')
            comparison = compare(cr, baselines[bpath])
            write_json(ev/f'cr{i}-baseline-comparison.json', comparison)
        auto, cond = auto_checks(cr)
        prepared_checks.append((auto, cond))
        write_text(ev/f'cr{i}-digest.md', digest(cr, auto, cond, comparison))
        crs.append(crp)
        evidences.append(cr)
        print(f'[cr{i}] {crp.name}\n  digest: {ev/f"cr{i}-digest.md"}\n  baseline: '
              + (json.dumps(comparison['summary'], ensure_ascii=False) if comparison else 'not provided'))
    write_text(ev/'checklist.md', checklist(catalog, groups))
    review = initialize(crs, catalog, groups, evidences, prepared_checks)
    write_json(outdir/'review.json', review)
    for d in review['documents']:
        todo = [g['group'] for g in d['groups'] if g['status'] == '未检查']
        print(f"{d['id']}: {len(todo)} group(s) to review: {', '.join(todo)}")
    print(f'auto findings: {len(review["findings"])}; review: {outdir/"review.json"}; checklist: {ev/"checklist.md"}; {time.time()-t0:.1f}s')


def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding='utf-8')
        except Exception:
            pass
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    rd = str(ROOT/'references/rules.json')
    p = sub.add_parser('prepare', help='inspect + compare + auto checks + digest + review skeleton in one run')
    p.add_argument('--pair', action='append', nargs='+', required=True, metavar='PATH', help='CR.docx [baseline.docx|baseline.json]; repeat per CR')
    p.add_argument('--out-dir', required=True); p.add_argument('--rules', default=rd)
    p = sub.add_parser('inspect'); p.add_argument('docx'); p.add_argument('--out', required=True)
    p.add_argument('--profile', choices=['full', 'baseline'], default='full')
    p = sub.add_parser('compare'); p.add_argument('--cr', required=True, help='CR .docx or inspect JSON')
    p.add_argument('--baseline', required=True, help='baseline .docx or inspect JSON'); p.add_argument('--out', required=True)
    p = sub.add_parser('init'); p.add_argument('inputs', nargs='+'); p.add_argument('--out', required=True)
    p.add_argument('--evidence', nargs='*', default=[], help='full inspect JSON per input in the same order; enables auto checks')
    p.add_argument('--rules', default=rd)
    p = sub.add_parser('report'); p.add_argument('review'); p.add_argument('--out', required=True); p.add_argument('--rules')
    args = parser.parse_args()
    if args.command == 'prepare':
        if any(len(x) > 2 for x in args.pair):
            parser.error('--pair takes a CR and an optional baseline only')
        prepare(args.pair, args.out_dir, args.rules)
        return
    dest = Path(args.out).resolve()
    protected = {'inspect': lambda: [args.docx], 'compare': lambda: [args.cr, args.baseline],
                 'init': lambda: args.inputs + args.evidence + [args.rules], 'report': lambda: [args.review, args.rules or rd,
                 groups_path(args.rules or rd), ROOT/'references/rules-v1.json']}[args.command]()
    if dest in {Path(x).resolve() for x in protected}:
        parser.error('Output must not overwrite an input or rule catalog.')
    if dest.suffix.lower() != ('.html' if args.command == 'report' else '.json'):
        parser.error('Wrong output extension.')
    if args.command == 'inspect':
        write_json(dest, inspect(args.docx, args.profile), indent=None)
    elif args.command == 'compare':
        result = compare(load_doc(args.cr, 'full'), load_doc(args.baseline, 'baseline'))
        write_json(dest, result)
        print('summary', json.dumps(result['summary'], ensure_ascii=False))
    elif args.command == 'init':
        write_json(dest, initialize(args.inputs, read_json(args.rules), read_json(groups_path(args.rules)), [read_json(e) for e in args.evidence]))
    else:
        review = read_json(args.review)
        if dest in {Path(d['path']).resolve() for d in review.get('documents', [])}:
            parser.error('Output must not overwrite an original document.')
        if review.get('schema_version') == 1:
            import legacy_report

            catalog = read_json(args.rules or ROOT/'references/rules-v1.json')
            errors = legacy_report.validate(review, catalog)
            if not errors:
                write_text(dest, legacy_report.render(review))
        else:
            rules_path = args.rules or rd
            catalog, groups = read_json(rules_path), read_json(groups_path(rules_path))
            errors = validate(review, catalog, groups)
            if not errors:
                write_text(dest, render(review, catalog, groups))
        if errors:
            raise SystemExit('Report rejected:\n'+'\n'.join(errors[:40])+f'\nTotal errors: {len(errors)}')
    print(dest)


if __name__ == '__main__':
    main()
