# Waveshare ESP32-S3-ePaper-3.97

The presenter canvas is **480 × 800**. The vendor driver expects **800 × 480** controller memory with black pixels as zero, white pixels as one and bits ordered most-significant first. At 270° the packer sends canvas `(x, y)` to panel `(y, canvas_width − 1 − x)`. [Machine-readable profile](waveshare-esp32-s3-epaper-397.json) · [Vendor documentation](https://docs.waveshare.com/ESP32-S3-ePaper-3.97)

## Controls

The reference sketch uses wheel click on GPIO 5. Click moves forward and a hold of about 650 ms moves backward. Each end wraps. The badge boots into the link named by `default_link`, redraws on selection and puts the panel back to sleep. Wheel up, wheel down and BOOT are available on GPIO 4, 6 and 0 for board-specific extensions.

## Build

Use `arduino-cli` with ESP32 Arduino core **4.0.0**. The renderer uses macOS Swift, Core Image and Vision. Obtain the vendor driver from the pinned example directory at commit `b7275c245e490c8534782af95d8943ebc240c7c2`. Pass that directory to the build script. [Official driver source](https://github.com/waveshareteam/ESP32-S3-ePaper-3.97/tree/b7275c245e490c8534782af95d8943ebc240c7c2/examples/arduino/examples/02_E-Paper_Example)

```sh
python3 -B tools/render_badge.py examples/ddd-brisbane-2026/badge.json --out build/ddd
python3 -B tools/build_waveshare.py build/ddd \
  --driver /path/to/02_E-Paper_Example --out build/ddd/PresenterBadge.bin
```

The build script uses the generated frames with the vendor display driver and the small board-specific sketch. The resulting binary contains the app image.

## Deploy to the reference board

Run `arduino-cli board list` and confirm the board and active data port. On the tested factory partition layout the app begins at `0x10000`. Keep the previous app image for rollback. Substitute your detected port in the command.

```sh
esptool --chip esp32s3 --port /dev/cu.usbmodem101 --before usb-reset \
  write-flash 0x10000 build/ddd/PresenterBadge.bin
```

Check that the power-on QR matches the default, a click moves forward, a hold moves backward and an actual phone opens the selected link. The e‑ink retains its most recent image without power. Refresh and button input resume with power.
