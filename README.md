# E-ink event badges

Wear your name, give someone a link and find your next session without unlocking a phone. Start with a role card or reproduce JK's conference badge. The Waveshare 3.97-inch ESP32-S3 is the first supported board. You can try the whole schedule on a Mac without a board.

| [Attendee](examples/roles/attendee.json) | [Presenter](examples/roles/presenter.json) | [Organiser](examples/roles/organiser.json) |
| --- | --- | --- |
| ![Fictional attendee with a profile QR](examples/roles/attendee.png) | ![Fictional presenter with a slides QR](examples/roles/presenter.png) | ![Fictional organiser with a program QR](examples/roles/organiser.png) |

## Run a mock event

Use macOS, Python 3.9+ and the Swift command-line tools. No Python packages or accounts are required. From the repository root, run

```sh
python3 -B tools/make_badge.py examples/roles/attendee.json --out build/attendee
open build/attendee/preview.html
```

Try Up for the agenda, Down for Now / Next and Hold for the previous QR. Choose a different time or simulate losing the clock. River City Dev Day uses fictional data and placeholder URLs.

[Personalise a role card](examples/roles/) · [Import a Sessionize schedule](docs/sessionize.md) · [Compile and install](profiles/waveshare-esp32-s3-epaper-397.md)

## Real events

| [DDD Brisbane 2026](examples/ddd-brisbane-2026/) | [Codex Community Brisbane](examples/codex-community-brisbane-2026-11-16/) |
| :---: | :---: |
| <img src="examples/ddd-brisbane-2026/preview.png" width="278" alt="JK's DDD Brisbane LINQ talk with a suspect lineup and Slides selected"> | <img src="examples/codex-community-brisbane-2026-11-16/preview.png" width="278" alt="JK's Codex Community Brisbane talk with a small agent timeline diagram and Slides selected"> |
| **Case File** · 5 Dec 2026 · Blue Room S403 | **Many agents. Many hours. One page.** · 16 Nov 2026 · The Precinct |

## Reproduce JK’s DDD Brisbane badge

You can give your coding agent this repository and a short brief.

> Read AGENTS.md. Make a presenter badge for my upcoming talk. Use this event listing, my public speaker page, and my slides URL. Start with the Waveshare 3.97-inch profile. Show me the native-size previews before deployment.

The workflow is also usable from a terminal. The command below renders the real conference example, including the shortened schedule from the organiser’s public agenda.

```sh
python3 -B tools/render_badge.py examples/ddd-brisbane-2026/badge.json --out build/ddd
```

Each link gets a native-size PNG and an SVG with the corresponding row highlighted. The renderer decodes every QR from its final 1-bit bitmap and exports the frames for the panel. The board cycles the links with a wheel click or goes backward with a hold. Displayed links work without Wi‑Fi on the board. The scanning phone needs connectivity to open the destination.

## Display support

| Display | Canvas | Build path |
| --- | --- | --- |
| [Waveshare ESP32-S3-ePaper-3.97](profiles/waveshare-esp32-s3-epaper-397.md) | 480 × 800 portrait, 1-bit | Arduino ESP32 |

Event content lives in `badge.json`. The layout owns typography, QR placement and the contact menu. A profile describes canvas dimensions, rotation and pixel packing. To bring up another board, follow the [display profile guide](profiles/README.md).

## Try the DDD agenda

Open `build/ddd/preview.html` after rendering. Use the event time selector to rehearse the talk, try a missing clock and browse the schedule. The preview embeds the same 1-bit PNGs used by the firmware.

[DDD Brisbane](examples/ddd-brisbane-2026/) includes a timed stamp, Now / Next and a 14-slot offline agenda. The stamp changes independently of the selected QR. If the clock loses power, the badge shows a neutral Case File stamp and labels the saved slot. The [Codex Community example](examples/codex-community-brisbane-2026-11-16/) keeps the simpler link-only sketch.

Run `python3 -B tests/check.py build/ddd` to check the DDD schedule and compare every frame from the C++ decoder with the rotated PNG pixels.

[Agent instructions](AGENTS.md) · [Waveshare build and flash guide](profiles/waveshare-esp32-s3-epaper-397.md)
