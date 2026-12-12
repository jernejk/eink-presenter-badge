"""Convert a local Sessionize Sessions JSON export into one day of agenda slots."""
import argparse
from datetime import date, datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def local(value, zone):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Timestamp has no UTC offset. Confirm the export timezone before converting.")
    return stamp.astimezone(zone)


def convert(groups, day, zone, skip=()):
    if not isinstance(groups, list) or not all(isinstance(g, dict) and "sessions" in g for g in groups):
        raise ValueError("Expected the grouped Sessionize Sessions view")
    slots, seen, ends = {}, set(), {}
    for group in groups:
        for item in group["sessions"]:
            if not item.get("startsAt"):
                raise ValueError(f"Unscheduled session {item['id']}. Check the published schedule.")
            start = local(item["startsAt"], zone)
            if start.date() != day:
                continue
            key = (item["id"], start, item.get("room"))
            if key in seen:
                continue
            seen.add(key)
            minute = start.strftime("%H:%M")
            if start.second or start.microsecond:
                raise ValueError(f"Round the start at {minute} to a whole minute")
            if item.get("endsAt"):
                end = local(item["endsAt"], zone)
                if end <= start or end.date() != day:
                    raise ValueError(f"Check the end time at {minute}")
                ends.setdefault(minute, set()).add(end.strftime("%H:%M"))
            sessions = slots.setdefault(minute, [])
            sessions.append(dict(room=item.get("room") or "", title=item["title"].strip(),
                                 speaker=", ".join(p["name"] for p in item.get("speakers") or [])))
            if len(sessions) > 4:
                raise ValueError(f"Choose up to four tracks at {minute} in the local export")
    if not slots:
        raise ValueError("No scheduled sessions on that local date")
    if not set(skip) <= slots.keys():
        raise ValueError("A skipped time does not match a local slot")
    starts = sorted(slots)
    for start, following in zip(starts, starts[1:]):
        if ends.get(start) and ends[start] != {following}:
            raise ValueError(f"Gap or overlap after {start}. Add a break or align tracks in the local export.")
    return [dict(start=t, sessions=slots[t], **({"skip_summary": True} if t in skip else {})) for t in starts]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("--date", required=True, type=date.fromisoformat)
    parser.add_argument("--timezone", required=True)
    parser.add_argument("--skip", action="append", default=[], help="local HH:MM to skip in Now / Next")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        slots = convert(json.loads(args.export.read_text(encoding="utf-8-sig")), args.date,
                        ZoneInfo(args.timezone), args.skip)
    except (KeyError, ValueError, ZoneInfoNotFoundError) as error:
        parser.error(str(error))
    if args.out.resolve() == args.export.resolve():
        parser.error("Keep the original export separate from the agenda")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(slots, ensure_ascii=False, indent=2) + "\n")
    print(f"Wrote {len(slots)} slots. Check room codes, line lengths and times against the published program.")


if __name__ == "__main__":
    main()
