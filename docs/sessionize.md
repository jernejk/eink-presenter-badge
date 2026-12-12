# Turn a Sessionize schedule into a badge

The importer reads a local copy of the **Sessions** JSON view. It does not need credentials, a network connection or a Sessionize account. The [Sessionize API guide](https://sessionize.com/playbook/api/) describes the views and links to demo data.

## Try a fictional event

From the repo root on macOS, run the following with Python 3.9 or newer and Swift installed.

```sh
mkdir -p build/day
cp examples/roles/presenter.json build/day/card.json
python3 -B tools/sessionize.py examples/roles/sessions.mock.json \
  --date 2026-09-12 --timezone Australia/Brisbane --skip 13:00 \
  --out build/day/agenda.json
diff -u examples/roles/agenda.json build/day/agenda.json
python3 -B tools/make_badge.py build/day/card.json --out build/day/render
open build/day/render/preview.html
```

Expect **five slots** and an empty diff. At noon, two rooms run in parallel. Next points to the 2:15 pm session, skipping lunch. The full agenda still shows lunch. Select 2:15 pm, press Up and look for Alex's session. Change to Clock unset, browse to a different slot and click to save it. BOOT brings the profile back. The workshop on the 13th belongs to another day.

Swap `presenter.json` for `attendee.json` or `organiser.json` to use the same program with different names for the timed states. All people, links and sessions in this fixture are fictional. The example.org destinations illustrate QR encoding only.

## Use a real event

1. **Organiser** — on the event's API / Embed page, create a JSON endpoint with public schedule fields only. Use Get Code and choose the Sessions view. Save the result locally in `build/day/sessions.json`. Keep the endpoint URL, original export and custom questions out of git, QR codes and screenshots.
2. **Attendee or presenter** — ask the organiser for the published Sessions JSON. A speaker profile, call for papers or public event page alone is insufficient. If no export is available, copy the [five-slot agenda](../examples/roles/agenda.json) and transcribe the published times and rooms. For Meetup or Luma evenings a [simple card](../examples/roles/README.md) is often enough.
3. Replace the mock input path, date, IANA timezone and optional `--skip` time in the command. Check both the local day and the time against the public program. Never add a Z to an ambiguous local time. The importer converts timestamps with explicit offsets, groups simultaneous starts and deduplicates repeated session IDs in the same room and slot. Repeat `--skip HH:MM` for other breaks.
4. Review the result. Trim titles to fit and use a short room label ending in a code of at most four characters, such as `River R101`. The display accepts up to four parallel sessions. For more tracks, select the ones you want in a local copy. Add explicit breaks for gaps and choose aligned tracks for staggered sessions. The badge uses the next start as each slot boundary. The last entry stays current until the date changes, so include a closing entry.
5. Edit the role card. Set `date`, `timezone`, `start`, `end` and `agenda` relative to that card. Use the session window for a presenter and event hours for an attendee or organiser. A presenter highlight requires an exact match between `name` and the slot's `speaker` text. For a panel with multiple speakers, choose how to abbreviate the speaker line and check the result.
6. Rebuild, inspect the PNGs, check every QR against the manifest and follow the [device guide](../profiles/waveshare-esp32-s3-epaper-397.md). Repeat after a program change. All data on the badge is offline.

The input is an array of groups, each with a `sessions` array. The importer reads `id`, `startsAt`, `endsAt` when present, `title`, `room` and `speakers[].name`. Use [the mock input](../examples/roles/sessions.mock.json) to check the shape. All data, speaker lists, iCalendar and schedule grid views use different formats. The [DDD example](../examples/ddd-brisbane-2026/) was transcribed from the published program independently of Sessionize.
