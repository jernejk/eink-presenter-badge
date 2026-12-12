# Build an event badge

This repository separates the event facts, the artwork and the display integration. Use `badge.json` for the event, `layout.svg` for the design, and a file in [profiles](profiles/) for the exact device. The provided adapter targets Waveshare ESP32-S3-ePaper-3.97.

## Pick a starting point

Use [role cards](examples/roles/) for attendees, presenters and organisers. For a live event confirm the role and public destination before selecting the first QR. Keep the fictional examples separate from real event data. See [Sessionize](docs/sessionize.md) for a local schedule import. Use [DDD](examples/ddd-brisbane-2026/) for custom artwork and offline navigation.

## Create or update an example

1. Confirm the display model and revision, intended orientation, presenter name, event, date, local time, room and links. Verify the event listing and speaker's public page independently. Keep the source URLs in the example. Mark inferred schedule details as such and omit unknown details.
2. Start from the closest [example](examples/). Copy its event file and layout. Separate the speaker identity, session details and links visually. Use high-contrast art at native size. Prioritize a name people can read from a few steps back.
3. Keep a large white, square `qr-box` and a `link-menu` as top-level rectangular placeholders. The renderer supplies a QR with a four-module quiet zone and highlights the active row while keeping the other labels visible. Edit the layout for the panel's dimensions, including plausible long names and links.
4. Render with `python3 -B tools/render_badge.py <badge.json> --profile <profile.json> --out <folder>`. The SVG defaults to `layout.svg` next to the badge file. Inspect every 1-bit PNG at native size, including word wrapping, quiet zone and selected indicators. Use the decoded URL and the expected link in `manifest.json` to verify each frame.
5. For compiled output, follow the device's build guide. Use the vendor-supported driver and exact board settings. Flash only when requested. After flashing, verify orientation, click and hold, and scan at least the primary QR with a phone. Report build, simulator and hardware results separately.

## Badge fields

- `version` is `1`.
- `nickname`, `name`, `role`, `event` and `date_label` are presentation text.
- `date` uses `YYYY-MM-DD`. `start` and `end` are local `HH:MM`. Use an IANA `timezone`, such as `Australia/Brisbane`. Keep `venue`, `room` and `room_number` separately when known.
- `title_lines` are deliberate line breaks for the example layout. `subtitle` and `time_label` are the visible description and time.
- `links` contains one to four records. Each has a stable lowercase `id`, a `label`, one or two short `display` lines, and the full HTTPS `url`. `default_link` selects the frame after boot.
- `sources` lists URLs for the public facts.

Text nodes in the SVG can use `{{nickname}}`, `{{name}}` and any other string field. Derived tokens include `{{event_upper}}`, `{{role_upper}}` and `{{title_1}}` onward. Use an explicit width, height and viewBox matching the profile. Set `data-ink` and `data-paper` on the menu placeholder. Keep all SVG assets local and embedded as geometry.

## Add a display or interaction

Use the [profile guide](profiles/README.md) to add a display. A similar product name alone cannot establish panel timing, pin assignments, orientation or flash layout.

The link-only badge redraws on link changes. The agenda sketch also redraws when its visible schedule or stamp changes. For timed states or an agenda, keep the schedule and clock handling separate from the artwork. Use the event timezone, show an honest fallback when the clock is missing, and let the presenter return to their badge in one action. Build and verify those features on the target hardware before describing them as supported.

Keep public URLs and example assets in git. Keep device backups, network credentials and build output local.
