"""Check the rendered DDD example and run its actual firmware schedule and unpacker on macOS."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import agenda
from render_badge import pack_panel


def portrait(path):
    # The Swift renderer emits unfiltered, one-bit grayscale PNG rows.
    data = path.read_bytes()
    assert data[24:29] == bytes([1, 0, 0, 0, 0])
    pos, compressed = 8, bytearray()
    while pos < len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        if data[pos + 4:pos + 8] == b"IDAT":
            compressed.extend(data[pos + 8:pos + 8 + length])
        pos += 12 + length
    rows = zlib.decompress(compressed)
    assert len(rows) == 61 * 800 and not any(rows[::61])
    return b"".join(rows[i + 1:i + 61] for i in range(0, len(rows), 61))


def check(frames):
    example = ROOT / "examples/ddd-brisbane-2026"
    badge = json.loads((example / "badge.json").read_text())
    slots = json.loads((example / badge["agenda"]).read_text())
    agenda.validate(badge, slots)
    for invalid in ([], slots[::-1], slots + slots[-1:]):
        try:
            agenda.validate(badge, invalid)
        except ValueError:
            continue
        raise AssertionError("Accepted an invalid schedule")
    for slot in ("now-07", "now-08", "saved-07", "saved-08"):
        svg = (frames / f"{slot}.svg").read_text()
        assert "1:50 pm" in svg and "Lunch" not in svg
    assert "Lunch" in (frames / "agenda-08.svg").read_text()
    assert "YOUR TALK" in (frames / "agenda-10.svg").read_text()
    assert "CLOCK UNSET" in (frames / "saved-05.svg").read_text()
    manifest = json.loads((frames / "manifest.json").read_text())
    assert [f["url"] for f in manifest["frames"] if "url" in f] == [l["url"] for l in badge["links"]] * 4
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "check"
        subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", frames,
                        "-I", ROOT / "firmware/waveshare/agenda", ROOT / "tests/schedule.cpp", "-o", exe], check=True)
        raw = subprocess.check_output([exe])
    assert len(raw) == len(manifest["frames"]) * 48000
    for index, frame in enumerate(manifest["frames"]):
        png = portrait(frames / (frame["file"] + ".png"))
        assert pack_panel(png, 480, 800, manifest["panel"]) == raw[index * 48000:(index + 1) * 48000], frame
    print("PASS schedule, controls, clock loss, lunch, 61/61 firmware frames match PNGs")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
