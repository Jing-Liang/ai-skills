#!/usr/bin/env python3
"""Render a 3GPP/patent Markdown report as a readable sidebar HTML page."""

from __future__ import annotations

import argparse
import html as html_lib
import re
import sys
from datetime import datetime
from pathlib import Path

try:
    import markdown
except ImportError as exc:  # pragma: no cover - environment guard
    raise SystemExit(
        "Missing Python package 'markdown'. Install it or use another Markdown renderer."
    ) from exc


CSS = r"""
:root {
  color-scheme: light;
  --ink: #172026;
  --muted: #5f6b73;
  --line: #dce4e8;
  --paper: #fbfcfb;
  --panel: #ffffff;
  --cyan: #0f7b82;
  --blue: #265c9a;
  --shadow: 0 18px 48px rgba(29, 47, 57, .10);
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  color: var(--ink);
  background: var(--paper);
  font: 16px/1.72 -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}
a { color: var(--blue); text-decoration-thickness: .08em; text-underline-offset: .18em; }
.shell { display: grid; grid-template-columns: 312px minmax(0, 1fr); min-height: 100vh; }
.sidebar {
  position: sticky;
  top: 0;
  align-self: start;
  height: 100vh;
  overflow: auto;
  padding: 28px 22px;
  border-right: 1px solid var(--line);
  background: #f3f7f6;
}
.brand { font-size: 12px; letter-spacing: .12em; text-transform: uppercase; color: var(--cyan); font-weight: 800; }
.sidebar h2 { margin: 10px 0 18px; font-size: 21px; line-height: 1.25; }
.meta-box { display: grid; gap: 10px; margin: 0 0 22px; padding: 14px; border: 1px solid var(--line); background: rgba(255,255,255,.72); border-radius: 8px; }
.meta-box span { display: block; color: var(--muted); font-size: 12px; }
.meta-box strong { display: block; font-size: 13px; line-height: 1.45; }
.toc { display: grid; gap: 4px; padding-bottom: 24px; }
.toc-link { display: block; padding: 6px 8px; border-radius: 6px; color: #27343a; text-decoration: none; font-size: 13px; line-height: 1.35; }
.toc-link:hover { background: #e4eeee; color: #0d5e65; }
.toc-l3 { padding-left: 22px; color: var(--muted); }
.content { min-width: 0; }
.hero {
  padding: 54px clamp(22px, 5vw, 70px) 30px;
  border-bottom: 1px solid var(--line);
  background: linear-gradient(180deg, #ffffff 0%, #f8fbfa 100%);
}
.kicker { color: var(--cyan); font-weight: 800; letter-spacing: .08em; text-transform: uppercase; font-size: 12px; }
h1 { margin: 8px 0 10px; font-size: clamp(34px, 5vw, 54px); line-height: 1.08; letter-spacing: 0; }
.article { max-width: 1220px; padding: 34px clamp(22px, 5vw, 70px) 72px; }
.article > h1:first-child { display: none; }
h2 { margin: 44px 0 12px; padding-top: 10px; font-size: 28px; line-height: 1.25; border-top: 1px solid var(--line); }
h3 { margin: 30px 0 10px; font-size: 20px; line-height: 1.35; color: #21323a; }
h4 { margin: 22px 0 8px; font-size: 17px; color: #2f4148; }
p { margin: 12px 0; }
ol, ul { margin: 12px 0 18px; padding-left: 1.35rem; }
li { margin: 6px 0; }
strong { color: #0d5961; }
code { padding: 2px 5px; border: 1px solid #d9e3e7; border-radius: 5px; background: #f5f8f8; color: #20333a; font-family: "SFMono-Regular", Consolas, "Liberation Mono", monospace; font-size: .92em; }
blockquote { margin: 18px 0; padding: 12px 16px; border-left: 4px solid var(--cyan); background: #f5f9f8; color: #33444a; }
.table-wrap { width: 100%; overflow-x: auto; margin: 18px 0 28px; border: 1px solid var(--line); border-radius: 8px; background: #fff; box-shadow: 0 10px 24px rgba(29, 47, 57, .06); }
table { width: 100%; min-width: 980px; border-collapse: collapse; font-size: 13px; line-height: 1.5; }
th, td { padding: 9px 10px; border: 1px solid #e1e8eb; vertical-align: top; }
th { position: sticky; top: 0; z-index: 1; background: #edf5f4; color: #17343a; text-align: left; font-weight: 800; }
tr:nth-child(even) td { background: #fbfdfc; }
.footer { margin-top: 48px; padding-top: 18px; border-top: 1px solid var(--line); color: var(--muted); font-size: 13px; }
@media (max-width: 980px) {
  .shell { grid-template-columns: 1fr; }
  .sidebar { position: relative; height: auto; border-right: 0; border-bottom: 1px solid var(--line); }
}
@media (max-width: 640px) {
  body { font-size: 15px; }
  .hero { padding-top: 34px; }
  h1 { font-size: 32px; }
  h2 { font-size: 23px; }
  .article { padding-left: 18px; padding-right: 18px; }
}
@media print {
  .shell { display: block; }
  .sidebar { display: none; }
  .hero { padding: 20px 0; }
  .article { max-width: none; padding: 0; }
  .table-wrap { overflow: visible; box-shadow: none; }
  table { min-width: 0; font-size: 10px; }
  a { color: inherit; }
}
"""


def first_markdown_heading(text: str) -> str:
    match = re.search(r"^#\s+(.+)$", text, flags=re.M)
    return match.group(1).strip() if match else "Markdown HTML Report"


def metadata_value(text: str, label: str) -> str | None:
    match = re.search(rf"^{re.escape(label)}[：:]\s*(.+?)(?:\n\n|\Z)", text, flags=re.S | re.M)
    if not match:
        return None
    return " ".join(match.group(1).split())


def strip_article_metadata(body: str) -> str:
    body = re.sub(r"<p>生成时间[：:].*?</p>\n?", "", body, count=1, flags=re.S)
    body = re.sub(r"<p>检索主题[：:].*?</p>\n?", "", body, count=1, flags=re.S)
    return body


def table_wrap(body: str) -> str:
    return re.sub(
        r"(<table\b[^>]*>.*?</table>)",
        r'<div class="table-wrap">\1</div>',
        body,
        flags=re.S | re.I,
    )


def toc_links(body: str) -> list[tuple[int, str, str]]:
    items: list[tuple[int, str, str]] = []
    for match in re.finditer(r'<h([23]) id="([^"]+)">(.*?)</h\1>', body, flags=re.S | re.I):
        level = int(match.group(1))
        heading_id = match.group(2)
        label = re.sub(r"<[^>]+>", "", match.group(3))
        items.append((level, heading_id, html_lib.unescape(label).strip()))
    return items


def render(src: Path, out: Path) -> dict[str, int | str | bool]:
    text = src.read_text(encoding="utf-8")
    title = first_markdown_heading(text)
    generated_at = metadata_value(text, "生成时间") or datetime.now().strftime("%Y-%m-%d")
    topic = metadata_value(text, "检索主题") or title

    body = markdown.markdown(
        text,
        extensions=["extra", "toc", "sane_lists"],
        extension_configs={"toc": {"permalink": False}},
        output_format="html5",
    )
    body = strip_article_metadata(body)
    body = table_wrap(body)

    toc = "\n".join(
        f'<a class="toc-link toc-l{level}" href="#{html_lib.escape(heading_id)}">{html_lib.escape(label)}</a>'
        for level, heading_id, label in toc_links(body)
    )

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html_lib.escape(title)}</title>
<style>
{CSS}
</style>
</head>
<body>
<div class="shell">
  <aside class="sidebar">
    <div class="brand">MD HTML Report</div>
    <h2>{html_lib.escape(title)}</h2>
    <div class="meta-box">
      <div><span>生成时间</span><strong>{html_lib.escape(generated_at)}</strong></div>
      <div><span>检索主题</span><strong>{html_lib.escape(topic)}</strong></div>
    </div>
    <nav class="toc" aria-label="目录">{toc}</nav>
  </aside>
  <main class="content">
    <section class="hero">
      <div class="kicker">Markdown HTML Report</div>
      <h1>{html_lib.escape(title)}</h1>
    </section>
    <article class="article">
{body}
      <p class="footer">由 3gpp-patent-ran2-search skill 的 Markdown-to-HTML 路线生成；源文件：{html_lib.escape(str(src))}</p>
    </article>
  </main>
</div>
</body>
</html>
"""

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")

    topic_count = html.count(topic) if topic else 0
    table_count = len(re.findall(r"<table\b", html, flags=re.I))
    wrapper_count = len(re.findall(r'<div class="table-wrap">', html))
    toc_count = len(re.findall(r'class="toc-link', html))
    return {
        "output": str(out),
        "sidebar": '<aside class="sidebar">' in html,
        "toc_links": toc_count,
        "tables": table_count,
        "table_wrappers": wrapper_count,
        "topic_count": topic_count,
        "has_hero_cards": '<div class="insights">' in html,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Markdown report path")
    parser.add_argument("--out", type=Path, help="Output HTML path")
    args = parser.parse_args(argv)

    src = args.source.expanduser().resolve()
    if not src.exists():
        raise SystemExit(f"Source file not found: {src}")
    out = args.out.expanduser().resolve() if args.out else src.with_suffix(".html")

    result = render(src, out)
    for key, value in result.items():
        print(f"{key}: {value}")
    if result["tables"] != result["table_wrappers"]:
        raise SystemExit("Verification failed: table wrapper count does not match table count")
    if result["has_hero_cards"]:
        raise SystemExit("Verification failed: hero summary cards should not be generated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
