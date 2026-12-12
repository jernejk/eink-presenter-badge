"""Render a badge layout, verify every QR, and pack the selected panel's frames."""

import argparse
import base64
from datetime import date, timedelta
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

import agenda

ROOT = Path(__file__).resolve().parents[1]
SVG = "{http://www.w3.org/2000/svg}"
ET.register_namespace("", SVG[1:-1])


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_badge(path):
    badge = read_json(path)
    if badge["version"] != 1:
        raise ValueError("Expected badge spec version 1")
    links = badge["links"]
    if not 1 <= len(links) <= 4:
        raise ValueError("The example layouts take one to four links")
    ids = [link["id"] for link in links]
    if len(set(ids)) != len(ids) or badge["default_link"] not in ids:
        raise ValueError("Give each link a unique ID and choose an existing default")
    for link in links:
        url = urlsplit(link["url"])
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", link["id"]):
            raise ValueError(f"Invalid ID: {link['id']}")
        if url.scheme != "https" or not url.hostname or url.username or url.password:
            raise ValueError(f"Use a public HTTPS destination for {link['id']}")
        if not 1 <= len(link["display"]) <= 2:
            raise ValueError(f"Use one or two display lines for {link['id']}")
    return badge


def load_layout(path, badge, width, height):
    tokens = {key: value for key, value in badge.items() if isinstance(value, str)}
    tokens.update({f"title_{index}": line for index, line in enumerate(badge["title_lines"], 1)})
    tokens.update(event_upper=badge["event"].upper(), role_upper=badge["role"].upper())
    drawing = ET.parse(path).getroot()
    if (drawing.tag != SVG + "svg" or drawing.get("width") != str(width) or
            drawing.get("height") != str(height) or drawing.get("viewBox") != f"0 0 {width} {height}"):
        raise ValueError(f"Layout must use the {width}x{height} canvas from the profile")
    for node in drawing.iter():
        if node.tag in {SVG + name for name in ("script", "image", "foreignObject", "style", "use")}:
            raise ValueError("Use self-contained SVG geometry and text")
        if node.text:
            node.text = re.sub(r"\{\{([a-z0-9_]+)\}\}", lambda m: tokens[m[1]], node.text)
    return drawing


def append(element, kind, **attrs):
    return ET.SubElement(element, SVG + kind, {key.replace("_", "-"): str(value) for key, value in attrs.items()})


def replace_mark(drawing, marker_id, width, height):
    marks = [(parent, child) for parent in drawing.iter() for child in parent if child.get("id") == marker_id]
    if len(marks) != 1:
        raise ValueError(f"Expected one {marker_id} rectangle")
    parent, mark = marks[0]
    x, y, w, h = (int(mark.get(key)) for key in ("x", "y", "width", "height"))
    if parent is not drawing or x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > width or y + h > height:
        raise ValueError(f"{marker_id} must be a top-level rectangle inside the canvas")
    group = ET.Element(SVG + "g")
    parent.insert(list(parent).index(mark), group)
    parent.remove(mark)
    return group, mark.attrib, x, y, w, h


def draw_qr(group, box, rows, minimum):
    x, y, width, height = box
    if width != height:
        raise ValueError("Use a square QR box")
    dark = [(i, j) for j, row in enumerate(rows) for i, bit in enumerate(row) if bit == "1"]
    left = min(i for i, _ in dark)
    top = min(j for _, j in dark)
    size = max(i for i, _ in dark) - left + 1
    module = width // (size + 8)
    if module < minimum:
        raise ValueError("QR modules are too small. Enlarge the box or use a shorter HTTPS link.")
    pad = (width - module * (size + 8)) // 2 + 4 * module
    path = "".join(
        f"M{x + pad + (i - left) * module} {y + pad + (j - top) * module}h{module}v{module}h-{module}z"
        for i, j in dark
    )
    append(group, "rect", x=x, y=y, width=width, height=height, fill="#fff")
    append(group, "path", d=path, fill="#000", shape_rendering="crispEdges")
    return module


def draw_menu(group, attrs, box, links, selected):
    x, y, width, height = box
    ink, paper = attrs["data-ink"], attrs["data-paper"]
    gap = 9
    row = min(54, (height - gap * (len(links) - 1)) // len(links))
    if row < 50:
        raise ValueError("Allow a 50px row for each link and a 9px gap")
    y += (height - (row + gap) * len(links) + gap) // 2
    for index, link in enumerate(links):
        active = index == selected
        fg, bg = (paper, ink) if active else (ink, paper)
        append(group, "rect", x=x, y=y, width=width, height=row, fill=bg, stroke=ink, stroke_width=2)
        append(group, "text", x=x + 9, y=y + 21, fill=fg, font_family="Arial, sans-serif",
               font_size=19, font_weight=700).text = link["label"]
        if active:
            arrow_x, arrow_y = x + width - 17, y + 13
            append(group, "path", d=f"M{arrow_x} {arrow_y}l6 5-6 5z", fill=fg)
        for line_index, line in enumerate(link["display"]):
            if len(line) * 8.5 > width - 18:
                raise ValueError(f"Display text for {link['id']} exceeds the menu row")
            baseline = 39 if len(link["display"]) == 1 else 34 + 12 * line_index
            append(group, "text", x=x + 9, y=y + baseline, fill=fg,
                   font_family="monospace", font_size=14).text = line
        y += row + gap


def pack_panel(portrait, width, height, panel):
    w, h, rotation = panel["width"], panel["height"], panel["rotation"]
    if panel["format"] != "mono1-msb-white" or rotation not in (0, 90, 180, 270):
        raise ValueError("This packer handles rotated, white-is-one, MSB-first monochrome panels")
    if (w, h) != ((height, width) if rotation in (90, 270) else (width, height)):
        raise ValueError("Panel and canvas sizes do not match the rotation")
    input_stride, stride = (width + 7) // 8, (w + 7) // 8
    if len(portrait) != input_stride * height:
        raise ValueError("Unexpected portrait buffer length")
    frame = bytearray([255]) * (stride * h)
    for y in range(height):
        for x in range(width):
            if portrait[y * input_stride + x // 8] & (128 >> (x % 8)):
                continue
            if rotation == 0:
                px, py = x, y
            elif rotation == 90:
                px, py = height - 1 - y, x
            elif rotation == 180:
                px, py = width - 1 - x, height - 1 - y
            else:
                px, py = y, width - 1 - x
            frame[py * stride + px // 8] &= ~(128 >> (px % 8))
    return frame


def compress(frame):
    """Each control byte stores count minus one. High bit means repeat the next byte."""
    runs = re.finditer(rb"(.)\1{2,127}", frame, re.DOTALL)
    data = bytearray()
    pos = 0
    for run in runs:
        while pos < run.start():
            size = min(128, run.start() - pos)
            data.append(size - 1)
            data.extend(frame[pos:pos + size])
            pos += size
        data.extend((128 + len(run[0]) - 1, frame[pos]))
        pos = run.end()
    while pos < len(frame):
        size = min(128, len(frame) - pos)
        data.append(size - 1)
        data.extend(frame[pos:pos + size])
        pos += size
    return data


def write_header(path, frames, default, badge, slots):
    lines = ["#pragma once", "#include <stdint.h>", f"constexpr unsigned kBadgeStart = {default};"]
    if slots:
        starts = ", ".join(str(agenda.minutes(s["start"])) for s in slots)
        lines += [f"constexpr int kEventDate = {int(badge['date'].replace('-', ''))};",
                  f"constexpr int kStart = {agenda.minutes(badge['start'])};",
                  f"constexpr int kEnd = {agenda.minutes(badge['end'])};",
                  f"constexpr int kStarts[] = {{{starts}}};",
                  f"constexpr int kLinks = {len(badge['links'])};",
                  f'constexpr char kSlotKey[] = "slot-{badge["date"][2:].replace("-", "")}";']
        shift = agenda.shift_minutes(badge)
        if shift:
            day = date.fromisoformat(badge["date"])
            lines.append(f"#define EVENT_SHIFT_MINUTES ({shift})")
            for label, delta in (("Previous", -1), ("Following", 1)):
                adjacent = day + timedelta(days=delta)
                lines.append(f"constexpr int k{label}Day = {adjacent:%Y%m%d};")
        packed = bytearray()
        offsets = [0]
        for frame in frames:
            packed.extend(compress(frame))
            offsets.append(len(packed))
        lines.append("constexpr unsigned kOffsets[] = {" + ", ".join(map(str, offsets)) + "};")
        frames = [packed]
    lines.append(f"constexpr uint8_t kBadgeFrames[{len(frames)}][{len(frames[0])}] = {{")
    for frame in frames:
        lines.append("  {")
        for start in range(0, len(frame), 20):
            lines.append("    " + ", ".join(f"0x{b:02x}" for b in frame[start : start + 20]) + ",")
        lines.append("  },")
    lines.append("};")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def render(args, directory):
    badge = read_badge(args.badge)
    profile = read_json(args.profile)
    width, height = profile["canvas"]["width"], profile["canvas"]["height"]
    links = badge["links"]
    urls = [link["url"] for link in links]
    swift = ["swift", str(ROOT / "tools" / "ink.swift")]
    matrices = json.loads(subprocess.check_output([*swift, "qr", *urls]))
    if len(matrices) != len(links):
        raise ValueError("Expected one QR matrix per link")
    slots = []
    if "agenda" in badge:
        slots = read_json(args.badge.parent / badge["agenda"])
        agenda.validate(badge, slots)
        if (width, height) != (480, 800):
            raise ValueError("The agenda layout needs a 480 × 800 canvas")
    frames = []
    for phase, stamp in enumerate(badge["stamps"] if slots else [""]):
        for selected, (link, matrix) in enumerate(zip(links, matrices)):
            drawing = load_layout(args.layout, dict(badge, stamp=stamp), width, height)
            qr, _, *box = replace_mark(drawing, "qr-box", width, height)
            module = draw_qr(qr, box, matrix, profile["minimum_qr_module_px"])
            menu, attrs, *box = replace_mark(drawing, "link-menu", width, height)
            draw_menu(menu, attrs, box, links, selected)
            file = f"{selected:02d}-{link['id']}" + ("", "-before", "-live", "-after")[phase]
            ET.ElementTree(drawing).write(directory / f"{file}.svg", encoding="unicode")
            frames.append({"file": file, "url": link["url"], "qr_module_px": module})
    if slots:
        for file, svg in agenda.pages(badge, slots):
            (directory / f"{file}.svg").write_text(svg, encoding="utf-8")
            frames.append({"file": file})
    (directory / "request.json").write_text(json.dumps(dict(width=width, height=height, frames=frames)))
    subprocess.run([*swift, "render", str(directory)], check=True)
    buffers = [
        pack_panel((directory / f"{frame['file']}.mono").read_bytes(), width, height, profile["panel"])
        for frame in frames
    ]
    default = next(index for index, link in enumerate(links) if link["id"] == badge["default_link"])
    write_header(directory / "BadgeFrames.h", buffers, default, badge, slots)
    manifest = {"display": profile["id"], "canvas": profile["canvas"], "panel": profile["panel"],
                "start_frame": default, "agenda": bool(slots), "frames": frames}
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    args.out.mkdir(parents=True, exist_ok=True)
    for frame in frames:
        for suffix in ("svg", "png"):
            shutil.copyfile(directory / f"{frame['file']}.{suffix}", args.out / f"{frame['file']}.{suffix}")
    for file in ("manifest.json", "BadgeFrames.h"):
        shutil.copyfile(directory / file, args.out / file)
    if slots:
        preview = dict(event=badge["event"], zone=badge["timezone"], role=badge["role"], link=default, labels=[link["label"] for link in links],
                       start=agenda.minutes(badge["start"]), end=agenda.minutes(badge["end"]),
                       starts=[agenda.minutes(slot["start"]) for slot in slots], stamps=badge["stamps"],
                       images=[base64.b64encode((directory / (f["file"] + ".png")).read_bytes()).decode("ascii")
                               for f in frames])
        template = (ROOT / "tools/agenda_preview.html").read_text()
        data = json.dumps(preview).replace("<", r"\u003c")
        (args.out / "preview.html").write_text(template.replace("__DATA__", data))
    print(f"Generated {len(frames)} frames in {args.out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("badge", type=Path)
    parser.add_argument("--layout", type=Path)
    parser.add_argument("--profile", type=Path, default=ROOT / "profiles/waveshare-esp32-s3-epaper-397.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.layout = args.layout or args.badge.with_name("layout.svg")
    with tempfile.TemporaryDirectory(prefix="eink-badge-") as directory:
        render(args, Path(directory))


if __name__ == "__main__":
    main()
