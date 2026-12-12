"""Compile rendered frames with the official Waveshare 3.97-inch Arduino display driver."""

import argparse
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from render_badge import read_json, ROOT

FQBN = (
    "esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,FlashMode=dio,"
    "FlashSize=16M,PartitionScheme=huge_app,PSRAM=opi"
)
DRIVER_FILES = ("DEV_Config.cpp", "DEV_Config.h", "EPD_3in97.cpp", "EPD_3in97.h", "Debug.h")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", type=Path, help="output folder from render_badge.py")
    parser.add_argument("--driver", type=Path, required=True, help="vendor 02_E-Paper_Example folder")
    parser.add_argument("--out", type=Path, required=True, help="destination for the app-only binary")
    args = parser.parse_args()
    manifest = read_json(args.frames / "manifest.json")
    profile = read_json(ROOT / "profiles/waveshare-esp32-s3-epaper-397.json")
    if any(manifest[key] != profile[key] for key in ("canvas", "panel")) or manifest["display"] != profile["id"]:
        parser.error("Frames must match the Waveshare ESP32-S3-ePaper-3.97 profile")

    with TemporaryDirectory(prefix="eink-presenter-build-") as name:
        directory = Path(name)
        sketch = directory / "PresenterBadge"
        sketch.mkdir()
        for filename in DRIVER_FILES:
            shutil.copyfile(args.driver / filename, sketch / filename)
        source = ROOT / "firmware/waveshare"
        if manifest.get("agenda"):
            shutil.copyfile(source / "agenda/AgendaBadge.ino", sketch / "PresenterBadge.ino")
            shutil.copyfile(source / "agenda/Schedule.h", sketch / "Schedule.h")
        else:
            shutil.copyfile(source / "PresenterBadge.ino", sketch / "PresenterBadge.ino")
        shutil.copyfile(args.frames / "BadgeFrames.h", sketch / "BadgeFrames.h")
        binary = directory / "output"
        subprocess.run(
            ["arduino-cli", "compile", "--fqbn", FQBN, "--output-dir", str(binary), str(sketch)],
            check=True,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(binary / "PresenterBadge.ino.bin", args.out)
    print(f"Built app image: {args.out}")


if __name__ == "__main__":
    main()
