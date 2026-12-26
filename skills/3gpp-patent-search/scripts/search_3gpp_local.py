#!/usr/bin/env python3
"""Search local 3GPP text extracts and rank likely relevant passages."""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_KEYWORDS: list[str] = []


def query_terms(query: str) -> list[str]:
    quoted = re.findall(r'"([^"]+)"', query)
    free = [part for part in re.split(r"[^A-Za-z0-9/.-]+", query) if len(part) >= 3]
    terms = DEFAULT_KEYWORDS + quoted + free
    seen: set[str] = set()
    unique: list[str] = []
    for term in terms:
        key = term.lower()
        if key not in seen:
            seen.add(key)
            unique.append(term)
    return unique


def score_line(line: str, terms: list[str]) -> tuple[int, list[str]]:
    lower = line.lower()
    hits = [term for term in terms if term.lower() in lower]
    score = sum(4 if " " in term else 1 for term in hits)
    return score, hits


def search_file(path: Path, terms: list[str], context: int) -> list[dict]:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []

    results: list[dict] = []
    for idx, line in enumerate(lines, 1):
        score, hits = score_line(line, terms)
        if score <= 0:
            continue
        start = max(1, idx - context)
        end = min(len(lines), idx + context)
        snippet = "\n".join(f"{line_no}: {lines[line_no - 1].strip()}" for line_no in range(start, end + 1))
        results.append(
            {
                "file": str(path),
                "line": idx,
                "score": score,
                "matched_terms": hits,
                "text": line.strip()[:1000],
                "context": snippet[:4000]
            }
        )
    return results


def write_markdown(results: list[dict], out: Path, query: str) -> None:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for result in results:
        grouped[result["file"]].append(result)

    lines = [
        f"# 3GPP Local Search Hits",
        "",
        f"- Query: `{query}`",
        f"- Generated: {datetime.now(timezone.utc).isoformat()}",
        f"- Files with hits: {len(grouped)}",
        "",
    ]
    for file, hits in sorted(grouped.items(), key=lambda item: -max(hit["score"] for hit in item[1])):
        lines.append(f"## {file}")
        for hit in sorted(hits, key=lambda item: (-item["score"], item["line"]))[:12]:
            terms = ", ".join(hit["matched_terms"][:8])
            lines.append(f"- line {hit['line']}, score {hit['score']}, terms: {terms}")
            lines.append("")
            lines.append("```text")
            lines.append(hit["context"])
            lines.append("```")
            lines.append("")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", required=True)
    parser.add_argument("--root", action="append", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("data/processed/ran2_local_hits.json"))
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--context", type=int, default=2)
    args = parser.parse_args()

    terms = query_terms(args.query)
    files: list[Path] = []
    for root in args.root:
        if root.is_file():
            files.append(root)
        elif root.exists():
            files.extend(sorted(root.rglob("*.txt")))

    results: list[dict] = []
    for file in files:
        results.extend(search_file(file, terms, args.context))

    results = sorted(results, key=lambda item: (-item["score"], item["file"], item["line"]))[: args.limit]
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "query": args.query,
        "terms": terms,
        "searched_files": len(files),
        "results": results
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.markdown:
        write_markdown(results, args.markdown, args.query)
    print(args.out)


if __name__ == "__main__":
    main()
