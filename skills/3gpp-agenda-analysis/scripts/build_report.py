#!/usr/bin/env python3
"""Build a Chinese-first evidence-grounded 3GPP agenda analysis DOCX."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    from docx import Document
    from docx.enum.section import WD_SECTION
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
except ImportError as exc:
    raise SystemExit(
        "python-docx is required. Use the bundled workspace Python runtime from the documents skill."
    ) from exc


BLUE = "2E74B5"
DARK_BLUE = "1F4D78"
INK = "0B2545"
MUTED = "5B6573"
LIGHT_BLUE = "E8EEF5"
LIGHT_GRAY = "F2F4F7"
CALLOUT = "F4F6F9"
WHITE = "FFFFFF"
FONT_NAME = "Noto Sans SC"
STATUS_ZH = {
    "used": "已采用",
    "reviewed-no-distinct-position": "已审阅，无独立观点",
    "unreadable": "无法可靠读取",
}
SOLUTION_STATUS_ZH = {
    "mainstream": "主流方向",
    "split": "存在分歧",
    "minority": "少数观点",
    "open": "尚待讨论",
}


def set_font(run, size=11, bold=False, color="000000", italic=False):
    # Named bilingual override: use one macOS-available font for both Latin and CJK
    # so Word and LibreOffice render the same glyphs. If unavailable, Word can
    # substitute another CJK-capable sans-serif font without changing the schema.
    run.font.name = FONT_NAME
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), FONT_NAME)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), FONT_NAME)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), FONT_NAME)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor.from_string(color)


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def set_table_geometry(table, widths):
    total = sum(widths)
    table.autofit = False
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(total))
    tbl_w.set(qn("w:type"), "dxa")
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement("w:" + edge)
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), "4")
        node.set(qn("w:color"), "D9D9D9")
        borders.append(node)
    tbl_ind = tbl_pr.find(qn("w:tblInd"))
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), "120")
    tbl_ind.set(qn("w:type"), "dxa")

    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)

    for row in table.rows:
        row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        tr_pr = row._tr.get_or_add_trPr()
        if tr_pr.find(qn("w:cantSplit")) is None:
            tr_pr.append(OxmlElement("w:cantSplit"))
        for idx, cell in enumerate(row.cells):
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(widths[idx]))
            tc_w.set(qn("w:type"), "dxa")


def paragraph_shading(paragraph, fill):
    """Compatibility hook: prose uses whitespace rather than shaded callout boxes."""
    return


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run()
    fld_char = OxmlElement("w:fldChar")
    fld_char.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.extend([fld_char, instr, fld_end])
    set_font(run, size=9, color=MUTED)


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Inches(0.375)
    p.paragraph_format.first_line_indent = Inches(-0.188)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    set_font(p.add_run(text), size=11)
    return p


def display_quote(text):
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    return text.replace("\\_", "_").replace("*", "").replace("`", "")


def add_labeled_quote(doc, label, quote, indent=0.25, muted=False):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(indent)
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    set_font(p.add_run(label), size=9.5 if muted else 10.5, bold=True, color=DARK_BLUE)
    if "original" in label.lower():
        quote = display_quote(quote)
    set_font(p.add_run(quote), size=9.5 if muted else 10.5, color=MUTED if muted else "000000")
    return p


def add_plain_quote(doc, quote, indent=0.25):
    """Render exact source text without an inline label that can hang at page breaks."""
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(indent)
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.right_indent = Inches(0)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.keep_together = True
    set_font(p.add_run(quote), size=10.5, color="000000")
    return p


def add_position(doc, position, inventory_map):
    mapped_items = [
        inventory_map.get(str(proposal_id), {})
        for proposal_id in position.get("proposal_ids", [])
    ]
    kinds = {item.get("source_kind") for item in mapped_items if item}
    is_implicit = kinds == {"implicit-position"}
    p = doc.add_paragraph()
    bookmark = "src_" + str(position.get("position_id", "")).replace("-", "_")
    import hashlib
    bookmark_id = str(int(hashlib.sha256(bookmark.encode()).hexdigest()[:7], 16))
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), bookmark_id)
    start.set(qn("w:name"), bookmark)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), bookmark_id)
    p._p.append(start)
    p._p.append(end)
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = is_implicit
    if not is_implicit:
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.first_line_indent = Inches(-0.25)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.keep_together = True
    set_font(
        p.add_run(
            f"{position.get('company', '')} ({position.get('tdoc', '')})"
            + "｜"
            
            + " " + ", ".join(str(i.get("label", "")) for i in mapped_items)
        ),
        size=11,
        bold=True,
        color=INK,
    )
    if is_implicit:
        add_labeled_quote(
            doc,
            "正文观点（简述）：",
            position.get("brief_position_zh", ""),
        )
        if position.get("body_quote"):
            add_labeled_quote(
                doc,
                "Body evidence (original): ",
                position.get("body_quote", ""),
                indent=0.45,
                muted=True,
            )
    else:
        p.add_run().add_break()
        set_font(
            p.add_run(position.get("proposal_quote", "")),
            size=10.5,
            color="000000",
        )
    for evidence in position.get("evidence_quotes", []):
        evidence_type = evidence.get("type", "Body")
        add_labeled_quote(
            doc,
            f"Evidence (original, {evidence_type}): ",
            evidence.get("quote", ""),
            indent=0.45,
            muted=True,
        )
    if position.get("reason_zh"):
        limited = position.get("reason_status") == "limited"
        add_labeled_quote(doc, "技术理由（原文依据不足）：" if limited else "技术理由（据原文归纳）：",
                          position["reason_zh"], indent=0.45)
    if position.get("analysis_note_zh"):
        add_labeled_quote(
            doc,
            "分析：",
            position["analysis_note_zh"],
            indent=0.45,
            muted=False,
        )


def add_positions(doc, positions, inventory_map):
    for position in positions:
        add_position(doc, position, inventory_map)


def company_refs_text(option):
    refs = []
    for item in option.get("company_refs", []):
        company = str(item.get("company", "")).strip()
        tdoc = str(item.get("tdoc", "")).strip()
        if company and tdoc:
            stance = {"propose": "提出", "support": "支持", "oppose": "反对",
                      "conditional": "有条件支持", "study": "建议研究", "unclear": "立场未明", "reserve": "保留意见"}.get(item.get("stance"), "")
            condition = f"；条件：{item['condition_zh']}" if item.get("condition_zh") else ""
            refs.append(f"{company} ({tdoc})｜{stance}{condition} [{item.get('label') or item.get('position_id', '')}]")
        elif company or tdoc:
            refs.append(company or tdoc)
    return "\n".join(refs)


def add_option_matrix(doc, solution, solution_index):
    options = solution.get("option_rows", [])
    if not options:
        positions = solution.get("positions", [])
        options = [
            {
                "option_zh": solution.get("solution_zh", ""),
                "mechanism_zh": solution.get("summary_zh", ""),
                "company_refs": [
                    {"company": p.get("company", ""), "tdoc": p.get("tdoc", "")}
                    for p in positions
                ],
            }
        ]

    if solution.get("decision_question_zh"):
        add_labeled_quote(doc, "待决问题：", solution["decision_question_zh"], indent=0)
    if solution.get("comparison_zh"):
        add_labeled_quote(doc, "机制比较（分析归纳）：", solution["comparison_zh"], indent=0)
    table = doc.add_table(rows=1, cols=4)
    table.style = "Table Grid"
    for idx, text in enumerate(("Option", "技术路径", "核心机制或差异", "相关公司（TDoc）")):
        table.rows[0].cells[idx].text = text
    for option_index, option in enumerate(options):
        cells = table.add_row().cells
        cells[0].text = chr(65 + option_index)
        cells[1].text = option.get("option_zh", "")
        cells[2].text = option.get("mechanism_zh", "")
        cells[3].text = ""
        for ri, ref in enumerate(option.get("company_refs", [])):
            link_p = cells[3].paragraphs[0] if ri == 0 else cells[3].add_paragraph()
            label = ref.get("label") or ref.get("position_id", "")
            stance = {"propose": "提出", "support": "支持", "oppose": "反对", "conditional": "有条件支持", "study": "建议研究", "unclear": "立场未明", "reserve": "保留意见"}.get(ref.get("stance"), "")
            display = f"{ref.get('company', '')} ({ref.get('tdoc', '')}) {stance} [{label}]"
            link = OxmlElement("w:hyperlink")
            link.set(qn("w:anchor"), "src_" + ref.get("position_id", "").replace("-", "_"))
            run = OxmlElement("w:r")
            rpr = OxmlElement("w:rPr")
            for tag, value in (("color", "226E74"), ("sz", "17")):
                node = OxmlElement("w:" + tag)
                node.set(qn("w:val"), value)
                rpr.append(node)
            run.append(rpr)
            text = OxmlElement("w:t")
            text.text = display
            run.append(text)
            link.append(run)
            link_p._p.append(link)
            if ref.get("condition_zh"):
                set_font(link_p.add_run("；条件：" + ref["condition_zh"]), size=8.5)
        if option_index % 2:
            for cell in cells:
                set_cell_shading(cell, "F7F9FC")
    set_table_geometry(table, [900, 1980, 3280, 3200])
    style_table_text(
        table,
        header_fill=LIGHT_BLUE,
        body_size=8.7,
        paragraph_after=1,
        line_spacing=1.05,
    )

    if solution.get("option_relation_zh"):
        add_labeled_quote(doc, "方案关系：", solution["option_relation_zh"], indent=0)
    if solution.get("status_basis_zh") and not solution["status_basis_zh"].startswith("仅表示当前已下载"):
        add_labeled_quote(doc, "判断依据：", solution["status_basis_zh"], indent=0, muted=True)
    if solution.get("option_relation_zh"):
        return
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(5)
    set_font(
        p.add_run("注：Option 表示本决策点下的技术路径，可能互斥，也可能组合使用。"),
        size=8.5,
        color=MUTED,
    )


def style_table_text(
    table,
    header_fill=LIGHT_BLUE,
    body_size=9,
    paragraph_after=2,
    line_spacing=1.05,
):
    set_repeat_table_header(table.rows[0])
    for row_index, row in enumerate(table.rows):
        for cell in row.cells:
            if row_index == 0:
                set_cell_shading(cell, header_fill)
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(paragraph_after)
                paragraph.paragraph_format.line_spacing = line_spacing
                for run in paragraph.runs:
                    set_font(
                        run,
                        size=body_size,
                        bold=row_index == 0,
                        color=INK if row_index == 0 else "000000",
                    )


def configure_document(doc):
    doc.settings.odd_and_even_pages_header_footer = False
    section = doc.sections[0]
    section.different_first_page_header_footer = False
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    title_style = doc.styles["Title"]
    for border in list(title_style._element.iter(qn("w:pBdr"))):
        border.getparent().remove(border)
    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), FONT_NAME)
    normal._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), FONT_NAME)
    normal._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), FONT_NAME)
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    for name, size, color, before, after in (
        ("Heading 1", 16, "000000", 18, 10),
        ("Heading 2", 13, "000000", 14, 7),
        ("Heading 3", 12, "000000", 10, 5),
    ):
        style = doc.styles[name]
        style.font.name = FONT_NAME
        style._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), FONT_NAME)
        style._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), FONT_NAME)
        style._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), FONT_NAME)
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--proposal-inventory", required=True)
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    inventory = json.loads(Path(args.proposal_inventory).read_text(encoding="utf-8"))
    inventory_map = {
        str(item.get("proposal_id", "")): item for item in inventory.get("items", [])
    }
    analysis = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as validation_dir:
        subprocess.run([sys.executable, str(Path(__file__).with_name("validate_analysis.py")),
                        "--manifest", args.manifest, "--proposal-inventory", args.proposal_inventory,
                        "--analysis", args.analysis, "--report", str(Path(validation_dir) / "validation.json")],
                       check=True, stdout=subprocess.DEVNULL)
    doc = Document()
    configure_document(doc)
    section = doc.sections[0]

    # A running header is deliberately omitted. Word and LibreOffice disagree
    # on odd/even header inheritance; a clean header-free page is deterministic.
    add_page_number(section.footer.paragraphs[0])

    title = doc.add_paragraph(style="Title")
    title.paragraph_format.space_before = Pt(10)
    title.paragraph_format.space_after = Pt(4)
    set_font(title.add_run(analysis.get("report_title_zh", "3GPP 文稿分析")), size=22, bold=True, color="000000")
    subtitle = doc.add_paragraph()
    subtitle.paragraph_format.space_after = Pt(12)
    subtitle_text = analysis.get("agenda_title_en") or "Evidence-grounded contribution analysis"
    set_font(subtitle.add_run(subtitle_text), size=12, color="000000", italic=False)

    meta = doc.add_paragraph()
    meta.paragraph_format.space_after = Pt(10)
    set_font(
        meta.add_run(
            f"会议：{analysis.get('meeting', '')}    Agenda：{analysis.get('agenda', '')}    "
            f"来源文稿：{manifest.get('document_count', 0)} 篇"
        ),
        size=10,
        color=MUTED,
    )

    if analysis.get("opening_note_zh"):
        add_labeled_quote(doc, "阅读范围：", analysis["opening_note_zh"], indent=0)
    lead = doc.add_paragraph()
    lead.paragraph_format.left_indent = Inches(0.08)
    lead.paragraph_format.right_indent = Inches(0.08)
    lead.paragraph_format.space_before = Pt(2)
    lead.paragraph_format.space_after = Pt(12)
    paragraph_shading(lead, CALLOUT)
    set_font(lead.add_run("正文结构："), size=10, bold=True, color=DARK_BLUE)
    set_font(
        lead.add_run(
            "每个主题先给摘要，再比较技术路径、机制和公司立场；点击表内公司与原编号可跳转至后部原文及理由。"
        ),
        size=10,
    )

    evidence_appendix = analysis.get("evidence_placement") == "appendix"
    for topic_index, topic in enumerate(analysis.get("topics", []), 1):
        title_text = f"{topic_index}. {topic.get('topic_zh', '')}"
        if topic.get("topic_en"):
            title_text += f" ({topic['topic_en']})"
        doc.add_heading(title_text, level=1)
        if topic.get("overview_zh"):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.08)
            p.paragraph_format.right_indent = Inches(0.08)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(10)
            paragraph_shading(p, "EDF4FA")
            set_font(p.add_run("本技术点摘要："), size=10.5, bold=True, color=DARK_BLUE)
            set_font(p.add_run(topic["overview_zh"]), size=10.5)

        for solution_index, solution in enumerate(topic.get("solutions", []), 1):
            solution_title = f"决策点 {solution_index}：{solution.get('solution_zh', '')}"
            if solution.get("solution_en"):
                solution_title += f" ({solution['solution_en']})"
            doc.add_heading(solution_title, level=2)
            add_option_matrix(doc, solution, solution_index)

            if not evidence_appendix:
                source_heading = doc.add_paragraph()
                source_heading.paragraph_format.space_before = Pt(6)
                source_heading.paragraph_format.space_after = Pt(1)
                source_heading.paragraph_format.keep_with_next = True
                set_font(source_heading.add_run("相关文稿原文"), size=10.5, bold=True, color=DARK_BLUE)
    
                if solution.get("sub_schemes"):
                    for scheme_index, scheme in enumerate(solution["sub_schemes"], 1):
                        scheme_title = f"{solution_index}{chr(96 + scheme_index)}. {scheme.get('scheme_zh', '')}"
                        if scheme.get("scheme_en"):
                            scheme_title += f" ({scheme['scheme_en']})"
                        doc.add_heading(scheme_title, level=3)
                        add_positions(doc, scheme.get("positions", []), inventory_map)
                else:
                    add_positions(doc, solution.get("positions", []), inventory_map)

        conclusion = topic.get("conclusion_zh")
        if conclusion:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.08)
            p.paragraph_format.right_indent = Inches(0.08)
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(10)
            paragraph_shading(p, LIGHT_GRAY)
            set_font(p.add_run("综合判断："), size=10.5, bold=True, color=DARK_BLUE)
            set_font(p.add_run(conclusion), size=10.5)

        if analysis.get("include_notes"):
            doc.add_heading("我的笔记", level=2)
            add_labeled_quote(doc, "", "（在此补充个人观点、会议进展或待确认问题。）", indent=0, muted=True)
            for _ in range(2):
                doc.add_paragraph()

    if evidence_appendix:
        doc.add_heading("原文与技术理由", level=1)
        for ti, topic in enumerate(analysis.get("topics", []), 1):
            doc.add_heading(f"{ti} {topic.get('topic_zh', '')}", level=2)
            for si, solution in enumerate(topic.get("solutions", []), 1):
                primary = list(solution.get("positions", []))
                for scheme in solution.get("sub_schemes", []):
                    primary.extend(scheme.get("positions", []))
                if not primary:
                    continue
                doc.add_heading(f"{ti}.{si} {solution.get('solution_zh', '')}", level=3)
                add_positions(doc, primary, inventory_map)

    doc.add_heading("附录 A：技术背景与分析口径", level=1)
    baseline = analysis.get("baseline_check", {})
    add_labeled_quote(doc, "规范基线核查：", f"{baseline.get('status', '')}｜{baseline.get('note_zh', '')}", indent=0)
    for ref in baseline.get("references", []):
        add_labeled_quote(doc, "基线来源：", ref, indent=0)
    if analysis.get("limitations_zh"):
        add_labeled_quote(doc, "材料及分析局限：", analysis["limitations_zh"], indent=0)

    for text in analysis.get("background_zh", []):
        p = doc.add_paragraph()
        set_font(p.add_run(text), size=10.5)
    p = doc.add_paragraph()
    set_font(p.add_run("生成与证据口径："), size=10.5, bold=True, color=DARK_BLUE)
    set_font(
        p.add_run(
            "逐篇读取来源文稿后，按独立设计问题聚类。公司 Proposal、Observation 或正文证据保持英文原文；"
            "中文摘要、Option 归类和综合判断属于分析归纳。公司立场不等同于 RAN2 meeting agreement。"
        ),
        size=10.5,
    )

    doc.add_heading("附录 B：分析归纳的后续核查点", level=1)
    p = doc.add_paragraph()
    paragraph_shading(p, "FFF8E8")
    set_font(p.add_run("性质说明："), size=10, bold=True, color="7A5A00")
    set_font(
        p.add_run(
            "以下内容不是会议原文或正式结论，而是从各文稿明确提出的限制、依赖条件、trade-off 和未定参数中归纳出的后续核查点。"
        ),
        size=10,
    )
    for topic in analysis.get("topics", []):
        if topic.get("open_issues_zh"):
            doc.add_heading(topic.get("topic_zh", ""), level=2)
            for item in topic["open_issues_zh"]:
                add_bullet(doc, item)

    if analysis.get("meeting_evidence"):
        doc.add_heading("附录 C：会议结论与 FLS/Chair-note 证据", level=1)
        for item in analysis["meeting_evidence"]:
            p = doc.add_paragraph()
            set_font(
                p.add_run(
                    f"{item.get('source_type', 'Meeting source')} | "
                    f"{item.get('title', '')} ({item.get('tdoc', '')})"
                ),
                size=11,
                bold=True,
                color=INK,
            )
            add_labeled_quote(doc, "Meeting evidence (original): ", item.get("quote", ""))
            if item.get("interpretation_zh"):
                add_labeled_quote(doc, "说明：", item["interpretation_zh"], indent=0.45)

    appendix_letter = "D" if analysis.get("meeting_evidence") else "C"
    doc.add_heading(f"附录 {appendix_letter}：Proposal 与文稿覆盖审计", level=1)
    p = doc.add_paragraph()
    historical_reference_count = sum(
        len(review.get("historical_proposal_references", []))
        for review in inventory.get("document_reviews", [])
    )
    set_font(
        p.add_run(
            "本表同时核对逐篇语义审阅和逐 Proposal 使用情况；正文与 Conclusion 的重复仅计一次，"
            "历史会议引用不计入公司 Proposal。只有本篇所有已确认的公司 Proposal 和正文观点均进入正文，"
            f"才可标记为已采用。本 agenda 另识别并排除了 {historical_reference_count} 处历史 Proposal 引用。"
        ),
        size=10,
        color=MUTED,
    )
    doc_map = {d["tdoc"].upper(): d for d in manifest.get("documents", [])}
    proposal_items = {
        str(item.get("proposal_id", "")): item
        for item in inventory.get("items", [])
        if item.get("source_kind")
        in {"company-proposal", "explicit-proposal", "implicit-position"}
    }
    used_proposal_ids = set()
    for topic in analysis.get("topics", []):
        for solution in topic.get("solutions", []):
            for position in solution.get("positions", []):
                used_proposal_ids.update(str(value) for value in position.get("proposal_ids", []))
            for scheme in solution.get("sub_schemes", []):
                for position in scheme.get("positions", []):
                    used_proposal_ids.update(
                        str(value) for value in position.get("proposal_ids", [])
                    )
    for item in analysis.get("meeting_evidence", []):
        used_proposal_ids.update(str(value) for value in item.get("proposal_ids", []))

    inventory_by_tdoc = {}
    for proposal_id, item in proposal_items.items():
        tdoc = str(item.get("tdoc", "")).upper()
        inventory_by_tdoc.setdefault(tdoc, set()).add(proposal_id)

    table = doc.add_table(rows=1, cols=6)
    table.style = "Table Grid"
    for idx, text in enumerate(
        ("TDoc", "公司", "公司 Proposal", "正文观点", "状态", "说明")
    ):
        table.rows[0].cells[idx].text = text
    for item in analysis.get("document_coverage", []):
        tdoc = str(item.get("tdoc", "")).upper()
        cells = table.add_row().cells
        cells[0].text = tdoc
        cells[1].text = doc_map.get(tdoc, {}).get("company", "")
        expected = inventory_by_tdoc.get(tdoc, set())
        expected_company = {
            proposal_id
            for proposal_id in expected
            if proposal_items[proposal_id].get("source_kind")
            in {"company-proposal", "explicit-proposal"}
        }
        expected_implicit = expected - expected_company
        used_company = expected_company & used_proposal_ids
        used_implicit = expected_implicit & used_proposal_ids
        cells[2].text = f"{len(used_company)}/{len(expected_company)}"
        cells[3].text = f"{len(used_implicit)}/{len(expected_implicit)}"
        cells[4].text = STATUS_ZH.get(item.get("status"), item.get("status", ""))
        cells[5].text = item.get("note_zh", "")
        if item.get("status") == "unreadable":
            set_cell_shading(cells[4], "FCE8E6")
        if expected_company - used_company:
            set_cell_shading(cells[2], "FCE8E6")
        if expected_implicit - used_implicit:
            set_cell_shading(cells[3], "FCE8E6")
    set_table_geometry(table, [1200, 1800, 1250, 1100, 1350, 2660])
    for row in table.rows:
        for cell in row.cells:
            set_cell_margins(cell, top=45, bottom=45)
    style_table_text(
        table,
        header_fill=LIGHT_GRAY,
        body_size=8.2,
        paragraph_after=0,
        line_spacing=1.0,
    )

    doc.save(output)
    print(f"Saved: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
