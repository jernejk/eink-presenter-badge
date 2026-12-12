# Waveshare ESP32-S3-ePaper-3.97

The presenter canvas is **480 × 800**. The vendor driver expects **800 × 480** controller memory with black pixels as zero, white pixels as one and bits ordered most-significant first. At 270° the packer sends canvas `(x, y)` to panel `(y, canvas_width − 1 − x)`. [Machine-readable profile](waveshare-esp32-s3-epaper-397.json) · [Vendor documentation](https://docs.waveshare.com/ESP32-S3-ePaper-3.97)

## Controls

The reference sketch uses wheel click on GPIO 5. Click moves forward and a hold of about 650 ms moves backward. Each end wraps. The badge boots into the link named by `default_link`, redraws on selection and puts the panel back to sleep. The optional agenda sketch uses wheel up, wheel down and BOOT on GPIO 4, 6 and 0. See the [DDD controls](../examples/ddd-brisbane-2026/).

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
  --after watchdog-reset write-flash 0x10000 build/ddd/PresenterBadge.bin
```

Check that the power-on QR matches the default, a click moves forward, a hold moves backward and an actual phone opens the selected link. The e‑ink retains its most recent image without power. Refresh and button input resume with power.

## Offline agenda and clock

Set `agenda` in the badge JSON to a sibling schedule file and include four `stamps` in neutral, before, live and after order. The layout must include `{{stamp}}`. Use one local date per build and a 480 × 800 canvas. The board keeps AEST for compatibility with the original badge. The renderer calculates the event timezone offset for the chosen date and the firmware adjusts the day and time. Dates with a daylight-saving transition are rejected. Use a link-only card on those days. Omit the agenda to use the link-only sketch.

The [schedule](../examples/ddd-brisbane-2026/agenda.json) is a list of increasing HH:MM start times. Each slot takes one to four sessions with `room`, `title` and `speaker` strings. End each nonempty room label with a space and a short room code such as S403. Use `skip_summary` for lunch. Match the badge name exactly in the speaker field to highlight the presenter's session. Inspect each render for fit. The builder packs the schedule images with run-length encoding and the board expands one 48,000-byte panel buffer at a time.

The RTC uses I²C on GPIO 41 and 42. Sync it after a power loss. Close other readers of the USB serial port first. The status command reads the board without changing the time. The sync command writes local Brisbane time from the Mac and checks the reply.

```sh
python3 -B tools/agenda_usb.py status --port /dev/cu.usbmodem101
python3 -B tools/agenda_usb.py sync --port /dev/cu.usbmodem101
```

For compatibility with the conference build, the last slot is a zero-based index in the `ddd-agenda` preferences namespace under `slot-YYMMDD`. The serial status reports one-based link and slot numbers and a zero-based frame index into the manifest. The USB commands `NEXT`, `PREV`, `UP`, `DOWN` and `BOOT` exercise navigation. Send each with a newline and use `STATUS` to confirm the resulting view.

### Repeat the DDD hardware check

The 3.97-inch reference unit has 16 MB of flash, octal PSRAM and a factory app partition at `0x10000`. Verify your own board and partition table before writing. Keep the bootloader, partition table and saved preferences intact. Use the app image only. Check that the flash tool reports a verified hash.

On 12 December 2026 the installed DDD build passed the following over USB. With the clock unset, PREV wrapped from Blog to Slides, DOWN twice reopened saved slot 5, and BOOT restored Slides. At the event times of 14:44, 14:45 and 15:30 the badge reported frames 7, 11 and 15 for Slides. For a repeatable simulation, use the time selector in the preview. After a hardware test sync the real time and check the selected link. The reference profile took about seven seconds to redraw. Physical button feel, orientation, ghosting and phone scanning still need a person at the panel.
