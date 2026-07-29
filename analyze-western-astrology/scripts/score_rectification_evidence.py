#!/usr/bin/env python3
"""Score the quality of optional birth-time rectification evidence.

This script does not calculate charts or choose a birth time. It only applies the
evidence-quality weights documented in references/intake-and-rectification.md.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


CATEGORY_WEIGHTS = {
    "time_source": 20.0,
    "career_education": 10.0,
    "relationship": 10.0,
    "relocation": 8.0,
    "health": 8.0,
    "family": 7.0,
    "finance_legal_status": 12.0,
    "event_context": 15.0,
    "recurring_theme": 7.0,
    "appearance_personality": 3.0,
}

DATE_FACTORS = {"day": 1.0, "month": 0.8, "year": 0.5, "age": 0.25}
CLARITY_FACTORS = {"clear": 1.0, "turning_point": 0.7, "subjective": 0.4}
SOURCE_FACTORS = {"record": 1.0, "clear_memory": 0.8, "reported_or_estimated": 0.5}
EVENT_CATEGORIES = {
    "career_education",
    "relationship",
    "relocation",
    "health",
    "family",
    "finance_legal_status",
}


def factor(table: dict[str, float], value: Any, field: str) -> float:
    try:
        return table[str(value)]
    except KeyError as exc:
        allowed = ", ".join(table)
        raise ValueError(f"invalid {field}={value!r}; expected one of: {allowed}") from exc


def score_item(item: dict[str, Any]) -> dict[str, Any]:
    category = str(item.get("category", ""))
    if category not in CATEGORY_WEIGHTS:
        allowed = ", ".join(CATEGORY_WEIGHTS)
        raise ValueError(f"invalid category={category!r}; expected one of: {allowed}")

    date_factor = factor(DATE_FACTORS, item.get("date_precision", "age"), "date_precision")
    clarity_factor = factor(CLARITY_FACTORS, item.get("clarity", "subjective"), "clarity")
    source_factor = factor(SOURCE_FACTORS, item.get("source", "reported_or_estimated"), "source")
    effective = CATEGORY_WEIGHTS[category] * date_factor * clarity_factor * source_factor
    return {
        **item,
        "base_weight": CATEGORY_WEIGHTS[category],
        "date_factor": date_factor,
        "clarity_factor": clarity_factor,
        "source_factor": source_factor,
        "effective_weight": round(effective, 4),
    }


def summarize(items: list[dict[str, Any]]) -> dict[str, Any]:
    scored = [score_item(item) for item in items]
    event_items = [item for item in scored if item["category"] in EVENT_CATEGORIES]
    event_domains = sorted({item["category"] for item in event_items})
    event_count = len(event_items)

    if event_count < 3:
        readiness = "sensitivity_check_only"
    elif event_count < 5:
        readiness = "low_confidence_screening"
    elif event_count < 8 or len(event_domains) < 4:
        readiness = "formal_rectification_possible"
    else:
        readiness = "full_cross_validation_possible"

    return {
        "items": scored,
        "total_effective_weight": round(sum(item["effective_weight"] for item in scored), 4),
        "event_count": event_count,
        "event_domains": event_domains,
        "readiness": readiness,
        "note": "This evaluates evidence quality only; it is not a chart calculation or scientific confidence score.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON file containing a list or {'items': [...]} object")
    parser.add_argument("--output", type=Path, help="Optional UTF-8 JSON output path")
    args = parser.parse_args()

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    items = payload if isinstance(payload, list) else payload.get("items")
    if not isinstance(items, list):
        raise ValueError("input must be a list or an object with an 'items' list")

    result = summarize(items)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
