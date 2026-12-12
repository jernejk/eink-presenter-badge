# Make a badge for your role

**River City Dev Day is fictional.** The three cards share a [mock program](agenda.json). The example.org links are placeholders. Replace them before sharing or flashing a badge.

| [Attendee](attendee.json) | [Presenter](presenter.json) | [Organiser](organiser.json) |
| --- | --- | --- |
| ![Alex asking about slow queries](attendee.png) | ![Alex presenting in R101](presenter.png) | ![Alex helping first-time visitors](organiser.png) |
| Lead with something people can ask about. Offer a public profile. | Put the session and room beside your name. Lead with slides or code. | Help people find the program, venue and feedback form. |

## Make a copy

Run from the repo root. Change the filename to pick a role.

```sh
mkdir -p build/mine
cp examples/roles/attendee.json build/mine/card.json
cp examples/roles/agenda.json build/mine/agenda.json
python3 -B tools/make_badge.py build/mine/card.json --out build/mine/render
open build/mine/render/preview.html
```

Edit the **input** card and rerun the last two commands. The renderer replaces generated files. For a quick evening meetup, remove `agenda`, `start` and `end` from the card. Open the first PNG in the output directory instead of the clock preview. A link-only badge needs no clock.

- Use `Attendee`, `Presenter` or `Organiser`. Put a short first name or initials in `nickname`, and your preferred full name in `name`. Give the event a short label. Use a local date like `2026-09-12` and a timezone like `Australia/Brisbane`.
- Use exactly two short `title_lines` and a one-line `subtitle`. The template sizes the text conservatively. Check long names and widths in the native 480 × 800 PNG.
- Each of one to four links is a three-item list, for example `["Slides", "example.org|/talk", "https://example.org/talk"]`. Use a short unique label. A vertical bar splits the printed address over two lines. The QR encodes the complete HTTPS URL. The first link is selected at boot.
- Keep public source URLs in `sources`. Never put a private ticket, check-in QR, attendee list or host dashboard on a public badge.
- The [Sessionize instructions](../../docs/sessionize.md) cover importing and checking the agenda. For custom art, copy the generated `badge.json` and `layout.svg` plus any agenda to a new folder and use `tools/render_badge.py` there. The generated manifest and frames work with the [build tool](../../profiles/waveshare-esp32-s3-epaper-397.md).
