"""Keep example layouts, the sketch, and the profile guide aligned with the profile."""

import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles" / "waveshare-esp32-s3-epaper-397.json"
GUIDE = ROOT / "profiles" / "waveshare-esp32-s3-epaper-397.md"
SKETCH = ROOT / "firmware" / "waveshare" / "PresenterBadge.ino"
EXAMPLES = ROOT / "examples"
TIMES = "\u00d7"


def load_render_badge():
    path = ROOT / "tools" / "render_badge.py"
    spec = importlib.util.spec_from_file_location("render_badge", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = load_render_badge()


def load_profile():
    return json.loads(PROFILE.read_text(encoding="utf-8"))


class BadgeContractTest(unittest.TestCase):
    def test_examples_fit_the_profile(self):
        profile = load_profile()
        width, height = profile["canvas"]["width"], profile["canvas"]["height"]
        badge_paths = sorted(EXAMPLES.glob("*/badge.json"))
        self.assertGreaterEqual(len(badge_paths), 1)
        for badge_path in badge_paths:
            with self.subTest(example=badge_path.parent.name):
                badge = render.read_badge(badge_path)
                drawing = render.load_layout(
                    badge_path.with_name("layout.svg"), badge, width, height
                )
                qr, _attrs, *box = render.replace_mark(drawing, "qr-box", width, height)
                render.draw_qr(qr, box, ["1"], profile["minimum_qr_module_px"])
                menu, attrs, *box = render.replace_mark(drawing, "link-menu", width, height)
                selected = len(badge["links"]) - 1
                render.draw_menu(menu, attrs, box, badge["links"], selected)

    def test_layout_must_use_the_profile_canvas(self):
        profile = load_profile()
        width, height = profile["canvas"]["width"], profile["canvas"]["height"]
        badge_path = EXAMPLES / "ddd-brisbane-2026" / "badge.json"
        badge = render.read_badge(badge_path)
        original = badge_path.with_name("layout.svg").read_text(encoding="utf-8")
        tweaked = original.replace(f'width="{width}"', f'width="{width + 1}"', 1)
        self.assertNotEqual(original, tweaked)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "layout.svg"
            path.write_text(tweaked, encoding="utf-8")
            with self.assertRaises(ValueError) as caught:
                render.load_layout(path, badge, width, height)
        self.assertIn("canvas", str(caught.exception))

    def test_menu_rejects_a_line_wider_than_the_row(self):
        profile = load_profile()
        width, height = profile["canvas"]["width"], profile["canvas"]["height"]
        badge_path = EXAMPLES / "ddd-brisbane-2026" / "badge.json"
        badge = render.read_badge(badge_path)
        links = json.loads(json.dumps(badge["links"]))
        links[0]["display"] = ["this display line is far too wide for the menu row"]
        drawing = render.load_layout(badge_path.with_name("layout.svg"), badge, width, height)
        menu, attrs, *box = render.replace_mark(drawing, "link-menu", width, height)
        with self.assertRaises(ValueError) as caught:
            render.draw_menu(menu, attrs, box, links, 0)
        self.assertIn(links[0]["id"], str(caught.exception))

    def test_badge_file_rejects_bad_links(self):
        source = EXAMPLES / "ddd-brisbane-2026" / "badge.json"

        def load(mutate, snippet):
            badge = json.loads(source.read_text(encoding="utf-8"))
            mutate(badge)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "badge.json"
                path.write_text(json.dumps(badge), encoding="utf-8")
                with self.assertRaises(ValueError) as caught:
                    render.read_badge(path)
            self.assertIn(snippet, str(caught.exception))

        def use_http(badge):
            badge["links"][0]["url"] = "http://jkdev.me/"

        def duplicate_id(badge):
            badge["links"][1]["id"] = badge["links"][0]["id"]

        def new_version(badge):
            badge["version"] = 2

        with self.subTest(kind="https"):
            load(use_http, "HTTPS")
        with self.subTest(kind="id"):
            load(duplicate_id, "unique ID")
        with self.subTest(kind="version"):
            load(new_version, "version 1")

    def test_sketch_click_pin_matches_the_profile(self):
        profile = load_profile()
        sketch = SKETCH.read_text(encoding="utf-8")
        match = re.search(r"constexpr\s+int\s+kWheelClick\s*=\s*(\d+)\s*;", sketch)
        self.assertIsNotNone(match)
        self.assertEqual(int(match.group(1)), profile["buttons"]["wheel_click"])

    def test_guide_matches_the_profile(self):
        profile = load_profile()
        guide = GUIDE.read_text(encoding="utf-8")
        sketch = SKETCH.read_text(encoding="utf-8")
        canvas, panel, buttons = profile["canvas"], profile["panel"], profile["buttons"]
        hold = re.search(r"constexpr\s+uint32_t\s+kHoldMs\s*=\s*(\d+)\s*;", sketch)
        self.assertIsNotNone(hold)
        self.assertIn(f"{canvas['width']} {TIMES} {canvas['height']}", guide)
        self.assertIn(f"{panel['width']} {TIMES} {panel['height']}", guide)
        self.assertIn(f"{panel['rotation']}\u00b0", guide)
        self.assertIn("canvas_width \u2212 1 \u2212 x", guide)
        self.assertNotIn("479", guide)
        self.assertIn(f"GPIO {buttons['wheel_click']}", guide)
        listed = f"GPIO {buttons['wheel_up']}, {buttons['wheel_down']} and {buttons['boot']}"
        self.assertIn(listed, guide)
        self.assertIn(f"{hold.group(1)} ms", guide)


if __name__ == "__main__":
    unittest.main()
