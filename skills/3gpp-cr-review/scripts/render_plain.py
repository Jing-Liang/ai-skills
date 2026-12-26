# -*- coding: utf-8 -*-
"""3GPP RAN2 CR 审查报告渲染器 v2：content.json -> HTML。

v2 视觉与交互升级：
- 顶部提交判定横幅 + 4 项核心计数卡（强制 shall / 建议 / 技术待讨论 / 规则通过率）
- 默认展开的「一页修稿清单」（支持边改 Word 边打勾、按严重度筛选、锚点跳转）
- 三色卡片左边框（红=shall 强制 / 琥珀=recommended 建议 / 紫=技术待讨论）
- 每处逐字 diff 自带「一键复制改法」按钮，可直接粘回 Word
- 移动端宽表自动横向滚动，零横向溢出；仍完整保留附录 A–D 规则覆盖与原件哈希审计

用法（模块方式运行）：
    PYTHONPATH=<skill-dir>/scripts python3 -m render_plain draft  --review review.json --out content.json
    PYTHONPATH=<skill-dir>/scripts python3 -m render_plain render --review review.json --content content.json --out report.html

退出码：0 成功；1 校验或风格检查失败；2 环境问题（找不到同目录的 cr_review.py）。
"""
from __future__ import annotations

import argparse
import hashlib
import html
from html.parser import HTMLParser
from pathlib import Path
import importlib.util
import json
import os
import re
import sys

E = lambda s: html.escape(str(s), quote=True)

BADGE = {"通过": "ok", "问题": "bad", "建议调整": "warn", "不适用": "na",
         "待确认": "quest", "说明": "na", "提交前补齐": "bad"}

SEG_KINDS = {"s": "正文", "x": "删除", "a": "新增", "m": "标注"}


# --------------------------------------------------------------------------- 环境
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(SKILL_DIR, "scripts")
REFERENCES_DIR = os.path.join(SKILL_DIR, "references")


def load_core():
    """复用同目录的审查核心。包内自洽，不依赖任何外部技能目录。"""
    path = os.path.join(SCRIPTS_DIR, "cr_review.py")
    if not os.path.isfile(path):
        print("包不完整：缺少 scripts/cr_review.py（应与本脚本同目录）。\n"
              "请重新获取完整的 3gpp-cr-review 技能包，不要只取单个脚本。", file=sys.stderr)
        raise SystemExit(2)
    try:
        import cr_review as mod
        return mod
    except ImportError:
        pass
    spec = importlib.util.spec_from_file_location("cr_review_core", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_all(rules=None):
    cr = load_core()
    rules = rules or os.path.join(REFERENCES_DIR, "rules.json")
    review_catalog = cr.read_json(rules)
    groups = cr.read_json(cr.groups_path(rules))
    return cr, review_catalog, groups


# --------------------------------------------------------------------------- 严重度分类
def classify_severity(item):
    """三色分级：ask（技术待讨论） / shall（强制） / rec（建议或模板提示）。"""
    if item.get("class") == "ask":
        return "ask"
    chip = str(item.get("chip", "")).lower()
    if any(k in chip for k in ("shall", "must", "do not", "强制", "问题", "提交前补齐", "确定问题")):
        return "shall"
    return "rec"


SEV_META = {
    "shall": ("强制 shall", "sev-shall"),
    "rec": ("建议调整", "sev-rec"),
    "ask": ("技术待讨论", "sev-ask"),
}


# --------------------------------------------------------------------------- 片段与 diff
def seged(segs):
    out = []
    for kind, text in segs:
        t = E(text)
        if kind == "x":
            out.append(f'<span class="x">{t}</span>')
        elif kind == "a":
            out.append(f'<span class="a">{t}</span>')
        elif kind == "m":
            out.append(f'<span class="mk">{t}</span>')
        else:
            out.append(t)
    return "".join(out)


def extract_copy_text(diff_obj):
    """从 diff 中提取可直接粘回 Word 的目标文本（优先取含新增段或标签为改成/方案的行）。"""
    lines = diff_obj.get("lines") or []
    candidate = None
    for ln in lines:
        lbl = str(ln.get("label", ""))
        segs = ln.get("segs") or []
        if any(k in lbl for k in ("改成", "建议", "方案", "改为", "替换", "加")):
            candidate = segs
            break
    if candidate is None:
        for ln in reversed(lines):
            segs = ln.get("segs") or []
            if any(kind == "a" for kind, _ in segs):
                candidate = segs
                break
    if candidate is None:
        return ""
    return "".join(text for kind, text in candidate if kind != "x").strip()


def render_diff(d):
    rows = "".join(
        f'<div class="ln"><b>{E(l.get("label", ""))}</b><span>{seged(l.get("segs", []))}</span></div>'
        for l in d.get("lines", []))
    copy_text = extract_copy_text(d)
    copy_btn = (
        f'<button type="button" class="copy-fix" data-copy="{E(copy_text)}">一键复制改法</button>'
        if copy_text else ""
    )
    return (
        f'<div class="diff">'
        f'<div class="cap"><span>{E(d.get("caption", "逐字改法"))}</span>{copy_btn}</div>'
        f'{rows}</div>'
    )


def render_quote(rule_id, item, catalog):
    """handbook 英文原文从 rules.json 取，保证逐字；白话由 content.json 提供。"""
    text = None
    for r in catalog.get("rules", []):
        if r.get("id") == rule_id:
            text = r.get("text")
            break
    if text is None:
        text = item.get("en", "")
    body = f'<div class="en">{E(text)}</div>' if text else ""
    zh = item.get("zh")
    foot = f'<div class="zh"><strong>白话：</strong>{E(zh)}</div>' if zh else ""
    return f'<div class="quote"><div class="rid">{E(rule_id)}</div>{body}{foot}</div>'


# --------------------------------------------------------------------------- draft & sanitize
def markup(value):
    """Allow simple formatting in a trusted report author's prose, with no attributes."""
    class InlineHTML(HTMLParser):
        allowed = {"br", "code", "strong", "em", "b", "i", "ul", "ol", "li",
                   "p", "table", "tbody", "thead", "tr", "th", "td"}

        def handle_starttag(self, tag, attrs):
            if tag in self.allowed:
                parts.append(f"<{tag}>")

        def handle_endtag(self, tag):
            if tag in self.allowed and tag != "br":
                parts.append(f"</{tag}>")

        def handle_data(self, data):
            parts.append(E(data))

    parts = []
    parser = InlineHTML(convert_charrefs=True)
    parser.feed(str(value))
    parser.close()
    return "".join(parts)


def text_lines(value):
    if isinstance(value, list):
        return "<br>".join(text_lines(line) for line in value)
    return E(value).replace("\n", "<br>")


def pending_records(review, groups):
    titles = {g["id"]: g["title"] for g in groups["groups"]}
    pending = []
    for doc in review["documents"]:
        overrides = doc.get("rule_overrides", {})
        records = [(g["group"], g) for g in doc["groups"]]
        records.extend(overrides.items())
        records.extend((key, rec) for key, rec in doc.get("auto_checks", {}).items()
                       if key not in overrides and rec.get("status") == "待确认")
        for key, rec in records:
            if rec["status"] != "待确认":
                continue
            body = text_lines(rec.get("note", ""))
            if rec.get("next_step"):
                body += f"<br>下一步：{text_lines(rec['next_step'])}"
            pending.append({"group": key, "title": titles.get(key, f"{key} 补充检查"),
                            "document": f"{doc['id']} · {doc['name']}", "body": body})
    return pending


def build_draft(review, catalog, groups, title=None):
    doc = review["documents"][0]
    documents = {d["id"]: d["name"] for d in review["documents"]}
    actionable, ask = [], []
    for finding in review.get("findings", []):
        basis = text_lines(finding.get("basis", ""))
        quotes = [{"type": "quote", "rule": rid} for rid in
                  dict.fromkeys(re.findall(r"\b(?:H[0-9]{3}|X[0-9]{2})\b", basis))]
        blocks = [*quotes, {"type": "step", "label": "情况", "html": text_lines(finding["evidence"])},
                  {"type": "step", "label": "依据", "html": basis},
                  {"type": "step", "label": "改法", "html": text_lines(finding["recommendation"])}]
        for excerpt in finding.get("excerpts", []):
            blocks.append({"type": "quote", "rule": excerpt["label"], "en": excerpt["text"]})
        is_question = finding.get("kind") in ("技术疑点", "说明")
        item = {"finding_id": finding["id"], "title": finding["title"],
                "where": " · ".join(documents[did] for did in finding["document_ids"]) + " · " + finding["location"],
                "chip": finding["kind"], "blocks": blocks, "class": "ask" if is_question else "item"}
        (ask if is_question else actionable).append(item)
    cards = actionable + ask
    return {
        "title": title or (f"{doc['name'].split('_')[0]} 审查结果" if len(documents) == 1 else "RAN2 CR 批量审查结果"),
        "subtitle": f"{len(documents)} 份 CR · R2 Handbook {review.get('handbook', '')}",
        "sections": [{"heading": "问题与修改建议", "items": actionable},
                     {"heading": "需要讨论的技术点", "items": ask}],
        "unchecked": pending_records(review, groups),
        "verdict": review.get("summary", ""),
        "quick": [{"finding_id": item["finding_id"], "where": item["where"],
                   "now": item["title"], "to": "", "ref": index}
                  for index, item in enumerate(cards, 1)],
    }


# --------------------------------------------------------------------------- lint
def lint(content, review, n_items):
    errors, warnings = [], []
    for banned in ("summary", "preamble", "intro", "abstract"):
        if banned in content:
            errors.append(f"风格契约：content.json 不应有 '{banned}' 字段——顶部判定结论直接取自 "
                          "review.json 的 summary，避免重复维护（见 references/style.md）")
    sections = content.get("sections") or []
    if not sections:
        errors.append("content.json 缺少 sections")
    expected = {f["id"] for f in review.get("findings", [])}
    cards = [it for sec in sections for it in sec.get("items", [])]
    identities = [it.get("finding_id") for it in cards]
    if set(identities) != expected or len(identities) != len(expected):
        errors.append("报告条目必须使用 review.json 的 finding_id，且每条恰好出现一次")
    if any("TODO" in str(content.get(key, "")) for key in ("title", "subtitle", "footer_note")):
        errors.append("报告标题或元信息仍有 TODO")
    for i, sec in enumerate(sections):
        for it in sec.get("items", []):
            if i > 0 and it.get("class") != "ask":
                warnings.append(f"第 {i + 1} 节不是第一节，但条目「{it.get('title', '')[:20]}」不是 ask 类——"
                                "要作者回答的问题应放「需要讨论的技术点」")
            if i == 0 and it.get("class") == "ask":
                warnings.append(f"第 1 条「{it.get('title', '')[:20]}」是 ask 类，却在「问题与修改建议」里")
            if not iter_diffs(it):
                warnings.append(f"条目「{it.get('title', '')[:20]}」没有 diff——三段式的第三段缺了")
            if "TODO" in str(it.get("chip", "")):
                errors.append(f"条目「{it.get('title', '')[:20]}」仍有 TODO 措辞标签")
            if not it.get("chip"):
                warnings.append(f"条目「{it.get('title', '')[:20]}」没有 handbook 措辞标签")
            for d in iter_diffs(it):
                for line in d.get("lines", []):
                    for seg in line.get("segs", []):
                        if len(seg) != 2 or seg[0] not in SEG_KINDS:
                            errors.append(f"diff 段落格式错误（应为 [\"s|x|a|m\", \"文本\"]）：{seg!r}")
    for row in content.get("quick", []):
        ref = row.get("ref")
        identity = row.get("finding_id")
        if identity is not None and identity not in expected:
            errors.append(f"quick 行引用未知 finding_id：{identity}")
        if not isinstance(ref, int) or not (1 <= ref <= n_items):
            errors.append(f"quick 行引用 #{ref} 超出范围（共 {n_items} 条）")
    return errors, warnings


# --------------------------------------------------------------------------- v2 CSS & JS
CSS = """
:root{
  --bg:#f6f8fa;--card:#ffffff;--ink:#1f2328;--muted:#57606a;--line:#d8dee4;
  --shall:#cf222e;--shall-bg:#fff5f5;--shall-bd:#f5c2c7;
  --rec:#b45309;--rec-bg:#fffbeb;--rec-bd:#fcd34d;
  --ask:#7b1fa2;--ask-bg:#faf5ff;--ask-bd:#d8b4fe;
  --ok:#1a7f37;--ok-bg:#f0fdf4;--ok-bd:#bbf7d0;
  --navy:#092541;
}
*{box-sizing:border-box}
body{margin:0;padding:24px 16px 64px;background:var(--bg);color:var(--ink);
font:14.5px/1.7 -apple-system,"PingFang SC","Segoe UI","Microsoft YaHei",sans-serif}
main{max-width:920px;margin:0 auto}
a{color:#0969da;text-decoration:none}
a:hover{text-decoration:underline}

/* Top Executive Banner */
.exec-banner{background:var(--card);border:1px solid var(--line);border-top:4px solid var(--navy);
border-radius:14px;padding:20px 22px;box-shadow:0 2px 10px rgba(9,37,65,.05);margin-bottom:20px}
.exec-banner.state-shall{border-top-color:var(--shall)}
.exec-banner.state-rec{border-top-color:var(--rec)}
.exec-banner.state-ask{border-top-color:var(--ask)}
.exec-banner.state-ok{border-top-color:var(--ok)}
.exec-top{display:flex;flex-wrap:wrap;align-items:flex-start;justify-content:space-between;gap:14px}
.exec-head{min-width:0;flex:1 1 320px}
.verdict-pill{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:700;
padding:3px 10px;border-radius:999px;margin-bottom:8px}
.state-shall .verdict-pill{background:var(--shall);color:#fff}
.state-rec .verdict-pill{background:var(--rec);color:#fff}
.state-ask .verdict-pill{background:var(--ask);color:#fff}
.state-ok .verdict-pill{background:var(--ok);color:#fff}
h1{font-size:22px;margin:0 0 4px;letter-spacing:-.2px;line-height:1.3}
.sub{color:var(--muted);font-size:12.5px;line-height:1.6}
.kpi-row{display:flex;flex-wrap:wrap;gap:8px;flex:0 0 auto}
.kpi{min-width:78px;padding:8px 12px;border-radius:10px;background:var(--bg);border:1px solid var(--line);text-align:center}
.kpi b{display:block;font-size:17px;line-height:1.2;font-variant-numeric:tabular-nums}
.kpi span{display:block;font-size:11px;color:var(--muted);margin-top:2px}
.kpi.k-shall b{color:var(--shall)} .kpi.k-rec b{color:var(--rec)}
.kpi.k-ask b{color:var(--ask)} .kpi.k-ok b{color:var(--ok)}
.exec-summary{margin:14px 0 0;padding:12px 14px;border-radius:10px;background:var(--bg);
border:1px solid var(--line);font-size:13.5px;line-height:1.7}

/* Interactive Fix Checklist */
.checklist-box{background:var(--card);border:1px solid var(--line);border-radius:14px;
padding:16px 20px;margin-bottom:24px;box-shadow:0 1px 6px rgba(9,37,65,.04)}
.checklist-head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;margin-bottom:12px}
.checklist-head h2{margin:0;padding:0;border:0;font-size:15.5px}
.flt-bar{display:flex;flex-wrap:wrap;gap:6px}
.flt-btn{font:inherit;font-size:12px;padding:4px 10px;border-radius:999px;border:1px solid var(--line);
background:var(--bg);color:var(--ink);cursor:pointer;transition:.15s}
.flt-btn:hover{border-color:var(--navy)}
.flt-btn.active{background:var(--navy);border-color:var(--navy);color:#fff;font-weight:600}
.tbl-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch}
.chk-table{width:100%;border-collapse:collapse;font-size:13px;margin:0}
.chk-table th{text-align:left;font-size:12px;color:var(--muted);font-weight:700;
background:var(--bg);padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
.chk-table td{padding:9px 10px;border-bottom:1px solid #eef1f4;vertical-align:top}
.chk-table tr.is-done td{opacity:.5;text-decoration:line-through}
.chk-table tr.hidden-row,.card.hidden-card{display:none}
.chk-cb{width:16px;height:16px;accent-color:var(--ok);cursor:pointer;margin-top:2px}
.sev-tag{display:inline-block;font-size:11.5px;font-weight:700;padding:2px 8px;border-radius:999px;white-space:nowrap}
.sev-shall{background:var(--shall-bg);color:var(--shall);border:1px solid var(--shall-bd)}
.sev-rec{background:var(--rec-bg);color:var(--rec);border:1px solid var(--rec-bd)}
.sev-ask{background:var(--ask-bg);color:var(--ask);border:1px solid var(--ask-bd)}

/* Sections & Finding Cards */
h2{font-size:16.5px;margin:28px 0 12px;padding-bottom:6px;border-bottom:2px solid #e3e8ee}
.card{border:1px solid var(--line);border-left:4px solid #9aa7b4;border-radius:0 12px 12px 0;
padding:16px 18px 18px;margin:14px 0;background:var(--card);box-shadow:0 1px 4px rgba(9,37,65,.03)}
.card.sev-card-shall{border-left-color:var(--shall)}
.card.sev-card-rec{border-left-color:var(--rec)}
.card.sev-card-ask,.card.ask{border-left-color:var(--ask);background:#fdfaff}
.hd{display:flex;gap:10px;align-items:baseline;margin-bottom:9px}
.num{flex:0 0 24px;height:24px;border-radius:50%;background:#eceff3;color:#4a5560;
font-size:12px;font-weight:700;text-align:center;line-height:24px}
.sev-card-shall .num{background:var(--shall-bg);color:var(--shall)}
.sev-card-rec .num{background:var(--rec-bg);color:var(--rec)}
.sev-card-ask .num,.card.ask .num{background:var(--ask-bg);color:var(--ask)}
.ttl{font-size:15.5px;font-weight:650;line-height:1.45}
.meta{display:flex;gap:7px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
.where,.chip{font-size:12px;padding:2px 9px;border-radius:6px;background:#f1f4f7;color:var(--muted)}
.chip{background:#fff;border:1px solid var(--line);color:#57606a;font-weight:600}
.sev-card-shall .chip{background:var(--shall-bg);border-color:var(--shall-bd);color:var(--shall)}
.sev-card-rec .chip{background:var(--rec-bg);border-color:var(--rec-bd);color:var(--rec)}
.sev-card-ask .chip,.card.ask .chip{background:var(--ask-bg);border-color:var(--ask-bd);color:var(--ask)}

.quote{background:#f6f8fa;border:1px solid #e6ebf0;border-radius:9px;padding:11px 14px;margin:12px 0}
.quote .rid{font-size:11.5px;font-weight:700;color:var(--muted);letter-spacing:.4px;margin-bottom:5px;font-family:ui-monospace,Consolas,monospace}
.quote .en{font-family:Georgia,"Times New Roman",serif;font-size:13px;color:#3d444d;font-style:italic;line-height:1.6}
.quote .zh{font-size:13.5px;color:var(--ink);margin-top:8px;padding-top:8px;border-top:1px dashed #dbe2e8}
.step{display:flex;gap:10px;margin:12px 0}
.step>span{flex:0 0 58px;font-size:12px;font-weight:700;color:var(--muted);padding-top:2px}
.step p{margin:0;flex:1}

.diff{border:1px solid #d8dee4;border-radius:9px;overflow:hidden;margin:12px 0;background:#fff}
.diff .cap{display:flex;align-items:center;justify-content:space-between;gap:8px;
background:#eef2f6;padding:6px 12px;font-size:12px;color:var(--muted);font-weight:600}
.copy-fix{font:inherit;font-size:11.5px;font-weight:600;padding:3px 9px;border-radius:6px;
border:1px solid #c9d2dc;background:#fff;color:var(--ink);cursor:pointer;transition:.15s;white-space:nowrap}
.copy-fix:hover{border-color:var(--navy);background:var(--navy);color:#fff}
.copy-fix.copied{border-color:var(--ok);background:var(--ok);color:#fff}
.diff .ln{display:flex;gap:8px;padding:8px 12px;font-size:13px;border-top:1px solid #f0f2f4;line-height:1.65;
font-family:ui-monospace,SFMono-Regular,Consolas,monospace}
.diff .ln b{flex:0 0 48px;font-size:11.5px;color:#6e7781;font-weight:600;padding-top:1px;
font-family:-apple-system,"PingFang SC",sans-serif}
.diff .ln span{flex:1;white-space:pre-wrap;word-break:break-word}
.x{background:#ffe2e0;color:#a8201a;text-decoration:line-through;text-decoration-thickness:2px;padding:0 2px;border-radius:3px}
.a{background:#dcf5e0;color:#12662b;text-decoration:underline;text-decoration-thickness:2px;padding:0 2px;border-radius:3px}
.mk{background:#fff3cd;color:#7a5b00;padding:0 3px;border-radius:3px;font-size:12.5px}
.note{font-size:13px;color:var(--muted);margin:10px 0 0;padding-left:11px;border-left:3px solid var(--line)}

/* Badges & Appendix Tables */
.bdg{display:inline-block;font-size:11.5px;font-weight:700;padding:1px 8px;border-radius:20px;white-space:nowrap}
.bdg.ok{background:#e3f4e7;color:#12662b} .bdg.bad{background:#ffe2e0;color:#a8201a}
.bdg.warn{background:#fff1dc;color:#8a4b00} .bdg.quest{background:#f3e8fd;color:#5c1a93}
.bdg.na{background:#eef1f4;color:#5f6368}
table{width:100%;border-collapse:collapse;font-size:13px;margin:10px 0}
th{text-align:left;font-size:12px;color:var(--muted);font-weight:700;background:#f6f8fa;padding:8px 10px;border-bottom:2px solid #e3e9ef}
td{padding:8px 10px;border-bottom:1px solid #eef1f4;vertical-align:top}
td.rid{font-family:ui-monospace,Consolas,monospace;font-size:12px;color:var(--muted);white-space:nowrap}
td.mtx{color:#3d444d;font-size:12.5px;line-height:1.6}
td.hash{font-family:ui-monospace,Consolas,monospace;font-size:11.5px;color:#8a9199}
details{margin:12px 0;border:1px solid var(--line);border-radius:12px;background:var(--card)}
details>summary{cursor:pointer;padding:12px 16px;font-weight:650;font-size:14px;list-style:none}
details>summary::-webkit-details-marker{display:none}
details>summary:before{content:"\\25b8 ";color:#8a9199}
details[open]>summary:before{content:"\\25be "}
details>div{padding:0 16px 16px}
.q{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--ask);border-radius:0 10px 10px 0;padding:14px 18px;margin:12px 0}
.q h3{margin:0 0 6px;font-size:14.5px}
.q .tag{font-size:11.5px;color:var(--ask);font-weight:700;margin-bottom:4px}
footer{margin-top:36px;padding-top:14px;border-top:1px solid var(--line);font-size:12px;color:#6e7781}
code{background:#f1f4f7;padding:1px 5px;border-radius:4px;font-size:12.5px;font-family:ui-monospace,Consolas,monospace}

@media (max-width:680px){
  body{padding:14px 10px 48px}
  .exec-banner,.checklist-box{padding:14px 14px}
  .kpi{flex:1 1 calc(50% - 6px);min-width:0}
  .card{padding:13px 13px 15px}
  .step{flex-direction:column;gap:3px}
  .step>span{flex:none}
}
"""

JS = """
(() => {
  const storeKey = 'cr-v2-chk-' + (document.body.dataset.reportKey || 'default');
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(storeKey) || '{}'); } catch {}

  document.querySelectorAll('.chk-cb').forEach(cb => {
    const id = cb.dataset.id;
    const row = cb.closest('tr');
    if (saved[id]) { cb.checked = true; row && row.classList.add('is-done'); }
    cb.addEventListener('change', () => {
      saved[id] = cb.checked;
      row && row.classList.toggle('is-done', cb.checked);
      try { localStorage.setItem(storeKey, JSON.stringify(saved)); } catch {}
    });
  });

  const flts = document.querySelectorAll('.flt-btn');
  flts.forEach(btn => {
    btn.addEventListener('click', () => {
      const f = btn.dataset.filter;
      flts.forEach(b => b.classList.toggle('active', b === btn));
      document.querySelectorAll('.chk-row').forEach(r => {
        r.classList.toggle('hidden-row', f !== 'all' && r.dataset.sev !== f);
      });
      document.querySelectorAll('.card[data-sev]').forEach(c => {
        c.classList.toggle('hidden-card', f !== 'all' && c.dataset.sev !== f);
      });
    });
  });

  document.querySelectorAll('.copy-fix').forEach(btn => {
    btn.addEventListener('click', async () => {
      const txt = btn.dataset.copy || '';
      try { await navigator.clipboard.writeText(txt); } catch {
        const ta = document.createElement('textarea');
        ta.value = txt; document.body.appendChild(ta); ta.select();
        document.execCommand('copy'); ta.remove();
      }
      const prev = btn.textContent;
      btn.textContent = '已复制 ✓';
      btn.classList.add('copied');
      setTimeout(() => { btn.textContent = prev; btn.classList.remove('copied'); }, 1500);
    });
  });
})();
"""


def badge(status):
    return f'<span class="bdg {BADGE.get(status, "na")}">{E(status)}</span>'


def render_html(content, review, catalog, groups, cr):
    gtitles = {g["id"]: g["title"] for g in groups["groups"]}

    n = 0
    anchors = {}
    sev_by_fid = {}
    sev_counts = {"shall": 0, "rec": 0, "ask": 0}
    body = []
    for sec in content.get("sections", []):
        items = sec.get("items") or []
        if not items:
            continue
        body.append(f'<h2>{E(sec.get("heading", ""))}</h2>')
        for it in items:
            n += 1
            sev = classify_severity(it)
            sev_counts[sev] += 1
            fid = it.get("finding_id")
            anchors[fid] = n
            sev_by_fid[fid] = sev
            body.append(render_card(n, it, catalog, sev))

    unchecked = pending_records(review, groups)
    if unchecked:
        body.append('<h2>未能核验</h2>')
        for u in unchecked:
            body.append(
                f'<div class="q"><div class="tag">{E(u["document"])} · {E(u["group"])}</div>'
                f'<h3>{E(u.get("title", ""))}</h3><p>{u.get("body", "")}</p></div>')

    # Rule coverage matrix & pass stats
    matrix_rows = []
    n_pass = 0
    n_applicable = 0
    for d in review["documents"]:
        for r in cr.rule_matrix(d, groups):
            if r[2] != "不适用":
                n_applicable += 1
                if r[2] == "通过":
                    n_pass += 1
            matrix_rows.append(
                f'<tr><td>{E(d["id"])}</td><td class="rid">{E(r[0])}</td><td>{E(r[1])}</td><td>{badge(r[2])}</td>'
                f'<td class="mtx">{E(r[3])}</td></tr>')
    grows = "".join(
        f'<tr><td>{E(d["id"])} · {E(d["name"])}</td><td class="rid">{E(g["group"])}</td>'
        f'<td>{E(gtitles.get(g["group"], ""))}</td><td>{badge(g["status"])}</td>'
        f'<td class="mtx">{E(g["note"])}</td></tr>'
        for d in review["documents"] for g in d["groups"])
    srows = "".join(
        f'<tr><td>{E(s["title"])}</td><td>{E(s.get("version", ""))}</td>'
        f'<td class="hash">{E((s.get("sha256") or "")[:24] or "—")}</td><td>{E(s["use"])}</td>'
        f'<td>{text_lines([s[k] for k in ("url", "path", "retrieved_at") if s.get(k)])}</td></tr>'
        for s in review["sources"])

    # Executive Verdict Banner
    if sev_counts["shall"] > 0:
        state_cls = "state-shall"
        state_label = f'⚠ 需修改 {sev_counts["shall"]} 处强制 shall 后提交'
    elif sev_counts["rec"] > 0:
        state_cls = "state-rec"
        state_label = f'⚡ 建议调整 {sev_counts["rec"]} 处后提交'
    elif sev_counts["ask"] > 0:
        state_cls = "state-ask"
        state_label = f'💬 有 {sev_counts["ask"]} 处技术点待作者确认'
    else:
        state_cls = "state-ok"
        state_label = "✓ 检查通过，可直接提交"

    verdict = text_lines(review.get("summary", ""))
    verdict_html = f'<div class="exec-summary"><strong>审查结论：</strong>{verdict}</div>' if verdict else ""

    exec_banner = f"""<section class="exec-banner {state_cls}">
  <div class="exec-top">
    <div class="exec-head">
      <div class="verdict-pill">{E(state_label)}</div>
      <h1>{E(content.get("title", ""))}</h1>
      <div class="sub">{markup(content.get("subtitle", ""))}</div>
    </div>
    <div class="kpi-row">
      <div class="kpi k-shall"><b>{sev_counts["shall"]}</b><span>强制 shall</span></div>
      <div class="kpi k-rec"><b>{sev_counts["rec"]}</b><span>建议调整</span></div>
      <div class="kpi k-ask"><b>{sev_counts["ask"]}</b><span>技术待讨论</span></div>
      <div class="kpi k-ok"><b>{n_pass}/{n_applicable}</b><span>适用规则通过</span></div>
    </div>
  </div>
  {verdict_html}
</section>"""

    # Default-open Interactive Fix Checklist
    quick = content.get("quick") or []
    checklist_html = ""
    if quick:
        qrows = []
        for idx, row in enumerate(quick, 1):
            fid = row.get("finding_id")
            ref = anchors.get(fid, row.get("ref"))
            sev = sev_by_fid.get(fid, "rec")
            sev_lbl, sev_cls = SEV_META[sev]
            chk_id = E(fid or f"row-{idx}")
            qrows.append(
                f'<tr class="chk-row" data-sev="{sev}">'
                f'<td><input type="checkbox" class="chk-cb" data-id="{chk_id}" aria-label="标记完成"></td>'
                f'<td><span class="sev-tag {sev_cls}">{E(sev_lbl)}</span></td>'
                f'<td>{E(row.get("where", ""))}</td>'
                f'<td>{markup(row.get("now", ""))}</td>'
                f'<td>{markup(row.get("to", ""))}</td>'
                f'<td><a href="#finding-{ref}">#{ref}</a></td></tr>'
            )
        checklist_html = f"""<section class="checklist-box">
  <div class="checklist-head">
    <h2>一页修稿清单（边改 Word 边打勾）</h2>
    <div class="flt-bar" role="group" aria-label="按严重度筛选">
      <button type="button" class="flt-btn active" data-filter="all">全部 ({len(quick)})</button>
      <button type="button" class="flt-btn" data-filter="shall">强制 shall ({sev_counts["shall"]})</button>
      <button type="button" class="flt-btn" data-filter="rec">建议 ({sev_counts["rec"]})</button>
      <button type="button" class="flt-btn" data-filter="ask">技术待讨论 ({sev_counts["ask"]})</button>
    </div>
  </div>
  <div class="tbl-wrap"><table class="chk-table">
    <thead><tr><th style="width:36px">完</th><th style="width:94px">性质</th><th style="width:155px">位置</th><th style="width:30%">现在</th><th>改成</th><th style="width:42px">#</th></tr></thead>
    <tbody>{"".join(qrows)}</tbody>
  </table></div>
</section>"""

    n_rules = len(matrix_rows)
    n_groups = sum(len(doc["groups"]) for doc in review["documents"])
    hb = next((s for s in review["sources"] if "handbook" in str(s.get("title", "")).lower()), None)
    hbsha = ""
    if hb and hb.get("sha256"):
        hbsha = f"（SHA-256 {E(hb['sha256'][:8])}\u2026{E(hb['sha256'][-5:])}）"

    sources_note = content.get("sources_note") or (
        "出报告前已重新核对原件哈希。\u201c通过\u201d只表示在本次可获得的证据范围内未发现问题。")
    appendix = [
        f'<details><summary>A. {n_groups} 个检查组的结果</summary><div class="tbl-wrap">'
        f'<table><tr><th>文稿</th><th style="width:44px">组</th><th style="width:170px">检查内容</th>'
        f'<th style="width:76px">结果</th><th>说明</th></tr>{grows}</table></div></details>',
        f'<details><summary>B. {n_rules} 条规则的完整覆盖矩阵</summary><div class="tbl-wrap">'
        f'<table><tr><th>文稿</th><th style="width:46px">规则</th><th style="width:52px">组</th>'
        f'<th style="width:76px">结果</th><th>依据 / 说明</th></tr>{"".join(matrix_rows)}</table>'
        f'</div></details>',
        f'<details><summary>C. 用到的资料、版本与哈希</summary><div class="tbl-wrap">'
        f'<table><tr><th style="width:30%">资料</th><th style="width:72px">版本</th>'
        f'<th style="width:150px">SHA-256（前 24 位）</th><th>用途</th><th>来源与核验时间</th></tr>{srows}</table>'
        f'<p class="note">{markup(sources_note)}</p></div></details>',
    ]

    foot_note = markup(content.get("footer_note") or "")
    report_key = hashlib.sha256(
        (str(content.get("title", "")) + "|" + ",".join(d.get("sha256", "")[:8] for d in review["documents"])).encode()
    ).hexdigest()[:12]

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(content.get("title", ""))}</title>
<style>{CSS}</style></head><body data-report-key="{report_key}"><main>

{exec_banner}

{checklist_html}

{chr(10).join(body)}

<h2>附录 · 审计与溯源</h2>
{chr(10).join(appendix)}

<footer>3gpp-cr-review v2 · R2 Handbook {E(review.get("handbook", ""))}{hbsha} · {len(review["documents"])} 份 CR · {n_groups} 个检查组 · {n_rules} 条规则{(" · " + foot_note) if foot_note else ""}</footer>
</main><script>{JS}</script></body></html>"""


def iter_diffs(item):
    """条目里的 diff：blocks 形式与旧式 diffs 字段都算。"""
    out = list(item.get("diffs") or [])
    for b in item.get("blocks") or []:
        if b.get("type") == "diff":
            out.append(b)
    return out


def render_card(n, it, catalog, sev=None):
    sev = sev or classify_severity(it)
    parts = []
    blocks = it.get("blocks")
    if blocks:
        for b in blocks:
            t = b.get("type")
            if t == "quote":
                parts.append(render_quote(b.get("rule", ""), b, catalog))
            elif t == "step":
                parts.append(f'<div class="step"><span>{E(b.get("label", ""))}</span>'
                             f'<p>{markup(b.get("html", ""))}</p></div>')
            elif t == "diff":
                parts.append(render_diff(b))
            elif t == "note":
                parts.append(f'<div class="note">{markup(b.get("text", ""))}</div>')
            elif t == "raw":
                parts.append(markup(b.get("html", "")))
    else:
        parts.extend(render_quote(q.get("rule", ""), q, catalog) for q in it.get("quotes") or [])
        parts.extend(f'<div class="step"><span>{E(s.get("label", ""))}</span>'
                     f'<p>{markup(s.get("html", ""))}</p></div>' for s in it.get("steps") or [])
        parts.extend(render_diff(d) for d in it.get("diffs") or [])
        if it.get("note"):
            parts.append(f'<div class="note">{markup(it["note"])}</div>')
    base_cls = E(it.get("class", "item"))
    return (f'<article class="card {base_cls} sev-card-{sev}" data-sev="{sev}" id="finding-{n}">'
            f'<div class="hd"><span class="num">{n}</span>'
            f'<span class="ttl">{E(it.get("title", ""))}</span></div>'
            f'<div class="meta"><span class="where">位置：{E(it.get("where", ""))}</span>'
            f'<span class="chip">{E(it.get("chip", ""))}</span></div>'
            f'{"".join(parts)}</article>')


# --------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="render_plain", description="大白话版 CR 审查报告 v2")
    ap.add_argument("mode", choices=["draft", "render"])
    ap.add_argument("--review", required=True, help="prepare 产出的 review.json")
    ap.add_argument("--content", help="render 模式：content.json")
    ap.add_argument("--out", required=True, help="draft 模式写 content.json；render 模式写 html")
    ap.add_argument("--title", help="draft 模式：报告标题")
    ap.add_argument("--rules", help="使用 prepare 时同一份规则表")
    ap.add_argument("--strict", action="store_true", help="render 模式：把风格警告也当作错误")
    a = ap.parse_args(argv)

    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass

    cr, catalog, groups = load_all(a.rules)

    destination = Path(a.out).resolve()
    protected = [a.review]
    if a.content:
        protected.append(a.content)
    rules_path = a.rules or os.path.join(REFERENCES_DIR, "rules.json")
    protected.extend([rules_path, cr.groups_path(rules_path)])
    if destination in {Path(x).resolve() for x in protected}:
        ap.error("--out 必须与输入及规则文件不同")
    review = cr.read_json(a.review)
    if destination in {Path(doc["path"]).resolve() for doc in review.get("documents", [])}:
        ap.error("--out 不能覆盖审查原件")
    if destination.suffix.lower() != (".json" if a.mode == "draft" else ".html"):
        ap.error("draft 需要 .json，render 需要 .html 输出")
    errors = cr.validate(review, catalog, groups)
    if errors:
        print("review.json 校验失败：", file=sys.stderr)
        for e in errors:
            print("  -", e, file=sys.stderr)
        return 1

    if a.mode == "draft":
        content = build_draft(review, catalog, groups, a.title)
        content["handbook"] = review.get("handbook", "")
        cr.write_json(destination, content)
        n_items = sum(len(s["items"]) for s in content["sections"])
        print(a.out)
        print(f"骨架：{n_items} 条（问题 {len(content['sections'][0]['items'])} / "
              f"技术点 {len(content['sections'][1]['items'])}），待确认 {len(content['unchecked'])} 项")
        print("下一步：按需要补充白话和逐字 diff（见 references/style.md）。")
        return 0

    if not a.content:
        print("render 模式需要 --content", file=sys.stderr)
        return 1
    content = cr.read_json(a.content)
    n_items = sum(len(s.get("items") or []) for s in content.get("sections") or [])
    errors, warnings = lint(content, review, n_items)
    for w in warnings:
        print("风格提示：", w, file=sys.stderr)
    if errors:
        print("风格检查失败：", file=sys.stderr)
        for e in errors:
            print("  -", e, file=sys.stderr)
        return 1
    if warnings and a.strict:
        print("--strict：把风格提示当作错误", file=sys.stderr)
        return 1

    if "handbook" not in content:
        content["handbook"] = review.get("handbook", "")
    html_text = render_html(content, review, catalog, groups, cr)
    cr.write_text(destination, html_text)
    print(a.out)
    print(f"条目 {n_items} · 待确认 {len(content.get('unchecked') or [])} · {len(html_text)} 字符")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
