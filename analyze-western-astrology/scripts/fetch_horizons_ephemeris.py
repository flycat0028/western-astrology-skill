#!/usr/bin/env python3
"""Fetch reusable geocentric ecliptic ephemerides from NASA/JPL Horizons.

The output is a versioned UTF-8 JSON file consumed by analyze_ephemeris.py.
Only Python's standard library is required. Network access is required.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import ssl
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, time as clock_time, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


API_URL = "https://ssd.jpl.nasa.gov/api/horizons.api"
API_DOC = "https://ssd-api.jpl.nasa.gov/doc/horizons.html"
SCHEMA_VERSION = "1.0"
OBJECTS = {
    "Sun": "10",
    "Moon": "301",
    "Mercury": "199",
    "Venus": "299",
    "Mars": "499",
    "Jupiter": "599",
    "Saturn": "699",
    "Uranus": "799",
    "Neptune": "899",
    "Pluto": "999",
    "Chiron": "2060;",
}
DEFAULT_BODIES = tuple(OBJECTS)


def iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected YYYY-MM-DD") from exc


def parse_body_list(value: str) -> list[str]:
    bodies = [item.strip() for item in value.split(",") if item.strip()]
    unknown = [item for item in bodies if item not in OBJECTS]
    if unknown:
        raise argparse.ArgumentTypeError(
            f"unknown bodies: {', '.join(unknown)}; valid names: {', '.join(OBJECTS)}"
        )
    return bodies


def resolve_range(args: argparse.Namespace) -> tuple[date, date, ZoneInfo]:
    tz = ZoneInfo(args.timezone)
    if args.year is not None:
        if args.start or args.stop:
            raise ValueError("use either --year or --start/--stop, not both")
        start = date(args.year, 1, 1)
        stop = date(args.year, 12, 31)
    else:
        if not args.start or not args.stop:
            raise ValueError("provide --year or both --start and --stop")
        start, stop = args.start, args.stop
    if stop < start:
        raise ValueError("--stop must not be earlier than --start")
    return start, stop, tz


def request_bounds(start: date, stop: date, tz: ZoneInfo, buffer_days: int) -> tuple[datetime, datetime]:
    local_start = datetime.combine(start, clock_time.min, tzinfo=tz) - timedelta(days=buffer_days)
    local_stop = datetime.combine(stop + timedelta(days=1), clock_time.min, tzinfo=tz) + timedelta(days=buffer_days)
    return local_start.astimezone(timezone.utc), local_stop.astimezone(timezone.utc)


def build_url(command: str, start_utc: datetime, stop_utc: datetime, step_hours: int) -> str:
    params = {
        "format": "json",
        "COMMAND": f"'{command}'",
        "OBJ_DATA": "'NO'",
        "MAKE_EPHEM": "'YES'",
        "EPHEM_TYPE": "'OBSERVER'",
        "CENTER": "'500@399'",
        "START_TIME": f"'{start_utc.strftime('%Y-%m-%d %H:%M')}'",
        "STOP_TIME": f"'{stop_utc.strftime('%Y-%m-%d %H:%M')}'",
        "STEP_SIZE": f"'{step_hours} h'",
        "QUANTITIES": "'31'",
        "REF_SYSTEM": "'ICRF'",
        "CAL_FORMAT": "'CAL'",
        "TIME_DIGITS": "'MINUTES'",
        "ANG_FORMAT": "'DEG'",
        "CSV_FORMAT": "'YES'",
        "TIME_TYPE": "'UT'",
    }
    return API_URL + "?" + urllib.parse.urlencode(params)


def decode_rows(result: str) -> list[dict[str, Any]]:
    try:
        block = result.split("$$SOE", 1)[1].split("$$EOE", 1)[0].strip()
    except IndexError as exc:
        raise RuntimeError("Horizons response did not contain an ephemeris data block") from exc

    rows: list[dict[str, Any]] = []
    for raw_row in csv.reader(io.StringIO(block)):
        if not raw_row:
            continue
        date_text = raw_row[0].strip().replace("A.D. ", "")
        parsed_time = None
        for fmt in ("%Y-%b-%d %H:%M", "%Y-%b-%d %H:%M:%S"):
            try:
                parsed_time = datetime.strptime(date_text, fmt).replace(tzinfo=timezone.utc)
                break
            except ValueError:
                pass
        if parsed_time is None:
            continue

        numeric: list[float] = []
        for cell in raw_row[1:]:
            try:
                number = float(cell.strip())
            except (TypeError, ValueError):
                continue
            if math.isfinite(number):
                numeric.append(number)
        if len(numeric) < 2:
            continue
        rows.append(
            {
                "utc": iso_utc(parsed_time),
                "longitude": numeric[0] % 360.0,
                "latitude": numeric[1],
            }
        )
    if len(rows) < 2:
        raise RuntimeError(f"Horizons returned only {len(rows)} usable rows")
    return rows


def fetch_body(
    body: str,
    start_utc: datetime,
    stop_utc: datetime,
    step_hours: int,
    retries: int,
    timeout: int,
    ssl_context: ssl.SSLContext | None,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    url = build_url(OBJECTS[body], start_utc, stop_utc, step_hours)
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": "analyze-western-astrology/1.0 (+JPL-Horizons-client)"},
            )
            with urllib.request.urlopen(request, timeout=timeout, context=ssl_context) as response:
                payload = json.load(response)
            if payload.get("error"):
                raise RuntimeError(str(payload["error"]))
            signature = payload.get("signature") or {}
            version = str(signature.get("version", ""))
            source = str(signature.get("source", ""))
            if not version:
                raise RuntimeError("Horizons response is missing signature.version")
            if not version.startswith("1."):
                raise RuntimeError(f"unsupported Horizons API version {version!r}; review {API_DOC}")
            result = payload.get("result")
            if not isinstance(result, str):
                raise RuntimeError("Horizons response is missing the result text")
            return decode_rows(result), {"version": version, "source": source, "request_url": url}
        except Exception as exc:  # network and remote format errors both merit bounded retries
            last_error = exc
            if attempt < retries:
                time.sleep(min(2 ** attempt, 12))
    assert last_error is not None
    raise RuntimeError(f"failed to fetch {body} after {retries} attempts: {last_error}") from last_error


def write_progress(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, help="Generate a full local-calendar year")
    parser.add_argument("--start", type=parse_date, help="First local date, YYYY-MM-DD")
    parser.add_argument("--stop", type=parse_date, help="Last local date, YYYY-MM-DD")
    parser.add_argument("--timezone", default="Asia/Shanghai", help="IANA time zone for target dates")
    parser.add_argument("--step-hours", type=int, default=6, choices=(1, 2, 3, 4, 6, 8, 12, 24))
    parser.add_argument("--buffer-days", type=int, default=2, help="Boundary buffer for event detection")
    parser.add_argument("--bodies", type=parse_body_list, default=list(DEFAULT_BODIES))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--retries", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=90)
    tls = parser.add_mutually_exclusive_group()
    tls.add_argument("--ca-file", type=Path, help="Custom CA certificate bundle for HTTPS verification")
    tls.add_argument(
        "--insecure",
        action="store_true",
        help="Disable TLS certificate verification; use only with an explicitly trusted intercepting proxy",
    )
    args = parser.parse_args()

    if args.buffer_days < 1:
        parser.error("--buffer-days must be at least 1")
    start, stop, tz = resolve_range(args)
    start_utc, stop_utc = request_bounds(start, stop, tz, args.buffer_days)
    if args.insecure:
        print("WARNING: TLS certificate verification is disabled for this run.", file=sys.stderr)
        ssl_context = ssl._create_unverified_context()
        tls_mode = "disabled by explicit --insecure option"
    elif args.ca_file:
        ssl_context = ssl.create_default_context(cafile=str(args.ca_file))
        tls_mode = f"verified with custom CA file: {args.ca_file}"
    else:
        ssl_context = None
        tls_mode = "system default verification"
    payload: dict[str, Any] = {
        "meta": {
            "schema_version": SCHEMA_VERSION,
            "source": "NASA/JPL Horizons API",
            "source_url": API_URL,
            "documentation_url": API_DOC,
            "generated_at_utc": iso_utc(datetime.now(timezone.utc)),
            "target_start_local": start.isoformat(),
            "target_stop_local": stop.isoformat(),
            "timezone": args.timezone,
            "request_start_utc": iso_utc(start_utc),
            "request_stop_utc": iso_utc(stop_utc),
            "step_hours": args.step_hours,
            "center": "500@399 (Earth geocenter)",
            "quantity": "31 (observer-centered apparent ecliptic-of-date longitude/latitude)",
            "object_commands": {body: OBJECTS[body] for body in args.bodies},
            "api_signatures": {},
            "tls_verification": tls_mode,
        },
        "objects": {},
    }

    for body in args.bodies:
        print(f"Fetching {body}...", flush=True)
        rows, signature = fetch_body(
            body, start_utc, stop_utc, args.step_hours, args.retries, args.timeout, ssl_context
        )
        payload["objects"][body] = rows
        payload["meta"]["api_signatures"][body] = signature
        write_progress(args.output, payload)
        print(f"  {len(rows)} rows", flush=True)

    print(args.output.resolve())


if __name__ == "__main__":
    main()
