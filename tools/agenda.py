"""Offline schedule pages for the 480 × 800 portrait layout."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from html import escape
import re
import textwrap


def minutes(value):
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError(f"Expected HH:MM, got {value!r}")
    return int(value[:2]) * 60 + int(value[3:])


def shift_minutes(badge):
    """The device RTC stays on Brisbane time. Translate the single local event day."""
    day = date.fromisoformat(badge["date"])
    zone = ZoneInfo(badge["timezone"])
    start = datetime(day.year, day.month, day.day, tzinfo=zone)
    offsets = {(start + timedelta(hours=h)).utcoffset() for h in range(24)}
    if len(offsets) != 1:
        raise ValueError("Clock changes on the event date require a custom schedule")
    return int(offsets.pop().total_seconds() // 60) - 600


def validate(badge, slots):
    day = date.fromisoformat(badge["date"])
    if not 2000 <= day.year <= 2099:
        raise ValueError("Agenda RTC support requires a date in 2000–2099")
    shift_minutes(badge)
    if minutes(badge["start"]) >= minutes(badge["end"]):
        raise ValueError("Talk must finish after its start on the same day")
    stamps = badge["stamps"]
    if not isinstance(stamps, list) or len(stamps) != 4 or not all(isinstance(s, str) and s.strip() for s in stamps):
        raise ValueError("Provide neutral, before, live and after stamps")
    if not slots:
        raise ValueError("Agenda needs at least one slot")
    last = -1
    for slot in slots:
        start = minutes(slot["start"])
        if start <= last or not 1 <= len(slot["sessions"]) <= 4:
            raise ValueError("Use increasing start times and one to four sessions per slot")
        last = start
        for s in slot["sessions"]:
            room = s["room"].split()
            if (not s["title"].strip() or len(s["room"]) > 13 or len(s["speaker"]) > 38
                    or (room and len(room[-1]) > 4)):
                raise ValueError(f"Check title, room or speaker at {slot['start']}")


def clock(slot):
    hour, minute = divmod(minutes(slot["start"]), 60)
    return f"{hour % 12 or 12}:{minute:02} {'pm' if hour >= 12 else 'am'}"


def rect(x, y, w, h, color="black"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>'


def label(x, y, value, size, *, white=False, right=False, mono=False, bold=True):
    font = "Menlo" if mono else "Arial"
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" '
            f'font-weight="{700 if bold else 400}" text-anchor="{"end" if right else "start"}" '
            f'fill="{"white" if white else "black"}">{escape(value)}</text>')


def lines(x, y, value, width, size, limit):
    wrapped = textwrap.wrap(value, width, break_on_hyphens=False)
    if len(wrapped) == 2:
        # Keep short final words with the previous phrase.
        for i in range(len(value) // 2, width):
            balanced = textwrap.wrap(value, i, break_on_hyphens=False, break_long_words=False)
            if len(balanced) == 2 and max(map(len, balanced)) <= width:
                wrapped = balanced
                break
    if len(wrapped) > limit:
        raise ValueError(f"Shorten the agenda title: {value}")
    return "".join(label(x, y + i * (size + 4), line, size) for i, line in enumerate(wrapped))


def page(badge, heading, tag, body, hint):
    return "".join([
        '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="800" viewBox="0 0 480 800">',
        rect(0, 0, 480, 800, "white"), rect(12, 12, 456, 100),
        label(28, 42, badge["event"].upper(), 20, white=True),
        label(452, 42, badge["date_label"], 16, white=True, right=True),
        rect(28, 54, 424, 2, "white"), label(26, 95, heading, 36, white=True),
        label(452, 92, tag, 17, white=True, right=True, mono=True),
        body, rect(20, 738, 440, 3),
        label(24, 772, hint, 16, mono=True), label(456, 772, "BOOT  PROFILE", 16, mono=True, right=True),
        "</svg>",
    ])


def full(badge, slots, index):
    slot = slots[index]
    sessions = slot["sessions"]
    body = label(22, 170, clock(slot), 48)
    body += label(454, 166, "PROGRAM", 18, right=True, mono=True)
    body += rect(24, 188, 432, 2) + rect(24, 184, round(432 * (index + 1) / len(slots)), 8)
    for i, s in enumerate(sessions):
        y = 204 + i * 127
        own = badge["role"] in ("Presenter", "Speaker") and s["speaker"] == badge["name"]
        if s["room"]:
            body += rect(24, y, 158, 28) + label(32, y + 20, s["room"].upper(), 17, white=True, mono=True)
        if own:
            body += label(454, y + 21, "YOUR TALK", 18, right=True, mono=True)
        if len(sessions) == 1:
            body += lines(24, y + 86, s["title"], 22, 32, 3)
            body += label(24, y + 186, s["speaker"], 20, bold=False)
            if index + 1 < len(slots):
                following = slots[index + 1]
                body += rect(24, 424, 432, 2)
                body += label(24, 462, "UP NEXT", 18, mono=True)
                body += label(456, 462, clock(following), 24, right=True)
                body += session_rows(following, badge, 484)
        else:
            body += lines(24, y + 56, s["title"], 33, 22, 2)
            body += label(24, y + 109, s["speaker"], 18, bold=False)
        if i + 1 < len(sessions):
            body += rect(24, y + 117, 432, 1)
    body += label(24, 727, "Clock unset? Click to save this slot.", 16, bold=False)
    return page(badge, "Full agenda", f"{index + 1:02} / {len(slots):02}", body, "UP/DOWN  BROWSE")


def session_rows(slot, badge, y):
    body = ""
    for i, s in enumerate(slot["sessions"]):
        row = y + i * 60
        code = s["room"].split()[-1] if s["room"].strip() else ""
        own = badge["role"] in ("Presenter", "Speaker") and s["speaker"] == badge["name"]
        if code:
            body += rect(22, row, 68, 36)
            if not own:
                body += rect(24, row + 2, 64, 32, "white")
            body += label(32, row + 25, code, 20, mono=True, white=own)
        body += lines(102 if code else 24, row + 16, s["title"], 31, 19, 2)
        if i + 1 < len(slot["sessions"]):
            body += rect(22, row + 49, 436, 1)
    return body


def summary(badge, slots, index, saved=False):
    count = len(slots)
    zone = "AEST" if badge["timezone"] == "Australia/Brisbane" else "LOCAL TIME"
    if saved and index < 0:
        body = label(24, 222, "No slot saved", 38)
        for i, instruction in enumerate(("Press Down for the full agenda.", "Browse with Up and Down.",
                                         "Click to save a slot.")):
            body += label(24, 292 + i * 48, instruction, 24, bold=False)
        return page(badge, "Agenda", "CLOCK UNSET", body, "DOWN  FULL AGENDA")
    if index == count:
        body = label(24, 232, "Event finished", 42)
        body += label(24, 284, "Browse the full agenda with Down.", 23, bold=False)
        return page(badge, "Now / next", zone, body, "DOWN  FULL AGENDA")
    following = next((i for i in range(index + 1, count) if not slots[i].get("skip_summary")), count)
    body = ""
    for y, n, title in [(130, index, "SAVED" if saved else "NOW"),
                        (432, following, "AFTER" if saved else "NEXT")]:
        slot = slots[n] if 0 <= n < count else None
        body += rect(20, y, 440, 44) + label(32, y + 31, title, 24, white=True)
        if not slot:
            message = "Before registration" if n < 0 else "No more sessions"
            body += label(26, y + 128, message, 26)
            continue
        body += label(448, y + 32, clock(slot), 30, white=True, right=True)
        if slot.get("skip_summary"):
            body += label(26, y + 128, "No talks in this slot", 28)
            continue
        if len(slot["sessions"]) == 1:
            session = slot["sessions"][0]
            body += lines(26, y + 102, session["title"], 24, 28, 3)
            body += label(26, y + 210, session["room"], 18, mono=True)
            body += label(26, y + 240, session["speaker"], 19, bold=False)
        else:
            body += session_rows(slot, badge, y + 56)
    return page(badge, "Saved slot" if saved else "Now / next", "CLOCK UNSET" if saved else zone,
                body, "DOWN  FULL AGENDA")


def pages(badge, slots):
    # Firmware indexes these three contiguous groups by slot. Index -1 is before registration.
    for i in range(len(slots)):
        yield f"agenda-{i + 1:02}", full(badge, slots, i)
    for i in range(-1, len(slots) + 1):
        yield f"now-{i + 1:02}", summary(badge, slots, i)
    for i in range(-1, len(slots)):
        yield f"saved-{i + 1:02}", summary(badge, slots, i, True)
