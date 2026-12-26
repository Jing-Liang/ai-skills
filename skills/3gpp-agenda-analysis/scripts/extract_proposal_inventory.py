#!/usr/bin/env python3
"""Create a reviewable proposal inventory from prepared 3GPP Markdown sources.

The extractor deliberately produces candidates, not a completeness claim. Explicit
Proposal labels can be damaged by DOCX-to-Markdown conversion, and some company
positions are only numbered paragraphs or ordinary body text. Every document must
therefore receive a later semantic review, with missing implicit positions added to
the inventory before strict validation.
"""

from __future__ import annotations

import argparse
from difflib import SequenceMatcher
import hashlib
import json
import re
import unicodedata
from pathlib import Path


PROPOSAL_RE = re.compile(
    r"(?i)\bProposal\b\s*(?:#|No\.?\s*)?\s*"
    r"(?P<number>[A-Z]?\d+(?:[.\-]\d+)*(?:[A-Z])?)?\s*:?[ \t]*"
)
OTHER_LABEL_RE = re.compile(
    r"(?i)^\s*(?:[-+*]\s*)?(?:\[[^\]]+\])?[*_]*\s*"
    r"(?:Observation|Agreement|Conclusion)\b"
)
HEADING_RE = re.compile(r"^\s*#{1,6}\s+")
PLAIN_SECTION_HEADING_RE = re.compile(
    r"(?i)^\s*(?:\d+(?:\.\d+)*[.)]?\s*)?(?:conclusions?|background|introduction)\s*:?\s*$"
)
PLAIN_NUMBERED_TOPIC_RE = re.compile(
    r"(?i)^\s*\d+(?:\.\d+)*[.)]?\s+(?:on[- ]?demand|od-si|area[- ]specific|"
    r"system information|si\s+(?:update|validity|scheduling)|ntn|positioning|pws|"
    r"resolving|multi-frequency|rule-based|content of|scheduling of|references?)\b"
)
LIST_RE = re.compile(r"^\s*(?:[-+*]\s+|\d+[.)]\s+|[a-zA-Z][.)]\s+)")
SEMANTIC_HINT_RE = re.compile(
    r"(?i)\b(?:RAN2|shall|should|propose|recommend|support|agree|consider|"
    r"study|baseline|preference|can be|need to|needs to|is required)\b"
)
LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
HISTORICAL_RE = re.compile(
    r"(?i)(?:\bRAN2#\d+\b|\bR2-\d{7}\b|\bprevious\s+(?:meeting|discussion)|"
    r"\bpast\s+(?:meeting|agreement)|\bFLS\b|\[FL\d+\])"
)
HISTORICAL_HEADING_RE = re.compile(
    r"(?i)(?:background|previous|past|history|agreement|FLS|meeting result)"
)
CONCLUSION_HEADING_RE = re.compile(r"(?i)conclusions?")
TOC_LINK_RE = re.compile(r"(?i)^\s*(?:[-+*]\s*)?\[[^\]]*proposal[^\]]*\]\(#[^)]+\)\s*$")
SECTION_BULLET_RE = re.compile(
    r"(?i)^(?:\d+[.)]\s*)?(?:scenario\s*\d|for\s+(?:mt|mo)\s+service|ls\s+to\b|"
    r"multi-carrier\b|multi-orbit\b|cell\s+(?:selection|reselection)\b|"
    r"initial\s+access\b|random\s+access\b)"
)


def canonical(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("\u00a0", " ").replace("\u202f", " ")
    text = LINK_RE.sub(r"\1", text)
    text = text.replace("\\_", "_")
    text = text.replace("*", "").replace("`", "").replace("_", "")
    # Remove line-leading Markdown bullets, not subtraction/addition in formulas.
    text = re.sub(r"(?m)^[ \t]*[-+][ \t]+", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" |[]")


def source_fingerprint(manifest_path: Path) -> str:
    return hashlib.sha256(manifest_path.read_bytes()).hexdigest()


def normalized_number(number: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (number or "").lower())


def proposal_similarity(left: str, right: str) -> float:
    left_c = canonical(left).lower()
    right_c = canonical(right).lower()
    if not left_c or not right_c:
        return 0.0
    if left_c in right_c or right_c in left_c:
        return 1.0
    return SequenceMatcher(None, left_c, right_c).ratio()


def heading_context(lines: list[str], index: int) -> tuple[str, int]:
    for cursor in range(index, -1, -1):
        if HEADING_RE.match(lines[cursor]):
            return display_text(HEADING_RE.sub("", lines[cursor])), cursor + 1
        candidate = canonical(display_text(lines[cursor]))
        if PLAIN_SECTION_HEADING_RE.match(candidate):
            return candidate, cursor + 1
    return "", 0


def occurrence_role(lines: list[str], start: int, heading: str) -> str:
    if TOC_LINK_RE.match(lines[start]):
        return "toc"
    if CONCLUSION_HEADING_RE.search(heading):
        return "conclusion"
    return "body"


def historical_context(lines: list[str], start: int, heading: str) -> bool:
    if HISTORICAL_HEADING_RE.search(heading):
        return True
    line = lines[start]
    # Only classify from the Proposal occurrence itself. Nearby background text may
    # cite earlier meetings immediately before a new current-meeting Proposal and
    # must not contaminate that Proposal's attribution.
    return bool(
        HISTORICAL_RE.search(line)
        and re.search(r"(?i)\b(?:agreed|noted|from|at|in|according to)\b", line)
    )


def choose_canonical_occurrence(occurrences: list[dict]) -> dict:
    role_rank = {"body": 0, "conclusion": 1, "toc": 2}
    return sorted(
        occurrences,
        key=lambda item: (
            role_rank.get(item.get("location_role", "body"), 9),
            -len(canonical(item.get("proposal_text", ""))),
            item.get("line_start", 0),
        ),
    )[0]


def can_merge(candidate: dict, cluster: dict) -> bool:
    if candidate["suggested_source_kind"] != cluster["suggested_source_kind"]:
        return False
    left_number = normalized_number(candidate.get("number", ""))
    right_number = normalized_number(cluster.get("number", ""))
    if left_number and right_number and left_number != right_number:
        return False
    similarity = max(
        proposal_similarity(candidate["proposal_text"], occurrence["proposal_text"])
        for occurrence in cluster["occurrences"]
    )
    if canonical(candidate["proposal_text"]) == canonical(cluster["proposal_text"]):
        return True
    # Some conversions flatten body and Conclusion headings into plain text. A
    # repeated numbered Proposal can therefore look like two body occurrences.
    # Strong near-identity with the same number is sufficient to reconcile them.
    if left_number and right_number and left_number == right_number and similarity >= 0.90:
        return True
    # A Conclusion often shortens the body wording. Merge only when the labels agree
    # and one occurrence is a Conclusion/TOC copy, with containment or strong textual
    # similarity. This avoids merging separate unnumbered body statements.
    roles = {candidate["location_role"]} | {
        occurrence["location_role"] for occurrence in cluster["occurrences"]
    }
    return bool(left_number and right_number and roles & {"conclusion", "toc"} and similarity >= 0.58)


def proposal_match(line: str):
    match = PROPOSAL_RE.search(line)
    if not match:
        return None
    prefix = line[: match.start()]
    prefix = re.sub(r"(?i)FL\d+", "", prefix)
    prefix = re.sub(r"[\s|*_#>+\-\[\]().:\d]", "", prefix)
    return match if not prefix else None


def display_text(text: str) -> str:
    text = LINK_RE.sub(r"\1", text)
    text = re.sub(r"\]\(#[^)]+\)\s*$", "", text)
    text = text.replace("\\_", "_")
    text = text.strip()
    text = re.sub(r"^(?:[-+*]\s+)+", "", text)
    text = text.replace("*", "")
    text = re.sub(r"^\.\s*", "", text)
    text = text.strip("_")
    return text.strip(" |[]")


def title_like(text: str) -> bool:
    """A short label is a review hint, never a semantic completeness verdict."""
    return bool(text.strip() and len(text.split()) <= 12 and
                not re.search(r"[.!?;:\n]", text) and
                not SEMANTIC_HINT_RE.search(text))


def extract_block(lines: list[str], start: int) -> tuple[str, int, str]:
    match = proposal_match(lines[start])
    assert match is not None
    number = match.group("number") or ""
    raw_first = lines[start][match.end() :]
    first = display_text(raw_first)
    if not number:
        damaged_number = re.match(r"^\s*[-#]?\s*(\d+(?:[.\-]\d+)*)\s*:\s*", first)
        if damaged_number:
            number = damaged_number.group(1)
            first = first[damaged_number.end() :].lstrip()
    parts = [first] if canonical(first) else []
    first_is_title = title_like(first)
    structured_block = (
        not canonical(first)
        or first.rstrip().endswith(":")
        or bool(
            re.search(
                r"(?i)(?:e\.g\.?|the\s+following|as\s+follows|including)\s*[:.]?\s*$",
                first,
            )
        )
    )
    end = start
    saw_body = bool(parts)
    after_blank = False
    index = start + 1

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if proposal_match(line) or OTHER_LABEL_RE.match(line) or HEADING_RE.match(line):
            break
        if not stripped:
            after_blank = True
            index += 1
            continue

        is_list = bool(LIST_RE.match(line))
        is_bullet = bool(re.match(r"^\s*[-+*]\s+", line))
        is_numbered = bool(re.match(r"^\s*(?:\d+|[A-Za-z])[.)]\s+", line))
        is_indented = len(line) - len(line.lstrip()) >= 2
        is_short_emphasized_label = (
            stripped.startswith(("*", "_")) and len(canonical(stripped)) <= 90
        )
        # Some manuscripts use "Proposal 4a: <title>", then a separate bold
        # action paragraph. Keep that paragraph without swallowing the following
        # discussion or an unrelated bold section heading.
        title_continuation = (
            first_is_title and len(parts) == 1 and
            (stripped.startswith('**') and stripped.endswith('**') or
             stripped.startswith('__') and stripped.endswith('__')) and
            bool(SEMANTIC_HINT_RE.search(display_text(line)) or re.search(
                r'(?i)\b(?:provides?|determines?|reports?|predicts?|performs?|configures?)\b',
                display_text(line)))
        )
        if after_blank and saw_body:
            displayed = canonical(display_text(line))
            if PLAIN_SECTION_HEADING_RE.match(displayed) or (
                len(displayed) <= 120 and PLAIN_NUMBERED_TOPIC_RE.match(displayed)
            ):
                break
            if is_bullet and not structured_block and SECTION_BULLET_RE.match(displayed):
                break
            if not (
                is_bullet
                or title_continuation
                or (
                    structured_block
                    and (is_indented or is_numbered or is_short_emphasized_label)
                )
            ):
                break

        parts.append(display_text(line))
        saw_body = True
        after_blank = False
        end = index
        index += 1

    text = "\n".join(part for part in parts if canonical(part)).strip()
    return text, end, number


def position_records(analysis: dict) -> list[dict]:
    records = []
    for topic_index, topic in enumerate(analysis.get("topics", []), 1):
        for solution_index, solution in enumerate(topic.get("solutions", []), 1):
            containers = [("solution", solution.get("positions", []))]
            containers.extend(
                (f"sub-scheme-{scheme_index}", scheme.get("positions", []))
                for scheme_index, scheme in enumerate(solution.get("sub_schemes", []), 1)
            )
            for container, positions in containers:
                for position_index, position in enumerate(positions, 1):
                    records.append(
                        {
                            "position_id": position.get("position_id")
                            or f"legacy-{topic_index}-{solution_index}-{container}-{position_index}",
                            "tdoc": str(position.get("tdoc", "")).upper(),
                            "quote": str(position.get("proposal_quote", "")),
                        }
                    )
    return records


def build_audit(inventory: dict, analysis: dict) -> dict:
    positions = position_records(analysis)
    uncovered = []
    matched = 0
    for item in inventory["items"]:
        proposal = canonical(item.get("proposal_text", ""))
        matches = []
        if proposal:
            for position in positions:
                if position["tdoc"] != item["tdoc"]:
                    continue
                quote = canonical(position["quote"])
                if proposal == quote or (
                    min(len(proposal), len(quote)) >= 20
                    and (proposal in quote or quote in proposal)
                ):
                    matches.append(position["position_id"])
        if matches:
            matched += 1
        else:
            uncovered.append(
                {
                    "proposal_id": item["proposal_id"],
                    "tdoc": item["tdoc"],
                    "company": item["company"],
                    "label": item["label"],
                    "source_line_start": item["source_line_start"],
                    "proposal_text": item["proposal_text"],
                }
            )
    return {
        "audit_mode": "legacy-text-match",
        "note": (
            "Text matching covers explicit Proposal candidates only. It does not replace "
            "full-document semantic review for lost labels, numbered-only proposals, or body positions."
        ),
        "explicit_proposal_candidates": len(inventory["items"]),
        "text_matched_candidates": matched,
        "uncovered_explicit_candidates": len(uncovered),
        "uncovered": uncovered,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--analysis")
    parser.add_argument("--audit-report")
    args = parser.parse_args()

    manifest_path = Path(args.manifest).expanduser().resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    items = []
    document_reviews = []

    for doc in manifest.get("documents", []):
        tdoc = str(doc["tdoc"]).upper()
        company = str(doc.get("company", ""))
        source_path = Path(doc["clean_markdown"])
        lines = source_path.read_text(encoding="utf-8").splitlines()
        clusters = []
        hints = []
        historical_references = []

        for index, line in enumerate(lines):
            if proposal_match(line):
                proposal_text, end, number = extract_block(lines, index)
                key = canonical(proposal_text)
                if len(key) < 5:
                    continue
                heading, heading_line = heading_context(lines, index)
                location_role = occurrence_role(lines, index, heading)
                suggested_source_kind = (
                    "meeting-context"
                    if historical_context(lines, index, heading)
                    else "company-proposal"
                )
                occurrence = {
                    "line_start": index + 1,
                    "line_end": end + 1,
                    "section_heading": heading,
                    "section_heading_line": heading_line,
                    "location_role": location_role,
                    "proposal_text": proposal_text,
                }
                candidate = {
                    "number": number,
                    "proposal_text": proposal_text,
                    "location_role": location_role,
                    "suggested_source_kind": suggested_source_kind,
                    "occurrence": occurrence,
                }
                merged = False
                for cluster in clusters:
                    if can_merge(candidate, cluster):
                        cluster["occurrences"].append(occurrence)
                        canonical_occurrence = choose_canonical_occurrence(cluster["occurrences"])
                        cluster["proposal_text"] = canonical_occurrence["proposal_text"]
                        cluster["source_line_start"] = canonical_occurrence["line_start"]
                        cluster["source_line_end"] = canonical_occurrence["line_end"]
                        merged = True
                        break
                if not merged:
                    clusters.append(
                        {
                            "number": number,
                            "proposal_text": proposal_text,
                            "source_line_start": index + 1,
                            "source_line_end": end + 1,
                            "suggested_source_kind": suggested_source_kind,
                            "occurrences": [occurrence],
                        }
                    )

            elif re.search(r"(?i)\bProposal\s*(?:#|No\.?)?\s*[A-Z]?\d+", line) and HISTORICAL_RE.search(line):
                historical_references.append(
                    {
                        "line": index + 1,
                        "text": display_text(line),
                        "review_status": "pending",
                        "review_note_zh": "",
                    }
                )

            if LIST_RE.match(line) and SEMANTIC_HINT_RE.search(line) and not proposal_match(line):
                hints.append({"line": index + 1, "text": display_text(line)})

        company_ids = []
        meeting_context_ids = []
        for cluster_index, cluster in enumerate(clusters, 1):
            proposal_id = f"{tdoc}-P{cluster_index:03d}"
            occurrence_texts = {
                canonical(occurrence.get("proposal_text", ""))
                for occurrence in cluster["occurrences"]
            }
            item = {
                "proposal_id": proposal_id,
                "tdoc": tdoc,
                "company": company,
                "label": f"Proposal {cluster.get('number', '')}".strip(),
                "source_kind": cluster["suggested_source_kind"],
                "proposal_text": cluster["proposal_text"],
                "source_line_start": cluster["source_line_start"],
                "source_line_end": cluster["source_line_end"],
                "occurrences": cluster["occurrences"],
                "deduplication_status": (
                    "merged-identical-or-repeated"
                    if len(cluster["occurrences"]) > 1
                    else "single-occurrence"
                ),
                "variant_count": len(occurrence_texts),
                "review_status": "pending",
                "review_note_zh": "",
                "extraction_warnings": (
                    ["Title-like Proposal only; inspect the following source paragraphs before review."]
                    if title_like(cluster["proposal_text"]) else []
                ),
            }
            items.append(item)
            if item["source_kind"] == "meeting-context":
                meeting_context_ids.append(proposal_id)
            else:
                company_ids.append(proposal_id)

        document_reviews.append(
            {
                "tdoc": tdoc,
                "company": company,
                "semantic_review_status": "pending",
                "company_proposal_ids": company_ids,
                "implicit_position_ids": [],
                "meeting_context_ids": meeting_context_ids,
                "false_positive_ids": [],
                "numbered_position_hints": hints,
                "historical_proposal_references": historical_references,
                "review_note_zh": "",
            }
        )

    inventory = {
        "inventory_version": 2,
        "meeting": manifest.get("meeting", ""),
        "agenda": manifest.get("agenda", ""),
        "manifest_sha256": source_fingerprint(manifest_path),
        "warning": (
            "This is a candidate inventory. Read every source completely. Mark every document "
            "semantic_review_status=reviewed, confirm company-proposal versus meeting-context, "
            "and add exact implicit-position items for substantive numbered/body positions. "
            "Repeated body/Conclusion occurrences are merged, but semantic review remains required."
        ),
        "items": items,
        "document_reviews": document_reviews,
    }

    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Inventory: {output}")
    print(f"Reconciled Proposal candidates: {len(items)}")
    print(f"Documents pending semantic review: {len(document_reviews)}")

    if args.analysis:
        analysis = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
        audit = build_audit(inventory, analysis)
        audit_path = (
            Path(args.audit_report).expanduser().resolve()
            if args.audit_report
            else output.with_name("proposal-coverage-audit.json")
        )
        audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
        print(
            "Legacy audit: "
            f"{audit['text_matched_candidates']}/{audit['explicit_proposal_candidates']} "
            "explicit candidates text-matched; "
            f"{audit['uncovered_explicit_candidates']} require review"
        )
        print(f"Audit report: {audit_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
