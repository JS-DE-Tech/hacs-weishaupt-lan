"""Test local device clock handling."""

import importlib.util
import unittest

from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "weishaupt_wtc_lan"
    / "clock.py"
)

spec = importlib.util.spec_from_file_location(
    "weishaupt_clock", PATH
)
clock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clock)

TZ = ZoneInfo("Europe/Berlin")


def values(month=11, day=26, hour=12, minute=0):
    return {
        "sg_datum_jahr": 26,
        "sg_datum_monat": month,
        "sg_datum_tag": day,
        "sg_uhrzeit_stunden": hour,
        "sg_uhrzeit_minuten": minute,
    }


def drift(data, now, tz):
    results = {key: {"value_int": value, "value_hex": f"{value:02x}"} for key, value in data.items()}
    sample = clock.clock_from_poll(results, now, now, tz.key)
    return sample.get(clock.DRIFT_KEY, {}).get("value_int")


class ClockTests(unittest.TestCase):

    def test_winter_timezone(self):
        self.assertEqual(
            clock.device_timestamp(values(), TZ).isoformat(),
            "2026-11-26T12:00:00+01:00",
        )

    def test_summer_timezone(self):
        self.assertEqual(
            clock.device_timestamp(values(month=6), TZ).isoformat(),
            "2026-06-26T12:00:00+02:00",
        )

    def test_zero_drift(self):
        now = datetime(
            2026, 11, 26, 11, 0, 45, tzinfo=timezone.utc
        )
        self.assertEqual(
            drift(values(), now, TZ), 0
        )

    def test_clock_ahead(self):
        now = datetime(
            2026, 11, 26, 11, 0, tzinfo=timezone.utc
        )
        self.assertEqual(
            drift(
                values(minute=5), now, TZ
            ), 300
        )

    def test_clock_behind(self):
        now = datetime(
            2026, 11, 26, 11, 5, tzinfo=timezone.utc
        )
        self.assertEqual(
            drift(values(), now, TZ), -300
        )

    def test_midnight(self):
        now = datetime(
            2026, 11, 25, 23, 0, tzinfo=timezone.utc
        )
        self.assertEqual(
            drift(
                values(day=25, hour=23, minute=59),
                now,
                TZ,
            ), -60
        )

    def test_missing_components(self):
        data = values()
        del data["sg_datum_tag"]
        self.assertIsNone(clock.device_timestamp(data, TZ))

    def test_invalid_date(self):
        self.assertIsNone(
            clock.device_timestamp(values(month=2, day=31), TZ)
        )

    def test_invalid_hour(self):
        self.assertIsNone(
            clock.device_timestamp(values(hour=24), TZ)
        )

    def test_valid_zero_hour_and_minute(self):
        self.assertEqual(
            clock.device_timestamp(values(hour=0), TZ).isoformat(),
            "2026-11-26T00:00:00+01:00",
        )

    def test_spring_dst_gap(self):
        self.assertIsNone(
            clock.device_timestamp(
                values(month=3, day=29, hour=2, minute=30),
                TZ,
            )
        )

    def test_autumn_dst_ambiguity(self):
        self.assertIsNone(
            clock.device_timestamp(
                values(month=10, day=25, hour=2, minute=30),
                TZ,
            )
        )

    def test_fresh_results(self):
        data = {
            key: {"value_int": value, "value_hex": f"{value:02x}"}
            for key, value in values().items()
        }
        now = datetime(
            2026, 11, 26, 11, 0, tzinfo=timezone.utc
        )
        self.assertEqual(clock.clock_from_poll(data, now, now, TZ.key)[clock.DRIFT_KEY]["value_int"], 0)
        for key in data:
            with self.subTest(missing=key):
                incomplete = dict(data)
                del incomplete[key]
                self.assertEqual(clock.clock_from_poll(incomplete, now, now, TZ.key), {})


class PollWindowTests(unittest.TestCase):

    def setUp(self):
        self.data = {
            key: {"value_int": value, "value_hex": f"{value:02x}"}
            for key, value in values().items()
        }
        self.start = datetime(
            2026, 11, 26, 11, 0, tzinfo=timezone.utc
        )

    def estimate(self, start, seconds, tz="Europe/Berlin"):
        sample = clock.clock_from_poll(
            self.data,
            start,
            start + timedelta(seconds=seconds),
            tz,
        )

        return sample.get(clock.DRIFT_KEY, {}).get("value_int")

    def test_incomplete_minute_payload_is_unavailable(self):
        # The v0.5.1 numeric parser also returns value_int=0 for an empty payload.
        for payload in ("", "0", "0000"):
            with self.subTest(payload=payload):
                self.data["sg_uhrzeit_minuten"]["value_hex"] = payload
                self.assertIsNone(self.estimate(self.start, 0))
        self.data["sg_uhrzeit_minuten"]["value_hex"] = "00"
        self.assertEqual(self.estimate(self.start, 0), 0)

    def test_midpoint_across_minute(self):
        self.assertEqual(self.estimate(self.start + timedelta(seconds=55), 12), -60)

    def test_normal_poll_window(self):
        self.assertEqual(self.estimate(self.start, 20), 0)

    def test_excessive_poll_duration(self):
        self.assertIsNone(self.estimate(self.start, 90))

    def test_invalid_timezone(self):
        self.assertIsNone(
            self.estimate(self.start, 0, "Invalid/Timezone")
        )

    def test_backward_system_clock(self):
        self.assertIsNone(self.estimate(self.start, -10))

    def test_midnight_poll_window(self):
        start = datetime(
            2026, 11, 25, 22, 59, 50,
            tzinfo=timezone.utc,
        )
        self.assertIsNone(self.estimate(start, 20))

    def test_dst_transition_poll_window(self):
        start = datetime(
            2026, 3, 29, 0, 59, 50,
            tzinfo=timezone.utc,
        )
        self.assertIsNone(self.estimate(start, 20))


if __name__ == "__main__":
    unittest.main()
