import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import agenda
import make_badge
import render_badge
import sessionize

ROLES = ROOT / "examples/roles"
DAY = date(2026, 9, 12)
ZONE = ZoneInfo("Australia/Brisbane")


class RoleTests(unittest.TestCase):
    def setUp(self):
        self.groups = render_badge.read_json(ROLES / "sessions.mock.json")
        self.slots = render_badge.read_json(ROLES / "agenda.json")

    def test_sessions(self):
        self.groups *= 2
        self.assertEqual(sessionize.convert(self.groups, DAY, ZONE, ["13:00"]), self.slots)
        self.assertEqual(len(self.slots[1]["sessions"]), 2)
        self.assertEqual(self.slots[3]["start"], "14:15")
        self.assertEqual(len(sessionize.convert(self.groups, date(2026, 9, 13), ZONE)), 1)

    def test_reject_ambiguous_schedules(self):
        for invalid in (None, "2026-09-12T11:30:00", "2026-09-12T02:15:00Z"):
            self.groups[0]["sessions"][0]["startsAt"] = invalid
            with self.assertRaises(ValueError):
                sessionize.convert(self.groups, DAY, ZONE)
        with self.assertRaises(ValueError):
            sessionize.convert({}, DAY, ZONE)

    def test_breaks_and_bad_skip(self):
        with self.assertRaisesRegex(ValueError, "skipped time"):
            sessionize.convert(self.groups, DAY, ZONE, ["07:59"])
        self.groups[0]["sessions"][0]["endsAt"] = "2026-09-12T01:50:00Z"
        with self.assertRaisesRegex(ValueError, "Gap or overlap"):
            sessionize.convert(self.groups, DAY, ZONE)

    def test_roles(self):
        for role in ["attendee", "presenter", "organiser"]:
            source = ROLES / (role + ".json")
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                make_badge.prepare(render_badge.read_json(source), source, out)
                badge = render_badge.read_badge(out / "badge.json")
                agenda.validate(badge, self.slots)
                self.assertEqual("YOUR TALK" in agenda.full(badge, self.slots, 3), role == "presenter")
                self.assertEqual(badge["default_link"], badge["links"][0]["id"])

    def test_timezone_conversion(self):
        card = render_badge.read_json(ROLES / "presenter.json")
        card.update(timezone="America/New_York", date="2026-11-01")
        with self.assertRaises(ValueError):
            agenda.validate(card, self.slots)
        card.update(timezone="America/Los_Angeles", date="2026-12-31")
        self.assertEqual(agenda.shift_minutes(card), -1080)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            render_badge.write_header(out / "BadgeFrames.h", [bytes(8)] * 30, 0, card, self.slots)
            source = out / "zone.cpp"
            source.write_text('''#include "Schedule.h"
#include <cassert>
int main() {
    Schedule s;
    s.update(20261231, 17*60+59); assert(s.current == -1);
    s.update(20270101, 8*60+15); assert(s.phase == 2 && s.current == 3);
    s.update(20270101, 9*60); assert(s.phase == 3);
    s.update(20270101, 18*60); assert(s.current == kSlots);
}''')
            subprocess.run(["c++", "-std=c++17", "-I", out, "-I", ROOT / "firmware/waveshare/agenda",
                            source, "-o", out / "zone"], check=True)
            subprocess.run([out / "zone"], check=True)


if __name__ == "__main__":
    unittest.main()
