"""Lock panel packing: white is one, bits are MSB first, rotation follows the profile."""

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles" / "waveshare-esp32-s3-epaper-397.json"


def load_render_badge():
    path = ROOT / "tools" / "render_badge.py"
    spec = importlib.util.spec_from_file_location("render_badge", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def mono_buffer(width, height, black):
    stride = (width + 7) // 8
    buffer = bytearray([0xFF]) * (stride * height)
    for x, y in black:
        buffer[y * stride + x // 8] &= ~(0x80 >> (x % 8))
    return bytes(buffer)


pack_panel = load_render_badge().pack_panel


class PackPanelTest(unittest.TestCase):
    def test_rotation_zero_keeps_msb_white_one(self):
        panel = {"width": 8, "height": 1, "rotation": 0, "format": "mono1-msb-white"}
        self.assertEqual(pack_panel(bytes([0xFF]), 8, 1, panel), bytes([0xFF]))
        self.assertEqual(pack_panel(bytes([0x7F]), 8, 1, panel), bytes([0x7F]))
        self.assertEqual(pack_panel(bytes([0xFE]), 8, 1, panel), bytes([0xFE]))
        wide = {"width": 16, "height": 1, "rotation": 0, "format": "mono1-msb-white"}
        self.assertEqual(pack_panel(bytes([0xFF, 0x7F]), 16, 1, wide), bytes([0xFF, 0x7F]))

    def test_each_rotation_moves_one_black_pixel(self):
        # Canvas is 4 by 3. The only black module is (1, 2), so that row is 0xBF.
        source = mono_buffer(4, 3, [(1, 2)])
        self.assertEqual(source, bytes([0xFF, 0xFF, 0xBF]))
        expectations = {
            0: (4, 3, bytes([0xFF, 0xFF, 0xBF])),
            90: (3, 4, bytes([0xFF, 0x7F, 0xFF, 0xFF])),
            180: (4, 3, bytes([0xDF, 0xFF, 0xFF])),
            270: (3, 4, bytes([0xFF, 0xFF, 0xDF, 0xFF])),
        }
        for rotation, (panel_width, panel_height, expected) in expectations.items():
            with self.subTest(rotation=rotation):
                panel = {
                    "width": panel_width,
                    "height": panel_height,
                    "rotation": rotation,
                    "format": "mono1-msb-white",
                }
                self.assertEqual(pack_panel(source, 4, 3, panel), expected)

    def test_waveshare_profile_uses_the_270_map(self):
        profile = json.loads(PROFILE.read_text(encoding="utf-8"))
        canvas, panel = profile["canvas"], profile["panel"]
        width, height = canvas["width"], canvas["height"]
        self.assertEqual(panel["format"], "mono1-msb-white")
        self.assertEqual(panel["rotation"], 270)
        self.assertEqual((panel["width"], panel["height"]), (height, width))

        packed_blank = pack_panel(mono_buffer(width, height, []), width, height, panel)
        self.assertEqual(packed_blank, bytes([0xFF]) * len(packed_blank))

        stride = (panel["width"] + 7) // 8
        for x, y in ((0, 0), (width - 1, 0), (0, height - 1)):
            with self.subTest(x=x, y=y):
                packed = pack_panel(mono_buffer(width, height, [(x, y)]), width, height, panel)
                px, py = y, width - 1 - x
                index = py * stride + px // 8
                self.assertEqual(packed[index], 0xFF & ~(0x80 >> (px % 8)))
                self.assertEqual(sum(byte != 0xFF for byte in packed), 1)

    def test_rejects_a_frame_the_packer_does_not_define(self):
        panel = {"width": 8, "height": 1, "rotation": 0, "format": "mono1-msb-white"}
        cases = {
            "format": (bytes([0xFF]), 8, 1, {**panel, "format": "mono1-lsb-black"}),
            "rotation": (bytes([0xFF]), 8, 1, {**panel, "rotation": 45}),
            "size": (bytes([0xFF]), 8, 1, {**panel, "width": 16}),
            "length": (bytes([0xFF, 0xFF]), 8, 1, panel),
        }
        for name, args in cases.items():
            with self.subTest(kind=name):
                with self.assertRaises(ValueError):
                    pack_panel(*args)


if __name__ == "__main__":
    unittest.main()
