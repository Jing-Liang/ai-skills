#!/usr/bin/env python3
"""Prepare a non-destructive analysis workspace from 3GPPHelper Markdown."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


TDOC_RE = re.compile(r"(R[123P]-\d{5,8})", re.IGNORECASE)
FILENAME_RE = re.compile(r"^(R[123P]-\d{5,8})(?:_(.*))?$", re.IGNORECASE)
DATA_IMAGE_RE = re.compile(r"!\[[^\]]*\]\(data:image/[^)]*\)", re.IGNORECASE)
LABEL_RE = re.compile(
    r"(?im)^\s*(?:[-*]\s*)?\*{0,3}(Observation|Proposal)\b"
    r"\s*(?:#|No\.?\s*)?\s*(\d+(?:[.\-]\d+)*[a-z]?)?"
)
HEADING_RE = re.compile(r"(?m)^(#{1,4})\s+(.+?)\s*$")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def metadata_value(text: str, label: str) -> str:
    pattern = re.compile(
        rf"(?im)^\s*\**{re.escape(label)}\**\s*:\s*(.+?)\s*$"
    )
    match = pattern.search(text)
    return match.group(1).strip(" *") if match else ""


def clean_markdown(text: str) -> str:
    text = text.replace("\ufeff", "").replace("\u200b", "")
    text = DATA_IMAGE_RE.sub("[embedded figure omitted from analysis copy]", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip() + "\n"


def choose_md_dir(agenda_folder: Path) -> Path:
    nested = agenda_folder / "md"
    if nested.is_dir() and any(nested.glob("*.md")):
        return nested
    if any(agenda_folder.glob("*.md")):
        return agenda_folder
    raise FileNotFoundError(
        f"No Markdown files found in {agenda_folder} or {nested}. "
        "Run 3GPPHelper agenda fetch --unzip --markdown first."
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--agenda-folder", required=True)
    parser.add_argument("--meeting", required=True)
    parser.add_argument("--agenda", required=True)
    parser.add_argument("--work-folder")
    args = parser.parse_args()

    agenda_folder = Path(args.agenda_folder).expanduser().resolve()
    if not agenda_folder.is_dir():
        print(f"Error: agenda folder does not exist: {agenda_folder}", file=sys.stderr)
        return 1

    try:
        md_dir = choose_md_dir(agenda_folder)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    work_folder = (
        Path(args.work_folder).expanduser().resolve()
        if args.work_folder
        else agenda_folder / "analysis-work"
    )
    sources_folder = work_folder / "sources"
    sources_folder.mkdir(parents=True, exist_ok=True)

    documents = []
    seen_ids = set()
    errors = []

    for source_path in sorted(md_dir.glob("*.md")):
        raw = source_path.read_text(encoding="utf-8", errors="replace")
        stem_match = FILENAME_RE.match(source_path.stem)
        content_match = TDOC_RE.search(raw)
        tdoc = ""
        company_from_name = ""
        if stem_match:
            tdoc = stem_match.group(1).upper()
            company_from_name = (stem_match.group(2) or "").strip(" _,")
        elif content_match:
            tdoc = content_match.group(1).upper()

        if not tdoc:
            errors.append(f"Cannot determine TDoc ID: {source_path.name}")
            continue
        if tdoc in seen_ids:
            errors.append(f"Duplicate TDoc ID {tdoc}: {source_path.name}")
            continue
        seen_ids.add(tdoc)

        cleaned = clean_markdown(raw)
        clean_path = sources_folder / f"{tdoc}.md"
        clean_path.write_text(cleaned, encoding="utf-8")

        labels = LABEL_RE.findall(cleaned)
        obs_hits = sum(1 for kind, _ in labels if kind.lower() == "observation")
        prop_hits = sum(1 for kind, _ in labels if kind.lower() == "proposal")
        headings = [m.group(2).strip() for m in HEADING_RE.finditer(cleaned)][:30]
        source_meta = metadata_value(cleaned, "Source")

        documents.append(
            {
                "tdoc": tdoc,
                "company": source_meta or company_from_name or "Unknown",
                "company_from_filename": company_from_name,
                "title": metadata_value(cleaned, "Title"),
                "agenda_item": metadata_value(cleaned, "Agenda Item") or args.agenda,
                "original_markdown": str(source_path),
                "clean_markdown": str(clean_path),
                "original_sha256": sha256_text(raw),
                "clean_sha256": sha256_text(cleaned),
                "characters": len(cleaned),
                "lines": cleaned.count("\n"),
                "explicit_observation_hits": obs_hits,
                "explicit_proposal_hits": prop_hits,
                "headings": headings,
            }
        )

    if errors:
        for error in errors:
            print(f"Error: {error}", file=sys.stderr)
        return 1
    if not documents:
        print("Error: no source documents prepared", file=sys.stderr)
        return 1

    manifest = {
        "manifest_version": 1,
        "meeting": args.meeting,
        "agenda": args.agenda,
        "agenda_folder": str(agenda_folder),
        "markdown_folder": str(md_dir),
        "work_folder": str(work_folder),
        "document_count": len(documents),
        "documents": documents,
        "warning": (
            "Explicit Observation/Proposal hit counts are navigation hints only. "
            "Conversion can remove labels or leave numbered-only positions. Read every "
            "clean Markdown file completely and complete proposal_inventory.json."
        ),
    }

    manifest_path = work_folder / "source_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    queue_lines = [
        f"# Review queue: {args.meeting} agenda {args.agenda}",
        "",
        "Read every source completely. Explicit labels, numbered-only statements, and "
        "ordinary body positions must all be reviewed; label counts are not coverage proof.",
        "",
    ]
    for index, doc in enumerate(documents, 1):
        queue_lines.extend(
            [
                f"## {index}. {doc['company']} ({doc['tdoc']})",
                f"- Title: {doc['title'] or '(not detected)'}",
                f"- Clean source: {doc['clean_markdown']}",
                f"- Explicit labels: Observation {doc['explicit_observation_hits']}; "
                f"Proposal {doc['explicit_proposal_hits']}",
                "",
            ]
        )
    (work_folder / "review_queue.md").write_text(
        "\n".join(queue_lines), encoding="utf-8"
    )

    print(f"Prepared {len(documents)} documents")
    print(f"Manifest: {manifest_path}")
    print(f"Clean sources: {sources_folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
