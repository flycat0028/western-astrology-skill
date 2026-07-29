#!/usr/bin/env python3
"""Validate and normalize the session-level chart-data.json contract."""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "1.0"
CHART_TYPES = {"natal", "solar_return", "lunar_return", "transit", "synastry"}
SOURCE_KINDS = {"software", "screenshot", "user_export", "ephemeris"}
STATUSES = {"PASS", "PARTIAL", "BLOCKED", "FAIL"}
SERVICES = {"natal", "annual", "monthly", "daily", "custom"}
FORBIDDEN_TOP_LEVEL = {
    "user_context",
    "life_events",
    "career_status",
    "relationship_status",
    "trauma_history",
    "feedback_log",
}


def parse_datetime(value: Any, field: str, errors: list[str]) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{field} must be a non-empty ISO 8601 datetime")
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        errors.append(f"{field} must be an ISO 8601 datetime")
        return None
    if parsed.tzinfo is None:
        errors.append(f"{field} must include a UTC offset")
        return None
    return parsed


def parse_date(value: Any, field: str, errors: list[str]) -> date | None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{field} must be a non-empty ISO date")
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        errors.append(f"{field} must be an ISO date")
        return None


def require_list(value: Any, field: str, errors: list[str]) -> list[Any]:
    if not isinstance(value, list):
        errors.append(f"{field} must be a list")
        return []
    return value


def validate_chart(chart: Any, index: int, errors: list[str], warnings: list[str]) -> str | None:
    prefix = f"charts[{index}]"
    if not isinstance(chart, dict):
        errors.append(f"{prefix} must be an object")
        return None
    chart_id = str(chart.get("chart_id", "")).strip()
    if not chart_id:
        errors.append(f"{prefix}.chart_id is required")
    chart_type = str(chart.get("chart_type", ""))
    if chart_type not in CHART_TYPES:
        errors.append(f"{prefix}.chart_type must be one of {sorted(CHART_TYPES)}")
    if not str(chart.get("house_system", "")).strip():
        errors.append(f"{prefix}.house_system is required")
    if chart.get("zodiac") not in {"tropical", "sidereal"}:
        errors.append(f"{prefix}.zodiac must be tropical or sidereal")
    if not str(chart.get("location", "")).strip():
        errors.append(f"{prefix}.location is required")
    if chart_type in {"natal", "solar_return", "lunar_return"}:
        parse_datetime(chart.get("event_time"), f"{prefix}.event_time", errors)
    parse_datetime(chart.get("retrieved_at"), f"{prefix}.retrieved_at", errors)

    valid_from = valid_until = None
    if chart_type in {"solar_return", "lunar_return"}:
        valid_from = parse_datetime(chart.get("valid_from"), f"{prefix}.valid_from", errors)
        valid_until = parse_datetime(chart.get("valid_until"), f"{prefix}.valid_until", errors)
    elif chart_type == "transit" and not chart.get("event_time"):
        valid_from = parse_datetime(chart.get("valid_from"), f"{prefix}.valid_from", errors)
        valid_until = parse_datetime(chart.get("valid_until"), f"{prefix}.valid_until", errors)
    elif chart_type == "transit":
        parse_datetime(chart.get("event_time"), f"{prefix}.event_time", errors)
    if valid_from and valid_until and valid_until <= valid_from:
        errors.append(f"{prefix}.valid_until must be later than valid_from")

    source = chart.get("source")
    if not isinstance(source, dict):
        errors.append(f"{prefix}.source must be an object")
    else:
        if source.get("kind") not in SOURCE_KINDS:
            errors.append(f"{prefix}.source.kind must be one of {sorted(SOURCE_KINDS)}")
        if not str(source.get("name", "")).strip():
            errors.append(f"{prefix}.source.name is required")
        if "artifacts" in source:
            require_list(source.get("artifacts"), f"{prefix}.source.artifacts", errors)

    points = require_list(chart.get("points"), f"{prefix}.points", errors)
    if not points:
        errors.append(f"{prefix}.points must contain at least one point")
    require_list(chart.get("cusps"), f"{prefix}.cusps", errors)
    require_list(chart.get("aspects"), f"{prefix}.aspects", errors)
    require_list(chart.get("missing_fields"), f"{prefix}.missing_fields", errors)

    validation = chart.get("validation")
    if not isinstance(validation, dict):
        errors.append(f"{prefix}.validation must be an object")
    else:
        status = validation.get("status")
        if status not in STATUSES:
            errors.append(f"{prefix}.validation.status must be one of {sorted(STATUSES)}")
        elif status == "PARTIAL":
            warnings.append(f"{chart_id or prefix} is PARTIAL; use only explicitly supported conclusions")
        elif status in {"BLOCKED", "FAIL"}:
            errors.append(f"{chart_id or prefix} is {status} and cannot support interpretation")
        require_list(validation.get("notes"), f"{prefix}.validation.notes", errors)
    return chart_id or None


def normalize(payload: dict[str, Any]) -> tuple[dict[str, Any], list[str], list[str]]:
    output = dict(payload)
    errors: list[str] = []
    warnings: list[str] = []
    if str(payload.get("schema_version")) != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION}")
    if not str(payload.get("session_id", "")).strip():
        errors.append("session_id is required")
    for field in FORBIDDEN_TOP_LEVEL & payload.keys():
        errors.append(f"{field} belongs in user-context.md, not chart-data.json")
    parse_datetime(payload.get("created_at"), "created_at", errors)
    parse_datetime(payload.get("updated_at"), "updated_at", errors)
    parse_datetime(payload.get("freshness_checked_at"), "freshness_checked_at", errors)

    birth = payload.get("birth_data")
    if not isinstance(birth, dict):
        errors.append("birth_data must be an object")
    else:
        parse_date(birth.get("date"), "birth_data.date", errors)
        if not birth.get("time") and not birth.get("time_range"):
            errors.append("birth_data requires time or time_range")
        for field in ("time_source", "place", "timezone"):
            if not str(birth.get(field, "")).strip():
                errors.append(f"birth_data.{field} is required")
        accuracy = birth.get("accuracy_minutes")
        if accuracy is not None and (not isinstance(accuracy, (int, float)) or accuracy < 0):
            errors.append("birth_data.accuracy_minutes must be a non-negative number or null")
        if birth.get("dst") not in {True, False, None}:
            errors.append("birth_data.dst must be true, false, or null")

    request = payload.get("request")
    if not isinstance(request, dict):
        errors.append("request must be an object")
    else:
        services = require_list(request.get("services"), "request.services", errors)
        unknown = sorted({str(item) for item in services} - SERVICES)
        if unknown:
            errors.append(f"request.services contains unsupported values: {', '.join(unknown)}")
        require_list(request.get("topics"), "request.topics", errors)
        for field in ("period_start", "period_end"):
            if request.get(field) is not None:
                parse_date(request[field], f"request.{field}", errors)

    charts = require_list(payload.get("charts"), "charts", errors)
    if not charts:
        errors.append("charts must contain at least one chart")
    ids: set[str] = set()
    for index, chart in enumerate(charts):
        chart_id = validate_chart(chart, index, errors, warnings)
        if chart_id:
            if chart_id in ids:
                errors.append(f"duplicate chart_id {chart_id!r}")
            ids.add(chart_id)

    conflicts = require_list(payload.get("conflicts"), "conflicts", errors)
    for index, conflict in enumerate(conflicts):
        prefix = f"conflicts[{index}]"
        if not isinstance(conflict, dict):
            errors.append(f"{prefix} must be an object")
            continue
        for field in ("field", "adopted_source", "resolution", "impact"):
            if not str(conflict.get(field, "")).strip():
                errors.append(f"{prefix}.{field} is required")
        sources = require_list(conflict.get("sources"), f"{prefix}.sources", errors)
        if len(sources) < 2:
            errors.append(f"{prefix}.sources must contain at least two sources")

    output["session_validation"] = {
        "status": "FAIL" if errors else ("PARTIAL" if warnings else "PASS"),
        "errors": errors,
        "warnings": warnings,
    }
    return output, errors, warnings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("chart-data.json must be a JSON object")
    result, errors, _ = normalize(payload)
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    if errors:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
