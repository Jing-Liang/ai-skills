#!/usr/bin/env python3
"""Render validated v2 analysis as a standalone, searchable, printable HTML report."""
import argparse
import html
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def esc(value):
    return html.escape(str(value or ''), quote=True)


def source_display(value):
    return str(value).replace("\\_", "_").replace("*", "")


def main():
    ap=argparse.ArgumentParser()
    for name in ('manifest','proposal-inventory','analysis','output'):
        ap.add_argument('--'+name,required=True)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable,str(Path(__file__).with_name('validate_analysis.py')),
                        '--manifest',args.manifest,'--proposal-inventory',args.proposal_inventory,
                        '--analysis',args.analysis,'--report',str(Path(tmp)/'validation.json')],check=True,stdout=subprocess.DEVNULL)
        validation=json.loads((Path(tmp)/'validation.json').read_text())
    a=json.loads(Path(args.analysis).read_text()); m=json.loads(Path(args.manifest).read_text())
    inv=json.loads(Path(args.proposal_inventory).read_text())
    items={i['proposal_id']:i for i in inv['items']}
    positions={}
    for topic in a['topics']:
        for s in topic['solutions']:
            for p in s.get('positions',[]):positions[p['position_id']]=p
            for scheme in s.get('sub_schemes',[]):
                for p in scheme.get('positions',[]):positions[p['position_id']]=p
    stance={'propose':'提出','support':'支持','oppose':'反对','conditional':'有条件支持','study':'建议研究','unclear':'立场未明','reserve':'保留意见'}
    chunks=[]; nav=[]
    for ti,t in enumerate(a['topics'],1):
        anchor=f'topic-{ti}'; nav.append(f'<a href="#{anchor}">{ti:02d} {esc(t["topic_zh"])}</a>')
        body=[f'<section class="topic" id="{anchor}"><div class="eyebrow">TECHNICAL TOPIC {ti:02d}</div><h2>{esc(t["topic_zh"])}</h2><p class="intro">{esc(t["overview_zh"])}</p>']
        for si,s in enumerate(t['solutions'],1):
            body.append(f'<article><h3>{ti}.{si} {esc(s["solution_zh"])}</h3><p class="question">{esc(s["decision_question_zh"])}</p><p>{esc(s["comparison_zh"])}</p><div class="table-wrap"><table><thead><tr><th>技术路径</th><th>机制与差异</th><th>公司立场 · 原文定位</th></tr></thead><tbody>')
            local=[]
            for p in s.get('positions',[]):local.append(p)
            for scheme in s.get('sub_schemes',[]):local.extend(scheme.get('positions',[]))
            for oi,o in enumerate(s['option_rows'],1):
                refs=[]
                for r in o['company_refs']:
                    condition=f'<small>条件：{esc(r["condition_zh"])}</small>' if r.get('condition_zh') else ''
                    refs.append(f'<div class="ref"><span class="badge {esc(r["stance"])}">{esc(stance[r["stance"]])}</span> {esc(r["company"])}{condition}<a class="evidence-link" href="#{esc(r["position_id"])}">{esc(r["tdoc"])} · {esc(r["position_id"])}</a></div>')
                body.append(f'<tr><td><b>{chr(64+oi)} · {esc(o["option_zh"])}</b></td><td>{esc(o["mechanism_zh"])}</td><td>{"".join(refs)}</td></tr>')
            body.append(f'</tbody></table></div><p class="note"><b>方案关系：</b>{esc(s["option_relation_zh"])}</p>')
            if not s['status_basis_zh'].startswith('仅表示当前已下载'):
                body.append(f'<p class="note"><b>判断依据：</b>{esc(s["status_basis_zh"])}</p>')
            if local:
                body.append(f'<details class="source-group"><summary>英文原文与技术理由 · {len(local)} 条观点</summary>')
                for p in local:
                    labels=' / '.join(items[pid].get('label',pid) for pid in p['proposal_ids'])
                    body.append(f'<div class="position" id="{esc(p["position_id"])}"><h4>{esc(p["company"])} · {esc(p["tdoc"])} · {esc(labels)}</h4>')
                    if p.get('brief_position_zh'):body.append(f'<p>正文观点：{esc(p["brief_position_zh"])}</p>')
                    body.append(f'<blockquote lang="en">{esc(p.get("proposal_quote") or p.get("body_quote"))}</blockquote>')
                    limited=' · 原文论证不足' if p['reason_status']=='limited' else ' · 据原文归纳'
                    body.append(f'<p class="reason"><b>技术理由{limited}：</b>{esc(p["reason_zh"])}</p>')
                    for e in p.get('evidence_quotes',[]):body.append(f'<p class="evidence-label">{esc(e["type"])} · original</p><blockquote class="support" lang="en">{esc(source_display(e["quote"]))}</blockquote>')
                    if p.get('analysis_note_zh'):body.append(f'<p class="note">分析：{esc(p["analysis_note_zh"])}</p>')
                    body.append('</div>')
                body.append('</details>')
            body.append('</article>')
        body.append(f'<div class="conclusion"><b>本主题综合判断（分析归纳）</b><p>{esc(t["conclusion_zh"])}</p></div>')
        if t.get('open_issues_zh'):body.append('<details><summary>来源提示的后续核查点</summary><ul>'+''.join(f'<li>{esc(x)}</li>' for x in t['open_issues_zh'])+'</ul></details>')
        body.append('</section>');chunks.append(''.join(body))
    coverage=[]
    for d in a['document_coverage']:
        tdoc=d['tdoc']; doc=next((v for v in m['documents'] if v['tdoc']==tdoc),{})
        url=f'https://www.3gpp.org/ftp/tsg_ran/WG2_RL2/{a.get("meeting_token", "")}/Docs/{tdoc}.zip'
        coverage.append(f'<tr><td><a href="{esc(url)}">{esc(tdoc)}</a></td><td>{esc(doc.get("company"))}</td><td>{esc(d["status"])}</td><td>{esc(d.get("note_zh"))}</td></tr>')
    baseline=a['baseline_check']
    appendix=f'<section id="audit"><h2>来源、范围与核查</h2><p class="notice">{esc(a["limitations_zh"])}</p><h3>规范基线</h3><p>{esc(baseline["status"])} · {esc(baseline["note_zh"])}</p>'+''.join(f'<p>{esc(r)}</p>' for r in baseline.get('references',[]))
    for item in a.get('meeting_evidence',[]):appendix+=f'<h3>{esc(item.get("source_type"))} · {esc(item.get("tdoc"))}</h3><blockquote>{esc(item["quote"])}</blockquote><p>{esc(item.get("interpretation_zh"))}</p>'
    appendix+='<details><summary>分析口径与语义复核记录</summary>'+''.join(f'<p>{esc(x)}</p>' for x in a.get('background_zh',[]))+''.join(f'<p><b>{esc(k)}：</b>{esc(v)}</p>' for k,v in a['semantic_review'].items())+'</details>'
    appendix+=f'<p class="note">程序核验：{validation["used_proposals"]}/{validation["required_proposals"]} 条确认观点已映射，{len(validation["errors"])} 个错误，{len(validation["warnings"])} 个提示。程序仅校验结构与引文追溯，技术理解仍依赖语义复核。</p>'
    appendix+='<div class="table-wrap"><table><thead><tr><th>TDoc / 下载原文</th><th>提交方</th><th>覆盖状态</th><th>说明</th></tr></thead><tbody>'+''.join(coverage)+'</tbody></table></div></section>'
    css='''*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:24px}body{margin:0;background:#f5f3ee;color:#20333a;font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;line-height:1.8}aside{position:fixed;inset:0 auto 0 0;width:264px;padding:34px 24px;background:#173b3d;color:#e8efea;overflow:auto}aside b{font-size:21px}aside a{display:block;margin:12px 0;color:#d9e7df;text-decoration:none;font-size:13px}main{max-width:1250px;margin-left:264px;padding:48px 5vw 70px}h1{font-size:clamp(27px,3.3vw,46px);line-height:1.3;letter-spacing:-1px}h2{font-size:27px;line-height:1.45}h3{font-size:19px;margin:28px 0 12px}h4{font-size:15px}p{margin:10px 0}.eyebrow{letter-spacing:2px;color:#43746c;font-size:11px;font-weight:700}.subtitle,.note{font-size:13px;color:#5b6d70}.stats{display:flex;flex-wrap:wrap;gap:10px;margin:26px 0}.stats span{padding:8px 14px;background:#e5ece5;border-radius:8px;font-size:13px}.topic,#audit{margin:44px 0;padding-top:22px;border-top:1px solid #ccd4cd}.intro{font-size:16px;color:#36565b}.question{border-left:3px solid #ae7139;padding-left:14px;font-weight:600}article{margin:24px 0 32px}.table-wrap{overflow:auto;margin:18px 0;background:white;border:1px solid #d5ded6;border-radius:8px}table{width:100%;border-collapse:collapse;font-size:13px;text-align:left}th{background:#e6ece6;padding:12px;white-space:nowrap}td{padding:14px 12px;border-top:1px solid #e4e9e4;vertical-align:top}td:first-child{width:22%}td:nth-child(2){width:39%}a{color:#226e74;overflow-wrap:anywhere}.ref{padding:0 0 10px}.ref:last-child{padding:0}.ref small{display:block;color:#75572c}.evidence-link{display:block;font-size:11px}.badge{font-size:10px;padding:2px 5px;background:#e5efe6;border-radius:4px;white-space:nowrap}.oppose{background:#f6e0d9}.conditional,.study{background:#f9ecd4}details{background:#fff;border:1px solid #d8dfd9;border-radius:8px;margin:14px 0}summary{cursor:pointer;font-size:13px;color:#345e60;padding:12px 16px;font-weight:600}details>ul,details>p{margin:15px}blockquote{font-family:Georgia,"Times New Roman",serif;font-size:14px;line-height:1.65;white-space:pre-wrap;overflow-wrap:anywhere;margin:14px 0;padding:13px 16px;border-left:3px solid #aabfb0;background:#f6f8f4}.support{font-size:13px;color:#57655d}.position{padding:8px 20px 24px;border-top:1px solid #e0e6df;scroll-margin-top:20px}.reason{font-size:14px}.evidence-label{font-size:11px;color:#6d7d73}.conclusion{padding:16px 20px;background:#e7eee6;border-radius:8px}.conclusion p{font-size:14px}.notice{padding:15px 18px;border-radius:8px;background:#f3e7d6;font-size:13px}.toolbar{display:flex;gap:8px;flex-wrap:wrap;margin:18px 0}input,button{font:inherit;font-size:13px;padding:9px 12px;border:1px solid #bdcdc2;border-radius:6px;background:white}input{min-width:220px}button{cursor:pointer}.hidden{display:none}footer{font-size:12px;color:#6a7e74;margin-top:40px}@media(max-width:900px){aside{position:static;width:auto;padding:20px}aside nav{display:flex;gap:10px;flex-wrap:wrap}aside a{margin:0}main{margin:0;padding:26px 20px}table{min-width:660px}}@media print{aside,.toolbar{display:none}main{margin:0;padding:0;max-width:none}body{background:white;font-size:11px}section{break-before:auto}table{min-width:0}details{display:block}details>*{display:block}details>summary{display:block}blockquote{break-inside:auto}.table-wrap{overflow:visible}a{color:inherit;text-decoration:none}}'''
    js='''const allDetails=()=>document.querySelectorAll('details');function expandAll(value){allDetails().forEach(d=>d.open=value)}document.querySelector('#expand').onclick=()=>expandAll(true);document.querySelector('#collapse').onclick=()=>expandAll(false);document.querySelector('#print').onclick=()=>{expandAll(true);window.print()};function reveal(){const id=decodeURIComponent(location.hash.slice(1));const target=document.getElementById(id);if(!target)return;let p=target.parentElement;while(p){if(p.tagName==='DETAILS')p.open=true;p=p.parentElement}requestAnimationFrame(()=>target.scrollIntoView())}window.addEventListener('hashchange',reveal);if(location.hash)reveal();document.querySelector('#search').addEventListener('input',e=>{const q=e.target.value.toLowerCase().trim();document.querySelectorAll('.topic').forEach(s=>{const match=s.textContent.toLowerCase().includes(q);s.classList.toggle('hidden',!match);if(q&&match)s.querySelectorAll('details').forEach(d=>d.open=true)})});window.addEventListener('beforeprint',()=>expandAll(true));'''
    title=esc(a['report_title_zh'])
    page=f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>{css}</style></head><body><aside><b>3GPP · 技术议题分析</b><p>{esc(a["meeting"])}<br>Agenda {esc(a["agenda"])}</p><nav>'+''.join(nav)+'<a href="#audit">来源与覆盖审计</a></nav></aside><main><header><div class="eyebrow">CONTRIBUTION ANALYSIS · '+esc(a.get('analysis_date',''))+f'</div><h1>{title}</h1><p class="subtitle">{esc(a.get("agenda_title_en"))}</p><p class="notice">{esc(a.get("opening_note_zh"))}</p><div class="stats"><span>{len(m["documents"])} 篇来源文稿</span><span>{validation["required_proposals"]} 条确认观点</span><span>{len(a["topics"])} 个技术主题</span><span>原文可展开 · 支持离线阅读</span></div><div class="toolbar"><input id="search" aria-label="搜索技术主题或公司" placeholder="搜索技术、公司或 TDoc"><button id="expand">展开全部证据</button><button id="collapse">收起证据</button><button id="print">打印 / 保存 PDF</button></div></header>'+''.join(chunks)+appendix+'<footer>中文机制比较、理由及综合判断为分析归纳；公司提案不等于会议共识。英文引文保留来源表述。</footer></main><script>'+js+'</script></body></html>'
    out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(page,encoding='utf-8');print(f'Saved: {out}')

if __name__=='__main__':main()
