#!/usr/bin/env python3
"""Derive daily positions, ingresses, stations, aspects, phases, and natal transits.

Input must be JSON produced by fetch_horizons_ephemeris.py. All event times are
interpolated from the source sampling interval and retain an explicit precision
warning. Eclipse rows are candidates only and require catalog verification.
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
from datetime import date, datetime, time as clock_time, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo


SCHEMA_VERSION = "1.0"
SIGNS = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)
ASPECTS = {0.0: "conjunction", 60.0: "sextile", 90.0: "square", 120.0: "trine", 180.0: "opposition"}
ASPECT_TARGETS = {
    0.0: (0.0,),
    60.0: (60.0, 300.0),
    90.0: (90.0, 270.0),
    120.0: (120.0, 240.0),
    180.0: (180.0,),
}
DEFAULT_ASPECT_BODIES = ("Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")
DEFAULT_TRANSIT_ORBS = {
    "Sun": 1.0,
    "Moon": 0.8,
    "Mercury": 0.8,
    "Venus": 0.8,
    "Mars": 1.0,
    "Jupiter": 1.5,
    "Saturn": 1.5,
    "Uranus": 2.0,
    "Neptune": 2.0,
    "Pluto": 2.0,
    "Chiron": 1.0,
}


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def iso_local(value: datetime, tz: ZoneInfo) -> str:
    return value.astimezone(tz).isoformat(timespec="seconds")


def signed_delta(start: float, stop: float) -> float:
    return ((stop - start + 540.0) % 360.0) - 180.0


def separation(left: float, right: float) -> float:
    return abs(((left - right + 180.0) % 360.0) - 180.0)


def aspect_orb(left: float, right: float, aspect: float) -> float:
    return abs(separation(left, right) - aspect)


def sign_info(longitude: float) -> tuple[int, str, float]:
    value = longitude % 360.0
    index = int(value // 30.0)
    return index, SIGNS[index], value - index * 30.0


def prepare_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    prepared = [
        {
            "dt": parse_iso(str(row["utc"])),
            "longitude": float(row["longitude"]) % 360.0,
            "latitude": float(row.get("latitude", 0.0)),
        }
        for row in rows
    ]
    prepared.sort(key=lambda row: row["dt"])
    for index, row in enumerate(prepared):
        if index == 0:
            left, right = prepared[0], prepared[1]
        elif index == len(prepared) - 1:
            left, right = prepared[-2], prepared[-1]
        else:
            left, right = prepared[index - 1], prepared[index + 1]
        days = (right["dt"] - left["dt"]).total_seconds() / 86400.0
        row["speed"] = signed_delta(left["longitude"], right["longitude"]) / days
    return prepared


def interpolate(rows: list[dict[str, Any]], when: datetime) -> dict[str, float]:
    times = [row["dt"] for row in rows]
    index = bisect.bisect_left(times, when)
    if index <= 0:
        return {key: float(rows[0][key]) for key in ("longitude", "latitude", "speed")}
    if index >= len(rows):
        return {key: float(rows[-1][key]) for key in ("longitude", "latitude", "speed")}
    left, right = rows[index - 1], rows[index]
    span = (right["dt"] - left["dt"]).total_seconds()
    fraction = (when - left["dt"]).total_seconds() / span
    longitude = (left["longitude"] + signed_delta(left["longitude"], right["longitude"]) * fraction) % 360.0
    return {
        "longitude": longitude,
        "latitude": left["latitude"] + (right["latitude"] - left["latitude"]) * fraction,
        "speed": left["speed"] + (right["speed"] - left["speed"]) * fraction,
    }


def local_date_range(start: date, stop: date) -> Iterable[date]:
    current = start
    while current <= stop:
        yield current
        current += timedelta(days=1)


def in_target(when: datetime, start: date, stop: date, tz: ZoneInfo) -> bool:
    return start <= when.astimezone(tz).date() <= stop


def daily_positions(
    objects: dict[str, list[dict[str, Any]]],
    start: date,
    stop: date,
    tz: ZoneInfo,
    sample_time: clock_time,
) -> list[dict[str, Any]]:
    output = []
    for local_day in local_date_range(start, stop):
        local_dt = datetime.combine(local_day, sample_time, tzinfo=tz)
        utc_dt = local_dt.astimezone(timezone.utc)
        body_values: dict[str, Any] = {}
        for body, rows in objects.items():
            state = interpolate(rows, utc_dt)
            _, sign, degree = sign_info(state["longitude"])
            body_values[body] = {
                "longitude": round(state["longitude"], 8),
                "latitude": round(state["latitude"], 8),
                "speed_deg_per_day": round(state["speed"], 8),
                "retrograde": state["speed"] < 0,
                "sign": sign,
                "degree_in_sign": round(degree, 8),
            }
        output.append(
            {
                "date_local": local_day.isoformat(),
                "time_local": sample_time.isoformat(timespec="minutes"),
                "utc": iso_utc(utc_dt),
                "bodies": body_values,
            }
        )
    return output


def ingress_events(
    objects: dict[str, list[dict[str, Any]]], start: date, stop: date, tz: ZoneInfo
) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for body, rows in objects.items():
        for left, right in zip(rows, rows[1:]):
            delta = signed_delta(left["longitude"], right["longitude"])
            if delta == 0:
                continue
            unwrapped_stop = left["longitude"] + delta
            if delta > 0:
                boundary = (math.floor(left["longitude"] / 30.0) + 1) * 30.0
                crossed = unwrapped_stop >= boundary
                entered_index = int(boundary // 30) % 12
            else:
                boundary = math.floor(left["longitude"] / 30.0) * 30.0
                if math.isclose(boundary, left["longitude"], abs_tol=1e-10):
                    boundary -= 30.0
                crossed = unwrapped_stop <= boundary
                entered_index = int((boundary - 1e-8) // 30) % 12
            if not crossed:
                continue
            fraction = (boundary - left["longitude"]) / delta
            when = left["dt"] + (right["dt"] - left["dt"]) * fraction
            if in_target(when, start, stop, tz):
                events.append(
                    {
                        "body": body,
                        "direction": "direct" if delta > 0 else "retrograde",
                        "entered_sign": SIGNS[entered_index],
                        "longitude": round(boundary % 360.0, 8),
                        "exact_utc": iso_utc(when),
                        "exact_local": iso_local(when, tz),
                    }
                )
    return sorted(events, key=lambda event: (event["exact_utc"], event["body"]))


def station_events(objects: dict[str, list[dict[str, Any]]], tz: ZoneInfo) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for body, rows in objects.items():
        if body in {"Sun", "Moon"}:
            continue
        for left, right in zip(rows, rows[1:]):
            left_speed, right_speed = left["speed"], right["speed"]
            if left_speed == 0 or left_speed * right_speed >= 0:
                continue
            fraction = abs(left_speed) / (abs(left_speed) + abs(right_speed))
            when = left["dt"] + (right["dt"] - left["dt"]) * fraction
            state = interpolate(rows, when)
            _, sign, degree = sign_info(state["longitude"])
            events.append(
                {
                    "body": body,
                    "station": "retrograde" if left_speed > 0 > right_speed else "direct",
                    "longitude": round(state["longitude"], 8),
                    "sign": sign,
                    "degree_in_sign": round(degree, 8),
                    "exact_utc": iso_utc(when),
                    "exact_local": iso_local(when, tz),
                }
            )
    return sorted(events, key=lambda event: (event["exact_utc"], event["body"]))


def retrograde_cycles(
    objects: dict[str, list[dict[str, Any]]],
    stations: list[dict[str, Any]],
    start: date,
    stop: date,
    tz: ZoneInfo,
) -> list[dict[str, Any]]:
    range_start = datetime.combine(start, clock_time.min, tzinfo=tz).astimezone(timezone.utc)
    range_stop = datetime.combine(stop + timedelta(days=1), clock_time.min, tzinfo=tz).astimezone(timezone.utc)
    cycles: list[dict[str, Any]] = []
    by_body: dict[str, list[dict[str, Any]]] = {}
    for station in stations:
        by_body.setdefault(station["body"], []).append(station)

    for body, rows in objects.items():
        if body in {"Sun", "Moon"}:
            continue
        current_start: datetime | None = range_start if interpolate(rows, range_start)["speed"] < 0 else None
        started_before = current_start is not None
        for station in by_body.get(body, []):
            when = parse_iso(station["exact_utc"])
            if station["station"] == "retrograde" and current_start is None:
                current_start = when
                started_before = when < range_start
            elif station["station"] == "direct" and current_start is not None:
                if when > range_start and current_start < range_stop:
                    cycles.append(
                        {
                            "body": body,
                            "start_utc": None if started_before else iso_utc(current_start),
                            "start_local": "before range" if started_before else iso_local(current_start, tz),
                            "end_utc": iso_utc(when),
                            "end_local": iso_local(when, tz),
                            "continues_after_range": False,
                        }
                    )
                current_start = None
                started_before = False
        if current_start is not None and current_start < range_stop:
            cycles.append(
                {
                    "body": body,
                    "start_utc": None if started_before else iso_utc(current_start),
                    "start_local": "before range" if started_before else iso_local(current_start, tz),
                    "end_utc": None,
                    "end_local": "after range",
                    "continues_after_range": True,
                }
            )
    return sorted(cycles, key=lambda item: (item["start_utc"] or "", item["body"]))


def unwrapped_relative(left_rows: list[dict[str, Any]], right_rows: list[dict[str, Any]]) -> list[tuple[datetime, float]]:
    times = [row["dt"] for row in left_rows]
    values = []
    previous_mod = None
    previous_unwrapped = None
    for when in times:
        left = interpolate(left_rows, when)["longitude"]
        right = interpolate(right_rows, when)["longitude"]
        current_mod = (left - right) % 360.0
        if previous_mod is None:
            current_unwrapped = current_mod
        else:
            current_unwrapped = previous_unwrapped + signed_delta(previous_mod, current_mod)
        values.append((when, current_unwrapped))
        previous_mod, previous_unwrapped = current_mod, current_unwrapped
    return values


def target_crossings(series: list[tuple[datetime, float]], target: float) -> list[tuple[datetime, int]]:
    crossings = []
    for index, ((left_time, left), (right_time, right)) in enumerate(zip(series, series[1:])):
        low, high = sorted((left, right))
        first_k = math.ceil((low - target) / 360.0 - 1e-12)
        last_k = math.floor((high - target) / 360.0 + 1e-12)
        for k in range(first_k, last_k + 1):
            root = target + 360.0 * k
            if not (low - 1e-9 <= root <= high + 1e-9) or math.isclose(left, right):
                continue
            fraction = (root - left) / (right - left)
            if not (0.0 <= fraction <= 1.0):
                continue
            when = left_time + (right_time - left_time) * fraction
            crossings.append((when, index))
    dedup: dict[int, tuple[datetime, int]] = {}
    for when, index in crossings:
        dedup[round(when.timestamp())] = (when, index)
    return sorted(dedup.values(), key=lambda item: item[0])


def planet_aspects(
    objects: dict[str, list[dict[str, Any]]], bodies: list[str], start: date, stop: date, tz: ZoneInfo
) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    available = [body for body in bodies if body in objects]
    for left_index, left_body in enumerate(available):
        for right_body in available[left_index + 1 :]:
            series = unwrapped_relative(objects[left_body], objects[right_body])
            for aspect, targets in ASPECT_TARGETS.items():
                found: dict[int, datetime] = {}
                for target in targets:
                    for when, _ in target_crossings(series, target):
                        found[round(when.timestamp())] = when
                for when in found.values():
                    if in_target(when, start, stop, tz):
                        events.append(
                            {
                                "body1": left_body,
                                "body2": right_body,
                                "aspect": ASPECTS[aspect],
                                "angle": aspect,
                                "exact_utc": iso_utc(when),
                                "exact_local": iso_local(when, tz),
                            }
                        )
    return sorted(events, key=lambda event: (event["exact_utc"], event["body1"], event["body2"]))


def lunar_phases(
    objects: dict[str, list[dict[str, Any]]], start: date, stop: date, tz: ZoneInfo
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if "Moon" not in objects or "Sun" not in objects:
        return [], []
    series = unwrapped_relative(objects["Moon"], objects["Sun"])
    names = {0.0: "new_moon", 90.0: "first_quarter", 180.0: "full_moon", 270.0: "last_quarter"}
    phases: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    for target, name in names.items():
        for when, _ in target_crossings(series, target):
            if not in_target(when, start, stop, tz):
                continue
            moon = interpolate(objects["Moon"], when)
            sun = interpolate(objects["Sun"], when)
            _, sign, degree = sign_info(sun["longitude"] if target == 0 else moon["longitude"])
            item = {
                "phase": name,
                "longitude": round(moon["longitude"], 8),
                "moon_latitude": round(moon["latitude"], 8),
                "sign": sign,
                "degree_in_sign": round(degree, 8),
                "exact_utc": iso_utc(when),
                "exact_local": iso_local(when, tz),
            }
            phases.append(item)
            # A deliberately broad 1.6° screen retains shallow penumbral lunar
            # eclipses. It is not an eclipse classifier; catalog verification is mandatory.
            threshold = 1.6 if name in {"new_moon", "full_moon"} else None
            if threshold is not None and abs(moon["latitude"]) <= threshold:
                candidates.append(
                    {
                        **item,
                        "candidate_type": "solar_eclipse" if name == "new_moon" else "lunar_eclipse",
                        "latitude_threshold_deg": threshold,
                        "verification_required": True,
                        "note": "Geometric candidate only; verify type and contact times against an authoritative eclipse catalog.",
                    }
                )
    return sorted(phases, key=lambda item: item["exact_utc"]), sorted(candidates, key=lambda item: item["exact_utc"])


def load_natal(path: Path | None) -> tuple[list[dict[str, Any]], dict[str, float]]:
    if path is None:
        return [], dict(DEFAULT_TRANSIT_ORBS)
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw_points = payload.get("points", payload)
    points: list[dict[str, Any]] = []
    if isinstance(raw_points, dict):
        for name, raw_value in raw_points.items():
            if isinstance(raw_value, dict):
                longitude = raw_value.get("longitude")
                kind = raw_value.get("kind", "point")
            else:
                longitude, kind = raw_value, "point"
            numeric = float(longitude)
            if not math.isfinite(numeric):
                raise ValueError(f"natal longitude for {name!r} must be finite")
            points.append({"name": str(name), "longitude": numeric % 360.0, "kind": str(kind)})
    elif isinstance(raw_points, list):
        for item in raw_points:
            numeric = float(item["longitude"])
            if not math.isfinite(numeric):
                raise ValueError(f"natal longitude for {item.get('name')!r} must be finite")
            points.append(
                {
                    "name": str(item["name"]),
                    "longitude": numeric % 360.0,
                    "kind": str(item.get("kind", "point")),
                }
            )
    else:
        raise ValueError("natal JSON must contain a points object or list")
    orbs = dict(DEFAULT_TRANSIT_ORBS)
    for body, value in (payload.get("orbs") or {}).items():
        numeric = float(value)
        if not math.isfinite(numeric) or not 0 < numeric <= 15:
            raise ValueError(f"orb for {body!r} must be finite and within (0, 15]")
        orbs[str(body)] = numeric
    return points, orbs


def relative_to_fixed(rows: list[dict[str, Any]], longitude: float) -> list[tuple[datetime, float]]:
    output = []
    previous_mod = None
    previous_unwrapped = None
    for row in rows:
        current_mod = (row["longitude"] - longitude) % 360.0
        if previous_mod is None:
            current_unwrapped = current_mod
        else:
            current_unwrapped = previous_unwrapped + signed_delta(previous_mod, current_mod)
        output.append((row["dt"], current_unwrapped))
        previous_mod, previous_unwrapped = current_mod, current_unwrapped
    return output


def transit_window(
    rows: list[dict[str, Any]], natal_longitude: float, aspect: float, exact: datetime, orb_limit: float
) -> tuple[datetime, datetime]:
    times = [row["dt"] for row in rows]
    center = min(range(len(times)), key=lambda idx: abs((times[idx] - exact).total_seconds()))

    def orb(index: int) -> float:
        return aspect_orb(rows[index]["longitude"], natal_longitude, aspect)

    left = center
    while left > 0 and orb(left) <= orb_limit:
        left -= 1
    start = rows[left + 1]["dt"] if orb(left) > orb_limit and left + 1 < len(rows) else rows[left]["dt"]

    right = center
    while right < len(rows) - 1 and orb(right) <= orb_limit:
        right += 1
    end = rows[right - 1]["dt"] if orb(right) > orb_limit and right > 0 else rows[right]["dt"]
    return start, end


def personal_transits(
    objects: dict[str, list[dict[str, Any]]],
    points: list[dict[str, Any]],
    orbs: dict[str, float],
    start: date,
    stop: date,
    tz: ZoneInfo,
) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for body, rows in objects.items():
        orb_limit = orbs.get(body, 1.0)
        for point in points:
            series = relative_to_fixed(rows, point["longitude"])
            for aspect, targets in ASPECT_TARGETS.items():
                found: dict[int, datetime] = {}
                for target in targets:
                    for when, _ in target_crossings(series, target):
                        found[round(when.timestamp())] = when
                for when in found.values():
                    if not in_target(when, start, stop, tz):
                        continue
                    window_start, window_end = transit_window(rows, point["longitude"], aspect, when, orb_limit)
                    events.append(
                        {
                            "transiting_body": body,
                            "natal_point": point["name"],
                            "natal_kind": point["kind"],
                            "aspect": ASPECTS[aspect],
                            "angle": aspect,
                            "orb_limit": orb_limit,
                            "window_start_local": iso_local(window_start, tz),
                            "exact_utc": iso_utc(when),
                            "exact_local": iso_local(when, tz),
                            "window_end_local": iso_local(window_end, tz),
                        }
                    )
    return sorted(events, key=lambda event: (event["exact_utc"], event["transiting_body"], event["natal_point"]))


def validate(
    objects: dict[str, list[dict[str, Any]]],
    meta: dict[str, Any],
    step_hours: int,
    start: date,
    stop: date,
    tz: ZoneInfo,
    daily: list[dict[str, Any]],
    events: dict[str, list[dict[str, Any]]],
) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append({"check": name, "status": "PASS" if passed else "FAIL", "detail": detail})

    expected_bodies = list((meta.get("object_commands") or {}).keys())
    add("object set", bool(objects) and (not expected_bodies or set(objects) == set(expected_bodies)),
        f"actual={sorted(objects)}; expected={sorted(expected_bodies) if expected_bodies else 'not declared'}")

    counts = {body: len(rows) for body, rows in objects.items()}
    add("row count alignment", bool(counts) and len(set(counts.values())) == 1,
        "; ".join(f"{body}={count}" for body, count in counts.items()))

    timestamp_sets = {body: tuple(row["dt"] for row in rows) for body, rows in objects.items()}
    aligned = bool(timestamp_sets) and len(set(timestamp_sets.values())) == 1
    add("timestamp alignment", aligned, "all bodies share identical timestamps" if aligned else "body timestamps differ")

    expected_gap = timedelta(hours=step_hours * 1.6)
    target_start_utc = datetime.combine(start, clock_time.min, tzinfo=tz).astimezone(timezone.utc)
    target_stop_utc = datetime.combine(stop + timedelta(days=1), clock_time.min, tzinfo=tz).astimezone(timezone.utc)
    for body, rows in objects.items():
        enough_rows = len(rows) >= 2
        add(f"{body} minimum rows", enough_rows, f"{len(rows)} rows; at least 2 required")
        if not enough_rows:
            continue
        finite_ok = all(
            math.isfinite(row["longitude"]) and math.isfinite(row["latitude"]) and math.isfinite(row["speed"])
            for row in rows
        )
        longitudes_ok = finite_ok and all(0.0 <= row["longitude"] < 360.0 for row in rows)
        gaps = [right["dt"] - left["dt"] for left, right in zip(rows, rows[1:])]
        max_gap = max(gaps) if gaps else timedelta.max
        increasing = all(gap > timedelta(0) for gap in gaps)
        coverage = rows[0]["dt"] <= target_start_utc and rows[-1]["dt"] >= target_stop_utc
        add(f"{body} coordinate range", longitudes_ok,
            f"{len(rows)} finite rows; longitude must be in [0, 360)")
        add(f"{body} timestamp order", increasing, "timestamps must be unique and strictly increasing")
        add(f"{body} sampling continuity", max_gap <= expected_gap,
            f"maximum gap {max_gap}; expected approximately {step_hours} hours")
        add(f"{body} target coverage", coverage,
            f"{rows[0]['dt'].isoformat()} through {rows[-1]['dt'].isoformat()}")

    expected_dates = [day.isoformat() for day in local_date_range(start, stop)]
    actual_dates = [str(item.get("date_local")) for item in daily]
    add("daily date continuity", actual_dates == expected_dates,
        f"actual={len(actual_dates)} days; expected={len(expected_dates)} days")
    daily_bodies_ok = all(set(item.get("bodies", {})) == set(objects) for item in daily)
    add("daily body completeness", daily_bodies_ok, "every daily row must contain every requested body")

    timed_event_groups = ("ingresses", "stations", "major_aspects", "lunar_phases", "eclipse_candidates", "personal_transits")
    event_times_ok = True
    event_count = 0
    for group in timed_event_groups:
        for event in events.get(group, []):
            event_count += 1
            try:
                event_times_ok = event_times_ok and in_target(parse_iso(event["exact_utc"]), start, stop, tz)
            except (KeyError, TypeError, ValueError):
                event_times_ok = False
    add("event target containment", event_times_ok, f"checked {event_count} timed events")
    eclipse_flags_ok = all(item.get("verification_required") is True for item in events.get("eclipse_candidates", []))
    add("eclipse verification flags", eclipse_flags_ok, "every eclipse candidate must require catalog verification")

    signatures = meta.get("api_signatures") or {}
    signatures_ok = set(signatures) == set(objects) and all(
        str(info.get("version", "")).startswith("1.") and bool(info.get("request_url"))
        for info in signatures.values()
    )
    add("source signatures", signatures_ok, f"signature records={len(signatures)}; bodies={len(objects)}")
    add("TLS audit field", bool(meta.get("tls_verification")), str(meta.get("tls_verification") or "missing"))
    return checks


def parse_time(value: str) -> clock_time:
    try:
        return clock_time.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected HH:MM") from exc


def parse_bodies(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--natal", type=Path, help="Optional natal points JSON")
    parser.add_argument("--sample-time", type=parse_time, default=clock_time(12, 0))
    parser.add_argument("--aspect-bodies", type=parse_bodies, default=list(DEFAULT_ASPECT_BODIES))
    parser.add_argument("--include-moon-aspects", action="store_true")
    parser.add_argument(
        "--allow-validation-fail",
        action="store_true",
        help="Write output even when validation fails; failures remain recorded",
    )
    args = parser.parse_args()

    raw = json.loads(args.input.read_text(encoding="utf-8"))
    meta = raw.get("meta") or {}
    if str(meta.get("schema_version")) != SCHEMA_VERSION:
        raise ValueError(f"unsupported raw schema_version {meta.get('schema_version')!r}")
    start = date.fromisoformat(meta["target_start_local"])
    stop = date.fromisoformat(meta["target_stop_local"])
    tz = ZoneInfo(meta["timezone"])
    step_hours = int(meta["step_hours"])
    objects = {body: prepare_rows(rows) for body, rows in raw["objects"].items()}
    aspect_bodies = list(args.aspect_bodies)
    if args.include_moon_aspects and "Moon" not in aspect_bodies:
        aspect_bodies.append("Moon")
    unknown_aspect_bodies = [body for body in aspect_bodies if body not in objects]
    aspect_bodies = [body for body in aspect_bodies if body in objects]

    stations_all = station_events(objects, tz)
    stations_target = [event for event in stations_all if in_target(parse_iso(event["exact_utc"]), start, stop, tz)]
    phases, eclipse_candidates = lunar_phases(objects, start, stop, tz)
    points, orbs = load_natal(args.natal)
    daily = daily_positions(objects, start, stop, tz, args.sample_time)
    events = {
        "ingresses": ingress_events(objects, start, stop, tz),
        "stations": stations_target,
        "retrograde_cycles": retrograde_cycles(objects, stations_all, start, stop, tz),
        "major_aspects": planet_aspects(objects, aspect_bodies, start, stop, tz),
        "lunar_phases": phases,
        "eclipse_candidates": eclipse_candidates,
        "personal_transits": personal_transits(objects, points, orbs, start, stop, tz) if points else [],
    }
    validation = validate(objects, meta, step_hours, start, stop, tz, daily, events)
    result = {
        "meta": {
            "schema_version": SCHEMA_VERSION,
            "generated_at_utc": iso_utc(datetime.now(timezone.utc)),
            "source_meta": meta,
            "target_start_local": start.isoformat(),
            "target_stop_local": stop.isoformat(),
            "timezone": meta["timezone"],
            "daily_sample_time_local": args.sample_time.isoformat(timespec="minutes"),
            "interpolation_precision": f"Events are linearly interpolated from {step_hours}-hour samples.",
            "natal_points_included": bool(points),
        },
        "daily": daily,
        "events": events,
        "natal_points": points,
        "validation": validation,
        "warnings": [
            "Planetary values are geocentric apparent ecliptic-of-date coordinates from JPL Horizons quantity 31.",
            "Event time precision is limited by the source sampling interval and linear interpolation.",
            "Eclipse candidates are geometric screening results only; verify eclipse type and contact times against an authoritative catalog.",
            "Lunar nodes and house/angle data are not supplied by JPL Horizons and must come from the chart software.",
            *( [f"Aspect bodies omitted because they were absent from input: {', '.join(unknown_aspect_bodies)}"] if unknown_aspect_bodies else [] ),
        ],
    }
    failures = [item for item in validation if item["status"] == "FAIL"]
    if failures and not args.allow_validation_fail:
        summary = "; ".join(f"{item['check']}: {item['detail']}" for item in failures)
        raise RuntimeError(f"ephemeris validation failed; output not written: {summary}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
