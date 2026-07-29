from __future__ import annotations

import importlib.util
import sys
import unittest
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]


def load_script(name: str):
    path = ROOT / "scripts" / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    return module


analyze = load_script("analyze_ephemeris.py")
snapshot = load_script("validate_chart_snapshot.py")
fetch = load_script("fetch_horizons_ephemeris.py")
reports = load_script("validate_report_bundle.py")
session_data = load_script("validate_session_data.py")


class EphemerisValidationTests(unittest.TestCase):
    def sample_objects(self):
        start = datetime(2027, 1, 1, tzinfo=timezone.utc)
        raw = []
        for index in range(13):
            raw.append({"utc": (start + timedelta(hours=6 * index)).isoformat(), "longitude": index * 2.0, "latitude": 0.1})
        return {"Sun": analyze.prepare_rows(raw), "Moon": analyze.prepare_rows(raw)}

    def meta(self):
        signature = {"version": "1.2", "request_url": "https://example.invalid"}
        return {
            "object_commands": {"Sun": "10", "Moon": "301"},
            "api_signatures": {"Sun": signature, "Moon": signature},
            "tls_verification": "system default verification",
        }

    def test_complete_input_passes(self):
        objects = self.sample_objects()
        tz = ZoneInfo("UTC")
        daily = analyze.daily_positions(objects, date(2027, 1, 2), date(2027, 1, 2), tz, time(12))
        events = {name: [] for name in ("ingresses", "stations", "major_aspects", "lunar_phases", "eclipse_candidates", "personal_transits")}
        checks = analyze.validate(objects, self.meta(), 6, date(2027, 1, 2), date(2027, 1, 2), tz, daily, events)
        self.assertFalse([item for item in checks if item["status"] == "FAIL"])

    def test_misaligned_body_rows_fail(self):
        objects = self.sample_objects()
        objects["Moon"] = objects["Moon"][:-1]
        tz = ZoneInfo("UTC")
        daily = analyze.daily_positions(objects, date(2027, 1, 2), date(2027, 1, 2), tz, time(12))
        events = {name: [] for name in ("ingresses", "stations", "major_aspects", "lunar_phases", "eclipse_candidates", "personal_transits")}
        checks = analyze.validate(objects, self.meta(), 6, date(2027, 1, 2), date(2027, 1, 2), tz, daily, events)
        failed = {item["check"] for item in checks if item["status"] == "FAIL"}
        self.assertIn("row count alignment", failed)
        self.assertIn("timestamp alignment", failed)

    def test_horizons_csv_parser(self):
        result = "header\n$$SOE\n2027-Jan-01 00:00, 10.5, -0.25,\n2027-Jan-01 06:00, 10.8, -0.20,\n$$EOE\nfooter"
        rows = fetch.decode_rows(result)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["longitude"], 10.5)
        self.assertEqual(rows[0]["latitude"], -0.25)


class ScreenshotSnapshotTests(unittest.TestCase):
    def valid_payload(self):
        return {
            "schema_version": "1.0",
            "chart_type": "transit",
            "source_images": [{"name": "positions.png", "quality": "clear"}],
            "metadata": {
                "date": "2001-01-01", "time": "12:00", "timezone": "+08:00",
                "place": "Example City", "house_system": "Placidus", "zodiac": "tropical",
            },
            "points": [{
                "name": "Sun", "sign": "Capricorn", "degree": 10, "minute": 30,
                "longitude": 280.5, "house": 9, "retrograde": False,
                "confidence": "high", "source_image": "positions.png",
            }],
            "aspects": [],
            "unreadable_fields": [],
        }

    def test_valid_screenshot_snapshot(self):
        normalized, errors, warnings = snapshot.normalize(self.valid_payload())
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(normalized["validation"]["status"], "PASS")

    def test_inconsistent_longitude_fails(self):
        payload = self.valid_payload()
        payload["points"][0]["longitude"] = 282.0
        _, errors, _ = snapshot.normalize(payload)
        self.assertTrue(any("disagree" in error for error in errors))


class SessionDataTests(unittest.TestCase):
    def valid_payload(self):
        return {
            "schema_version": "1.0",
            "session_id": "anonymous-test",
            "created_at": "2026-07-29T12:00:00+08:00",
            "updated_at": "2026-07-29T12:00:00+08:00",
            "birth_data": {
                "date": "2000-01-01",
                "time": "12:00",
                "time_range": None,
                "time_source": "birth_certificate",
                "accuracy_minutes": 5,
                "place": "Example City, Country",
                "timezone": "+08:00",
                "dst": False,
            },
            "request": {
                "services": ["monthly"],
                "topics": ["career"],
                "period_start": "2026-07-01",
                "period_end": "2026-07-31",
            },
            "charts": [{
                "chart_id": "lunar-return-2026-07",
                "chart_type": "lunar_return",
                "house_system": "Placidus",
                "zodiac": "tropical",
                "event_time": "2026-07-05T10:00:00+08:00",
                "location": "Example City, Country",
                "valid_from": "2026-07-05T10:00:00+08:00",
                "valid_until": "2026-08-01T11:00:00+08:00",
                "retrieved_at": "2026-07-29T12:00:00+08:00",
                "source": {
                    "kind": "software",
                    "name": "requested chart software",
                    "artifacts": [],
                },
                "points": [{"name": "Sun", "longitude": 100.0}],
                "cusps": [],
                "aspects": [],
                "missing_fields": [],
                "validation": {"status": "PASS", "notes": []},
            }],
            "conflicts": [],
            "freshness_checked_at": "2026-07-29T12:00:00+08:00",
        }

    def test_valid_session_data_passes(self):
        normalized, errors, warnings = session_data.normalize(self.valid_payload())
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(normalized["session_validation"]["status"], "PASS")

    def test_partial_chart_is_visible_but_structurally_valid(self):
        payload = self.valid_payload()
        payload["charts"][0]["validation"]["status"] = "PARTIAL"
        normalized, errors, warnings = session_data.normalize(payload)
        self.assertEqual(errors, [])
        self.assertTrue(warnings)
        self.assertEqual(normalized["session_validation"]["status"], "PARTIAL")

    def test_user_context_and_invalid_return_range_fail(self):
        payload = self.valid_payload()
        payload["life_events"] = [{"date": "2020-01-01", "event": "private"}]
        payload["charts"][0]["valid_until"] = "2026-07-01T11:00:00+08:00"
        _, errors, _ = session_data.normalize(payload)
        self.assertTrue(any("belongs in user-context.md" in item for item in errors))
        self.assertTrue(any("valid_until must be later" in item for item in errors))

    def test_blocked_chart_cannot_support_interpretation(self):
        payload = self.valid_payload()
        payload["charts"][0]["validation"]["status"] = "BLOCKED"
        _, errors, _ = session_data.normalize(payload)
        self.assertTrue(any("cannot support interpretation" in item for item in errors))


class ReportBundleTests(unittest.TestCase):
    def test_missing_reports_fail(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            errors = reports.validate(Path(directory), ["natal", "solar", "lunar", "daily"])
        self.assertEqual(len([item for item in errors if item.startswith("missing report:")]), 4)

    def test_minimum_bundle_passes(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for filename, markers in reports.REPORTS.values():
                modules = reports.FORECAST_MODULES if filename != "01-本命盘报告.md" else ()
                forecast_fields = ["事件剧本"] if modules else []
                if filename == "04-单日运势报告.md":
                    forecast_fields.append("## 个人状态")
                content = "\n".join(["校验状态：PASS", "**关键结论**", *markers, *modules, *forecast_fields, "x" * 900])
                (root / filename).write_text(content, encoding="utf-8")
            errors = reports.validate(root, ["natal", "solar", "lunar", "daily"])
        self.assertEqual(errors, [])

    def test_only_selected_report_is_required(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            filename, markers = reports.REPORTS["lunar"]
            content = "\n".join(["校验状态：PASS", "**关键结论**", *markers, "事件剧本", "x" * 900])
            content += "\n" + "\n".join(reports.FORECAST_MODULES)
            (root / filename).write_text(content, encoding="utf-8")
            errors = reports.validate(root, ["lunar"])
        self.assertEqual(errors, [])

    def test_daily_rejects_repeated_background_and_missing_personal_condition(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            filename, markers = reports.REPORTS["daily"]
            content = "\n".join([
                "校验状态：PASS",
                "**关键结论**",
                *markers,
                *reports.FORECAST_MODULES,
                "事件剧本",
                "## 本命基础",
                "x" * 900,
            ])
            (root / filename).write_text(content, encoding="utf-8")
            errors = reports.validate(root, ["daily"])
        self.assertTrue(any("missing daily personal-condition" in item for item in errors))
        self.assertTrue(any("repeated daily background section" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
