"""Validate and reproduce the installed predecessor's v1 HTML reports."""
from collections import Counter
import hashlib
import html
import json
from pathlib import Path
import re

STATES = {'通过', '问题', '建议调整', '待确认', '不适用', '说明', '提交前补齐'}
REQUIRED_CHANGES = {'问题', '提交前补齐'}
TDOC_NUMBER = re.compile(r'\bR2-\d{7}(?!\d)', re.I)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate(review, catalog):
    errors = []
    if review.get('catalog_sha256') != hashlib.sha256(json.dumps(catalog, sort_keys=True, ensure_ascii=False).encode()).hexdigest():
        errors.append('Rule catalog differs from review initialization; regenerate/map checks explicitly.')
    if not review.get('summary', '').strip():
        errors.append('Missing summary.')
    expected = {r['id'] for r in catalog['rules']}
    if not review.get('documents'):
        errors.append('No documents.')
    docids = [d['id'] for d in review['documents']]
    if len(docids) != len(set(docids)):
        errors.append('Duplicate document IDs.')
    findings = {f['id']: f for f in review['findings']}
    if len(findings) != len(review['findings']):
        errors.append('Duplicate finding IDs.')
    for f in review['findings']:
        for k in ['title', 'location', 'evidence', 'basis', 'recommendation', 'document_ids', 'kind']:
            if not f.get(k):
                errors.append(f"{f['id']}: missing {k}")
        excerpts = f.get('excerpts', [])
        if not isinstance(excerpts, list) or any(
            not isinstance(excerpt, dict)
            or any(not isinstance(excerpt.get(field), str) or not excerpt[field].strip()
                   for field in ('label', 'text'))
            for excerpt in excerpts
        ):
            errors.append(f"{f['id']}: excerpts must have nonempty label and text")
        if not set(f.get('document_ids', [])).issubset(set(docids)):
            errors.append(f"{f['id']}: unknown document")
    for d in review['documents']:
        checks = d.get('checks', [])
        ids = [c['rule_id'] for c in checks]
        if len(ids) != len(set(ids)) or set(ids) != expected:
            errors.append(d['id']+': missing/extra/duplicate rule records')
        if not Path(d['path']).is_file() or sha(d['path']) != d['sha256']:
            errors.append(d['id']+': original file missing or changed')
        for c in checks:
            key = d['id']+'/'+c['rule_id']
            if c.get('status') not in STATES:
                errors.append(key+': unreviewed/invalid status')
            if not c.get('note', '').strip():
                errors.append(key+': explanation required (including NA/pending)')
            if c.get('status') in {'通过', '问题', '建议调整', '提交前补齐'} and not c.get('evidence'):
                errors.append(key+': evidence required')
            if c.get('status') == '待确认' and not c.get('next_step', '').strip():
                errors.append(key+': pending requires missing evidence/next step')
            if c.get('status') in {'问题', '建议调整', '提交前补齐'} and not c.get('finding_ids'):
                errors.append(key+': actionable result requires a deduplicated finding')
            for fid in c.get('finding_ids', []):
                if fid not in findings or d['id'] not in findings[fid].get('document_ids', []):
                    errors.append(key+': invalid finding reference '+fid)
    return errors


def render(review):
    """Render only corrections that are required for each document."""
    def text(value):
        if isinstance(value, list):
            return '<br>'.join(text(item) for item in value)
        return html.escape(str(value), quote=True).replace('\n', '<br>')

    documents = review['documents']
    numbers = {
        doc['id']: match.group().upper()
        for doc in documents
        if (match := TDOC_NUMBER.search(doc['name']))
    }
    number_counts = Counter(numbers.values())
    name_counts = Counter(doc['name'] for doc in documents)
    groups = []
    for doc in documents:
        required = {
            finding_id
            for check in doc['checks'] if check['status'] in REQUIRED_CHANGES
            for finding_id in check.get('finding_ids', [])
        }
        changes = [finding for finding in review['findings'] if finding['id'] in required]
        if not changes:
            continue
        number = numbers.get(doc['id'])
        label = number if number_counts[number] == 1 else doc['name']
        if label == doc['name'] and name_counts[label] > 1:
            label = doc['path']
        groups.append((label, changes))

    css = '''
      body { font: 16px/1.65 -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif;
             color: #21384a; margin: auto; max-width: 850px; padding: 24px; overflow-wrap: anywhere; }
      h1 { font-size: 27px; margin: 0 0 20px; }
      h2 { font-size: 19px; margin: 24px 0 8px; }
      ol { margin: 0; padding-left: 1.5em; }
      li { padding: 11px 0; border-bottom: 1px solid #e0e7ed; }
      dl { display: grid; grid-template-columns: max-content minmax(0, 1fr);
           gap: 3px 14px; margin: 0; }
      dt { font-weight: 650; }
      dd { margin: 0; }
      .excerpts { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr));
                  gap: 8px; margin: 7px 0; }
      .excerpt { margin: 0; padding: 8px 10px; background: #f2f5f8; border-left: 2px solid #9aafc1; }
      .excerpt figcaption { color: #405970; font-size: 13px; font-weight: 650; }
      .excerpt blockquote { margin: 2px 0 0; white-space: pre-wrap; font-size: 0.95em; }
      @media (max-width: 600px) { body { padding: 16px; } dl { column-gap: 8px; } }
    '''
    title = text(review['title'])
    out = [
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<title>{title}</title><style>{css}</style></head><body><main><h1>{title}</h1>',
    ]
    for label, changes in groups:
        out.append(f'<section><h2>{text(label)}</h2><ol>')
        for change in changes:
            out.append('<li><dl>')
            for field_label, key in (
                ('位置', 'location'), ('问题', 'evidence'),
                ('依据', 'basis'), ('改法', 'recommendation'),
            ):
                out.append(f'<dt>{field_label}</dt><dd>{text(change[key])}')
                if key == 'evidence' and change.get('excerpts'):
                    out.append('<div class="excerpts">')
                    for excerpt in change['excerpts']:
                        out.append(f'<figure class="excerpt"><figcaption>{text(excerpt["label"])}</figcaption>'
                                   f'<blockquote>{text(excerpt["text"])}</blockquote></figure>')
                    out.append('</div>')
                out.append('</dd>')
            out.append('</dl></li>')
        out.append('</ol></section>')
    if not groups:
        out.append('<p>本次未列出需要修改的项目。</p>')
    out.append('</main></body></html>')
    return ''.join(out)
