"""Turn a short role card into editable badge.json, layout.svg and rendered frames."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import shutil
import tempfile
from xml.etree import ElementTree as ET

import render_badge as ink


def prepare(card, source, out):
    if card["role"] not in ("Attendee", "Presenter", "Organiser"):
        raise ValueError("Choose Attendee, Presenter or Organiser")
    event_date = date.fromisoformat(card["date"])
    titles = card["title_lines"]
    if len(titles) != 2:
        raise ValueError("Use two short lines for your question, talk or welcome")
    links = []
    for label, display, url in card["links"]:
        if not 1 <= len(label) <= 12:
            raise ValueError("Use short menu labels")
        links.append(dict(id=re.sub("[^a-z0-9]+", "-", label.lower()).strip("-"),
                          label=label, display=display.split("|"), url=url))
    if not links:
        raise ValueError("Add at least one public link")
    badge = dict(card, version=1, links=links, default_link=links[0]["id"],
                 date_label=event_date.strftime("%d %b %Y").upper(),
                 controls="CLICK NEXT / HOLD BACK" if len(links) > 1 else "SCAN THE CODE")
    if "agenda" in card:
        schedule = (source.parent / card["agenda"]).resolve()
        if schedule != (out / "agenda.json").resolve():
            shutil.copyfile(schedule, out / "agenda.json")
        badge["agenda"] = "agenda.json"
        badge["controls"] = "CLICK NEXT / HOLD BACK    UP AGENDA / DOWN NOW" if len(links) > 1 else "UP AGENDA / DOWN NOW"
        badge["stamps"] = (["CLOCK UNSET", "UPCOMING", "IN SESSION", "FINISHED"] if card["role"] == "Presenter"
                           else ["CLOCK UNSET", "BEFORE EVENT", "EVENT OPEN", "EVENT ENDED"])
    (out / "badge.json").write_text(json.dumps(badge, indent=2, ensure_ascii=False) + "\n")
    drawing = ET.parse(ink.ROOT / "examples/roles/layout.svg")
    # Conservative width estimates for Arial. Inspect the final PNG for font substitutions.
    def fit(key, value, width, minimum):
        node = drawing.find(f".//*[@id='{key}']")
        units = sum(.32 if c in "ilI.,! ':" else .96 if c in "MW@%" or ord(c) > 255 else
                    .74 if c.isupper() else .59 for c in value)
        size = min(int(node.get("font-size")), int(width / max(1, units)))
        if size < minimum:
            raise ValueError(f"Shorten {key} or use a custom layout")
        node.set("font-size", str(size))
    fit("event", card["event"].upper(), 299, 14)
    fit("nickname", card["nickname"], 426, 42)
    fit("name", card["name"], 420, 18)
    fit("first", titles[0], 420, 23)
    fit("second", titles[1], 420, 23)
    size = min(int(drawing.find(f".//*[@id='{key}']").get("font-size")) for key in ("first", "second"))
    for key in ("first", "second"):
        drawing.find(f".//*[@id='{key}']").set("font-size", str(size))
    fit("detail", card["subtitle"], 420, 16)
    drawing.write(out / "layout.svg", encoding="unicode")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("card", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    prepare(ink.read_json(args.card), args.card, args.out)
    args.badge = args.out / "badge.json"
    args.layout = args.out / "layout.svg"
    args.profile = ink.ROOT / "profiles/waveshare-esp32-s3-epaper-397.json"
    with tempfile.TemporaryDirectory() as tmp:
        ink.render(args, Path(tmp))


if __name__ == "__main__":
    main()
