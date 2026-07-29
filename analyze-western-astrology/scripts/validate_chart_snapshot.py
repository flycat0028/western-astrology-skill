#!/usr/bin/env python3
"""Validate and normalize chart data transcribed from one or more screenshots."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "1.0"
CHART_TYPES = {"natal", "solar_return", "lunar_return", "transit", "synastry"}
CONFIDENCE = {"high", "medium", "low"}
QUALITIES = {"clear", "partial", "unclear"}
ASPECTS = {"conjunction", "sextile", "square", "trine", "opposition", "quincunx"}
PHASES = {"applying", "separating", "unknown"}
SIGNS = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)
SIGN_ALIASES = {
    "白羊": "Aries", "金牛": "Taurus", "双子": "Gemini", "巨蟹": "Cancer",
    "狮子": "Leo", "处女": "Virgo", "天秤": "Libra", "天蝎": "Scorpio",
    "射手": "Sagittarius", "摩羯": "Capricorn", "水瓶": "Aquarius", "双鱼": "Pisces",
}


def finite_number(value: Any, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


def normalize_sign(value: Any) -> str:
    text = str(value).strip()
    text = SIGN_ALIASES.get(text, text.title())
    if text not in SIGNS:
        raise ValueError(f"unknown sign {value!r}")
    return text


def normalize(payload: dict[str, Any]) -> tuple[dict[str, Any], list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    output = dict(payload)
    if str(payload.get("schema_version")) != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION}")
    chart_type = str(payload.get("chart_type", ""))
    if chart_type not in CHART_TYPES:
        errors.append(f"chart_type must be one of {sorted(CHART_TYPES)}")

    images = payload.get("source_images")
    if not isinstance(images, list) or not images:
        errors.append("source_images must contain at least one screenshot")
        images = []
    known_images: set[str] = set()
    for index, image in enumerate(images):
        if not isinstance(image, dict) or not str(image.get("name", "")).strip():
            errors.append(f"source_images[{index}] requires name")
            continue
        name = str(image["name"]).strip()
        known_images.add(name)
        quality = str(image.get("quality", "partial"))
        if quality not in QUALITIES:
            errors.append(f"source_images[{index}].quality must be one of {sorted(QUALITIES)}")
        elif quality != "clear":
            warnings.append(f"source image {name!r} is {quality}; verify values before exact timing")

    metadata = payload.get("metadata")
    if not isinstance(metadata, dict):
        errors.append("metadata must be an object")
        metadata = {}
    for field in ("date", "time", "timezone", "place", "house_system"):
        if not metadata.get(field):
            warnings.append(f"metadata.{field} is missing; time-sensitive interpretation may be limited")
    if metadata.get("zodiac") not in {None, "tropical", "sidereal"}:
        errors.append("metadata.zodiac must be tropical or sidereal")

    raw_points = payload.get("points")
    if not isinstance(raw_points, list) or not raw_points:
        errors.append("points must contain at least one chart point")
        raw_points = []
    normalized_points: list[dict[str, Any]] = []
    names: set[str] = set()
    for index, item in enumerate(raw_points):
        prefix = f"points[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be an object")
            continue
        point = dict(item)
        name = str(point.get("name", "")).strip()
        if not name:
            errors.append(f"{prefix}.name is required")
            continue
        if name in names:
            errors.append(f"duplicate point name {name!r}")
        names.add(name)
        confidence = str(point.get("confidence", "medium"))
        if confidence not in CONFIDENCE:
            errors.append(f"{prefix}.confidence must be one of {sorted(CONFIDENCE)}")
        source_image = str(point.get("source_image", "")).strip()
        if source_image and source_image not in known_images:
            errors.append(f"{prefix}.source_image is not declared in source_images")
        elif not source_image:
            warnings.append(f"{prefix}.source_image is missing")
        try:
            longitude = finite_number(point["longitude"], f"{prefix}.longitude") if "longitude" in point else None
            if longitude is not None and not 0 <= longitude < 360:
                raise ValueError(f"{prefix}.longitude must be in [0, 360)")
            if "sign" in point:
                sign = normalize_sign(point["sign"])
                degree = finite_number(point.get("degree", 0), f"{prefix}.degree")
                minute = finite_number(point.get("minute", 0), f"{prefix}.minute")
                if not 0 <= degree < 30 or not 0 <= minute < 60:
                    raise ValueError(f"{prefix} degree/minute is outside its sign")
                derived = SIGNS.index(sign) * 30 + degree + minute / 60
                if longitude is not None and abs(derived - longitude) > 0.02:
                    errors.append(f"{prefix} sign degree and longitude disagree ({derived:.4f} vs {longitude:.4f})")
                longitude = derived if longitude is None else longitude
                point.update({"sign": sign, "degree": degree, "minute": minute})
            if longitude is None:
                raise ValueError(f"{prefix} requires longitude or sign/degree")
            point["longitude"] = round(longitude, 8)
            if "house" in point and point["house"] is not None:
                house = int(point["house"])
                if not 1 <= house <= 12:
                    raise ValueError(f"{prefix}.house must be 1 through 12")
                point["house"] = house
            if "retrograde" in point and not isinstance(point["retrograde"], bool):
                raise ValueError(f"{prefix}.retrograde must be true or false")
        except (KeyError, TypeError, ValueError) as exc:
            errors.append(str(exc))
        normalized_points.append(point)

    normalized_aspects: list[dict[str, Any]] = []
    raw_aspects = payload.get("aspects", [])
    if not isinstance(raw_aspects, list):
        errors.append("aspects must be a list")
        raw_aspects = []
    for index, item in enumerate(raw_aspects):
        prefix = f"aspects[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be an object")
            continue
        aspect = dict(item)
        if str(aspect.get("aspect")) not in ASPECTS:
            errors.append(f"{prefix}.aspect must be one of {sorted(ASPECTS)}")
        if not str(aspect.get("left", "")).strip() or not str(aspect.get("right", "")).strip():
            errors.append(f"{prefix} requires left and right point names")
        else:
            unknown = [str(aspect[field]) for field in ("left", "right") if str(aspect[field]) not in names]
            if unknown:
                errors.append(f"{prefix} references undeclared point(s): {', '.join(unknown)}")
        try:
            orb = finite_number(aspect.get("orb"), f"{prefix}.orb")
            if not 0 <= orb <= 15:
                raise ValueError(f"{prefix}.orb must be in [0, 15]")
            aspect["orb"] = orb
        except ValueError as exc:
            errors.append(str(exc))
        phase = str(aspect.get("phase", "unknown"))
        if phase not in PHASES:
            errors.append(f"{prefix}.phase must be one of {sorted(PHASES)}")
        confidence = str(aspect.get("confidence", "medium"))
        if confidence not in CONFIDENCE:
            errors.append(f"{prefix}.confidence must be one of {sorted(CONFIDENCE)}")
        normalized_aspects.append(aspect)

    output["points"] = normalized_points
    output["aspects"] = normalized_aspects
    if chart_type in {"natal", "solar_return", "lunar_return"}:
        expected = {"Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "Ascendant", "MC"}
        missing = sorted(expected - names)
        if missing:
            warnings.append(f"core chart points missing: {', '.join(missing)}")
    low_confidence = sum(1 for item in normalized_points if item.get("confidence", "medium") == "low")
    unreadable = payload.get("unreadable_fields", [])
    if not isinstance(unreadable, list):
        errors.append("unreadable_fields must be a list")
        unreadable = []
    if low_confidence:
        warnings.append(f"{low_confidence} point(s) have low confidence and must not drive exact timing")
    if unreadable:
        warnings.append(f"{len(unreadable)} unreadable field(s) require omission or user confirmation")
    output["validation"] = {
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
        raise ValueError("chart snapshot must be a JSON object")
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
