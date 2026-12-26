#!/usr/bin/env python3
"""Validate analysis structure, Proposal-level coverage, and source quotations."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter

from validate_quality import validate_quality
from pathlib import Path


ALLOWED_COVERAGE = {"used", "reviewed-no-distinct-position", "unreadable"}
ALLOWED_STATUS = {"mainstream", "split", "minority", "open"}
ALLOWED_SOURCE_KIND = {
    "company-proposal",
    "explicit-proposal",
    "implicit-position",
    "meeting-context",
    "false-positive",
}
COMPANY_PROPOSAL_KINDS = {"company-proposal", "explicit-proposal"}


def canonical(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("\u00a0", " ").replace("\u202f", " ")
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = text.replace("\\_", "_")
    # Ignore Markdown emphasis markers while preserving wording and punctuation.
    text = text.replace("*", "").replace("`", "")
    # Remove actual line-leading list markers, preserving arithmetic operators.
    text = re.sub(r"(?m)^[ \t]*[-+][ \t]+", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" |[]")


def iter_positions(analysis: dict):
    for topic_index, topic in enumerate(analysis.get("topics", []), 1):
        for solution_index, solution in enumerate(topic.get("solutions", []), 1):
            for position in solution.get("positions", []):
                yield topic_index, solution_index, "solution", position
            for scheme_index, scheme in enumerate(solution.get("sub_schemes", []), 1):
                for position in scheme.get("positions", []):
                    yield topic_index, solution_index, f"sub-scheme {scheme_index}", position


def quote_matches_item(quote: str, item_text: str) -> bool:
    quote_c = canonical(quote)
    item_c = canonical(item_text)
    if not quote_c or not item_c:
        return False
    return quote_c == item_c



def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--proposal-inventory", required=True)
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    inventory = json.loads(Path(args.proposal_inventory).read_text(encoding="utf-8"))
    analysis = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    docs = {doc["tdoc"].upper(): doc for doc in manifest.get("documents", [])}
    source_cache = {
        tdoc: canonical(Path(doc["clean_markdown"]).read_text(encoding="utf-8"))
        for tdoc, doc in docs.items()
    }

    errors = []
    warnings = []
    quote_count = 0
    used_ids = set()
    assignment_keys = []
    position_id_counts = Counter()
    used_proposal_ids = Counter()
    position_used_ids = Counter()
    meeting_used_ids = Counter()

    inventory_items = inventory.get("items", [])
    proposal_id_counts = Counter(
        str(item.get("proposal_id", "")).strip() for item in inventory_items
    )
    item_map = {
        str(item.get("proposal_id", "")).strip(): item
        for item in inventory_items
        if str(item.get("proposal_id", "")).strip()
    }

    for proposal_id, count in proposal_id_counts.items():
        if not proposal_id:
            errors.append("Proposal inventory contains an item without proposal_id")
        elif count > 1:
            errors.append(f"Duplicate proposal_id: {proposal_id}")

    for field in ("meeting", "agenda", "report_title_zh"):
        if not analysis.get(field):
            errors.append(f"Missing top-level field: {field}")
    if not isinstance(analysis.get("background_zh"), list):
        errors.append("background_zh must be a list")
    if not isinstance(analysis.get("executive_summary_zh"), list):
        errors.append("executive_summary_zh must be a list")
    if not analysis.get("topics"):
        errors.append("topics must contain at least one topic")

    if analysis.get("schema_version") != 2:
        errors.append("schema_version must be 2; migrate legacy reports using references/analysis-schema.md")

    for topic_index, topic in enumerate(analysis.get("topics", []), 1):
        if not topic.get("topic_zh"):
            errors.append(f"Topic {topic_index}: missing topic_zh")
        if not str(topic.get("overview_zh", "")).strip():
            errors.append(f"Topic {topic_index}: missing overview_zh")
        if not str(topic.get("conclusion_zh", "")).strip():
            errors.append(f"Topic {topic_index}: missing conclusion_zh")
        if not topic.get("solutions"):
            warnings.append(f"Topic {topic_index}: no solutions")
        for solution_index, solution in enumerate(topic.get("solutions", []), 1):
            status = solution.get("status", "open")
            if status not in ALLOWED_STATUS:
                errors.append(
                    f"Topic {topic_index} solution {solution_index}: invalid status {status}"
                )
            option_rows = solution.get("option_rows", [])
            if not option_rows:
                errors.append(
                    f"Topic {topic_index} solution {solution_index}: option_rows must not be empty"
                )
                continue
            option_ref_ids = set()
            for option_index, option in enumerate(option_rows, 1):
                option_prefix = (
                    f"Topic {topic_index} solution {solution_index} option {option_index}"
                )
                if not str(option.get("option_zh", "")).strip():
                    errors.append(f"{option_prefix}: missing option_zh")
                if not str(option.get("mechanism_zh", "")).strip():
                    errors.append(f"{option_prefix}: missing mechanism_zh")
                refs = option.get("company_refs", [])
                if not refs:
                    warnings.append(f"{option_prefix}: no company_refs")
                for ref_index, ref in enumerate(refs, 1):
                    tdoc = str(ref.get("tdoc", "")).upper()
                    company = str(ref.get("company", "")).strip()
                    if tdoc not in docs:
                        errors.append(
                            f"{option_prefix} ref {ref_index}: unknown TDoc {tdoc or '(missing)'}"
                        )
                    if not company:
                        errors.append(f"{option_prefix} ref {ref_index}: missing company")
                    option_ref_ids.add(tdoc)
            position_tdocs = {
                str(position.get("tdoc", "")).upper()
                for position in solution.get("positions", [])
            }
            for scheme in solution.get("sub_schemes", []):
                position_tdocs.update(
                    str(position.get("tdoc", "")).upper()
                    for position in scheme.get("positions", [])
                )
            missing_option_refs = sorted(position_tdocs - option_ref_ids)
            if missing_option_refs:
                errors.append(
                    f"Topic {topic_index} solution {solution_index}: positions missing from option_rows: "
                    + ", ".join(missing_option_refs)
                )

    for topic_index, solution_index, container, position in iter_positions(analysis):
        prefix = f"Topic {topic_index} solution {solution_index} {container}"
        position_id = str(position.get("position_id", "")).strip()
        tdoc = str(position.get("tdoc", "")).upper()
        company = str(position.get("company", "")).strip()
        proposal = str(position.get("proposal_quote", "")).strip()
        body_quote = str(position.get("body_quote", "")).strip()
        brief_position_zh = str(position.get("brief_position_zh", "")).strip()
        proposal_ids = [str(value).strip() for value in position.get("proposal_ids", [])]

        if not position_id:
            errors.append(f"{prefix} {tdoc}: missing position_id")
        else:
            position_id_counts[position_id] += 1
        if not proposal_ids:
            errors.append(f"{prefix} {tdoc}: proposal_ids must not be empty")
        mapped_kinds = set()
        for proposal_id in proposal_ids:
            item = item_map.get(proposal_id)
            if not item:
                errors.append(f"{prefix} {tdoc}: unknown proposal_id {proposal_id}")
                continue
            if str(item.get("tdoc", "")).upper() != tdoc:
                errors.append(
                    f"{prefix} {tdoc}: proposal_id {proposal_id} belongs to {item.get('tdoc')}"
                )
            if company != str(item.get("company", "")).strip():
                errors.append(f"{prefix} {tdoc}: company differs from inventory for {proposal_id}")
            kind = item.get("source_kind")
            mapped_kinds.add(kind)
            if kind in COMPANY_PROPOSAL_KINDS:
                if not quote_matches_item(proposal, str(item.get("proposal_text", ""))):
                    errors.append(
                        f"{prefix} {tdoc}: proposal_quote does not match inventory item {proposal_id}"
                    )
            elif kind == "implicit-position":
                if not brief_position_zh:
                    errors.append(
                        f"{prefix} {tdoc}: implicit position requires brief_position_zh"
                    )
                if not quote_matches_item(body_quote, str(item.get("proposal_text", ""))):
                    errors.append(
                        f"{prefix} {tdoc}: body_quote does not match implicit item {proposal_id}"
                    )
            else:
                errors.append(
                    f"{prefix} {tdoc}: {proposal_id} ({kind}) cannot be used as a company position"
                )
            used_proposal_ids[proposal_id] += 1
            position_used_ids[proposal_id] += 1

        if len(mapped_kinds) > 1:
            errors.append(f"{prefix} {tdoc}: one position mixes different source kinds")

        if tdoc not in docs:
            errors.append(f"{prefix}: unknown TDoc {tdoc or '(missing)'}")
            continue
        if not company:
            errors.append(f"{prefix} {tdoc}: missing company")
        is_implicit = mapped_kinds == {"implicit-position"}
        source_quote = body_quote if is_implicit else proposal
        source_label = "body_quote" if is_implicit else "proposal_quote"
        minimum_length = 10 if is_implicit else 20
        if len(canonical(source_quote)) < minimum_length:
            errors.append(f"{prefix} {tdoc}: {source_label} is missing or too short")
        elif canonical(source_quote) not in source_cache[tdoc]:
            errors.append(f"{prefix} {tdoc}: {source_label} not found in source")
        else:
            quote_count += 1
        used_ids.add(tdoc)
        assignment_keys.append((tdoc, canonical(source_quote)))

        evidence_quotes = position.get("evidence_quotes", [])
        for evidence_index, evidence in enumerate(evidence_quotes, 1):
            quote = str(evidence.get("quote", "")).strip()
            evidence_type = str(evidence.get("type", "")).strip()
            if not evidence_type:
                errors.append(f"{prefix} {tdoc} evidence {evidence_index}: missing type")
            if len(canonical(quote)) < 20:
                errors.append(f"{prefix} {tdoc} evidence {evidence_index}: quote too short")
            elif canonical(quote) not in source_cache[tdoc]:
                errors.append(
                    f"{prefix} {tdoc} evidence {evidence_index}: quote not found in source"
                )
            else:
                quote_count += 1

    for position_id, count in position_id_counts.items():
        if count > 1:
            errors.append(f"Duplicate position_id: {position_id}")

    duplicates = [key for key, count in Counter(assignment_keys).items() if count > 1]
    for tdoc, proposal in duplicates:
        errors.append(f"Duplicate Proposal assignment: {tdoc} | {proposal[:100]}")

    for index, item in enumerate(analysis.get("meeting_evidence", []), 1):
        tdoc = str(item.get("tdoc", "")).upper()
        quote = str(item.get("quote", "")).strip()
        for proposal_id in item.get("proposal_ids", []):
            proposal_id = str(proposal_id).strip()
            if proposal_id not in item_map:
                errors.append(f"Meeting evidence {index}: unknown proposal_id {proposal_id}")
            else:
                if str(item_map[proposal_id].get("tdoc", "")).upper() != tdoc:
                    errors.append(f"Meeting evidence {index}: {proposal_id} belongs to another TDoc")
                if item_map[proposal_id].get("source_kind") != "meeting-context":
                    errors.append(
                        f"Meeting evidence {index}: {proposal_id} is not meeting-context"
                    )
                used_proposal_ids[proposal_id] += 1
                meeting_used_ids[proposal_id] += 1
        if tdoc not in docs:
            errors.append(f"Meeting evidence {index}: unknown TDoc {tdoc or '(missing)'}")
        elif len(canonical(quote)) < 20:
            errors.append(f"Meeting evidence {index} {tdoc}: quote missing or too short")
        elif canonical(quote) not in source_cache[tdoc]:
            errors.append(f"Meeting evidence {index} {tdoc}: quote not found in source")
        else:
            quote_count += 1

    # Proposal inventory integrity and semantic-review gate.
    review_records = inventory.get("document_reviews", [])
    review_ids = [str(item.get("tdoc", "")).upper() for item in review_records]
    review_map = {str(item.get("tdoc", "")).upper(): item for item in review_records}
    for tdoc, count in Counter(review_ids).items():
        if count > 1:
            errors.append(f"Duplicate document review: {tdoc}")
    missing_reviews = sorted(set(docs) - set(review_ids))
    if missing_reviews:
        errors.append("Missing semantic document reviews: " + ", ".join(missing_reviews))
    for tdoc, review in review_map.items():
        if tdoc not in docs:
            errors.append(f"Semantic review references unknown TDoc: {tdoc}")
        if review.get("semantic_review_status") != "reviewed":
            errors.append(f"{tdoc}: semantic_review_status must be reviewed")
        company_ids = set(str(value) for value in review.get("company_proposal_ids", []))
        # inventory v1 compatibility: old generated files used explicit_proposal_ids.
        company_ids.update(str(value) for value in review.get("explicit_proposal_ids", []))
        actual_company_ids = {
            proposal_id
            for proposal_id, item in item_map.items()
            if str(item.get("tdoc", "")).upper() == tdoc
            and item.get("source_kind") in COMPANY_PROPOSAL_KINDS
        }
        if company_ids != actual_company_ids:
            errors.append(
                f"{tdoc}: company_proposal_ids do not match reviewed company proposals"
            )
        implicit_ids = set(str(value) for value in review.get("implicit_position_ids", []))
        actual_implicit_ids = {
            proposal_id
            for proposal_id, item in item_map.items()
            if str(item.get("tdoc", "")).upper() == tdoc
            and item.get("source_kind") == "implicit-position"
        }
        if implicit_ids != actual_implicit_ids:
            errors.append(
                f"{tdoc}: implicit_position_ids do not match reviewed implicit-position items"
            )
        context_ids = set(str(value) for value in review.get("meeting_context_ids", []))
        actual_context_ids = {
            proposal_id
            for proposal_id, item in item_map.items()
            if str(item.get("tdoc", "")).upper() == tdoc
            and item.get("source_kind") == "meeting-context"
        }
        if context_ids != actual_context_ids:
            errors.append(f"{tdoc}: meeting_context_ids do not match meeting-context items")
        false_ids = set(str(value) for value in review.get("false_positive_ids", []))
        actual_false_ids = {
            proposal_id
            for proposal_id, item in item_map.items()
            if str(item.get("tdoc", "")).upper() == tdoc
            and item.get("source_kind") == "false-positive"
        }
        if false_ids != actual_false_ids:
            errors.append(f"{tdoc}: false_positive_ids do not match false-positive items")
        for reference_index, reference in enumerate(
            review.get("historical_proposal_references", []), 1
        ):
            reference_text = str(reference.get("text", "")).strip()
            if reference.get("review_status") != "reviewed":
                errors.append(
                    f"{tdoc}: historical Proposal reference {reference_index} must be reviewed"
                )
            if not str(reference.get("review_note_zh", "")).strip():
                errors.append(
                    f"{tdoc}: historical Proposal reference {reference_index} requires review_note_zh"
                )
            if len(canonical(reference_text)) < 10 or canonical(reference_text) not in source_cache[tdoc]:
                errors.append(
                    f"{tdoc}: historical Proposal reference {reference_index} not found in source"
                )

    required_proposal_ids = set()
    required_by_tdoc = {tdoc: set() for tdoc in docs}
    for index, item in enumerate(inventory_items, 1):
        proposal_id = str(item.get("proposal_id", "")).strip()
        tdoc = str(item.get("tdoc", "")).upper()
        kind = item.get("source_kind")
        proposal_text = str(item.get("proposal_text", "")).strip()
        if tdoc not in docs:
            errors.append(f"Inventory item {index}: unknown TDoc {tdoc or '(missing)'}")
            continue
        if kind not in ALLOWED_SOURCE_KIND:
            errors.append(f"Inventory item {proposal_id}: invalid source_kind {kind}")
        if item.get("review_status") != "reviewed":
            errors.append(f"Inventory item {proposal_id}: review_status must be reviewed")
        if len(canonical(proposal_text)) < 10:
            errors.append(f"Inventory item {proposal_id}: proposal_text is missing or too short")
        elif canonical(proposal_text) not in source_cache[tdoc]:
            errors.append(f"Inventory item {proposal_id}: proposal_text not found in source")
        if kind in {"false-positive", "meeting-context"}:
            if not str(item.get("review_note_zh", "")).strip():
                errors.append(
                    f"Inventory item {proposal_id}: {kind} requires review_note_zh"
                )
            if kind == "false-positive" and used_proposal_ids.get(proposal_id):
                errors.append(f"Inventory item {proposal_id}: false-positive is used in analysis")
            continue
        if kind in COMPANY_PROPOSAL_KINDS | {"implicit-position"}:
            required_proposal_ids.add(proposal_id)
            required_by_tdoc[tdoc].add(proposal_id)

    missing_proposals = sorted(required_proposal_ids - set(used_proposal_ids))
    for proposal_id in missing_proposals:
        item = item_map[proposal_id]
        errors.append(
            f"Uncovered Proposal {proposal_id}: {item.get('tdoc')} | "
            f"{canonical(item.get('proposal_text', ''))[:140]}"
        )
    for proposal_id, count in used_proposal_ids.items():
        if count > 1:
            errors.append(f"Proposal {proposal_id} is assigned {count} times; expected exactly once")

    coverage = analysis.get("document_coverage", [])
    coverage_ids = []
    coverage_map = {}
    for index, item in enumerate(coverage, 1):
        tdoc = str(item.get("tdoc", "")).upper()
        status = item.get("status")
        note = str(item.get("note_zh", "")).strip()
        coverage_ids.append(tdoc)
        coverage_map[tdoc] = status
        if tdoc not in docs:
            errors.append(f"Coverage {index}: unknown TDoc {tdoc or '(missing)'}")
        if status not in ALLOWED_COVERAGE:
            errors.append(f"Coverage {index} {tdoc}: invalid status {status}")
        if status != "used" and not note:
            errors.append(f"Coverage {index} {tdoc}: note_zh required for status {status}")

    for tdoc, count in Counter(coverage_ids).items():
        if count > 1:
            errors.append(f"Duplicate coverage record: {tdoc}")
    missing_coverage = sorted(set(docs) - set(coverage_ids))
    if missing_coverage:
        errors.append("Missing coverage: " + ", ".join(missing_coverage))
    for tdoc in sorted(used_ids):
        if coverage_map.get(tdoc) != "used":
            errors.append(f"{tdoc}: appears in positions but coverage status is not used")
    for tdoc, status in coverage_map.items():
        used_for_tdoc = {
            proposal_id
            for proposal_id in used_proposal_ids
            if str(item_map.get(proposal_id, {}).get("tdoc", "")).upper() == tdoc
        }
        missing_for_tdoc = required_by_tdoc.get(tdoc, set()) - used_for_tdoc
        if status == "used" and missing_for_tdoc:
            errors.append(
                f"{tdoc}: coverage says used but {len(missing_for_tdoc)} Proposal(s) are uncovered"
            )
        if status == "used" and tdoc not in used_ids:
            errors.append(f"{tdoc}: coverage says used but no Proposal position exists")
        if status == "reviewed-no-distinct-position" and required_by_tdoc.get(tdoc):
            errors.append(
                f"{tdoc}: reviewed-no-distinct-position is invalid because Proposal items exist"
            )

    quality_errors, quality_warnings = validate_quality(analysis, docs, canonical)
    errors.extend(quality_errors)
    warnings.extend(quality_warnings)

    report = {
        "schema_version": analysis.get("schema_version"),
        "validation_scope": "Structural integrity and source traceability only; technical correctness requires semantic review.",
        "ok": not errors,
        "documents": len(docs),
        "semantically_reviewed_documents": sum(
            1
            for item in review_records
            if item.get("semantic_review_status") == "reviewed"
        ),
        "used_documents": len(used_ids),
        "proposal_inventory_items": len(inventory_items),
        "company_proposals": sum(
            1 for item in inventory_items if item.get("source_kind") in COMPANY_PROPOSAL_KINDS
        ),
        "implicit_positions": sum(
            1 for item in inventory_items if item.get("source_kind") == "implicit-position"
        ),
        "meeting_context_items": sum(
            1 for item in inventory_items if item.get("source_kind") == "meeting-context"
        ),
        "false_positive_items": sum(
            1 for item in inventory_items if item.get("source_kind") == "false-positive"
        ),
        "historical_proposal_references": sum(
            len(review.get("historical_proposal_references", []))
            for review in review_records
        ),
        "required_proposals": len(required_proposal_ids),
        "used_proposals": len(required_proposal_ids & set(used_proposal_ids)),
        "missing_proposals": len(missing_proposals),
        "topics": len(analysis.get("topics", [])),
        "solutions": sum(len(t.get("solutions", [])) for t in analysis.get("topics", [])),
        "options": sum(
            len(solution.get("option_rows", []))
            for topic in analysis.get("topics", [])
            for solution in topic.get("solutions", [])
        ),
        "validated_source_quotes": quote_count,
        "errors": errors,
        "warnings": warnings,
    }
    Path(args.report).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
