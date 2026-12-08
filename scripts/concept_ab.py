"""Tools for comparing an R concept figure (A) with a PaperBanana candidate (B).

  ratio      the supported aspect ratio nearest an image slot, and whether an image kept it or fits the slot
  textsize   text size of A and B at slide size (10th percentile of text lines); the gate B must pass
  whiten     set near-white pixels to white so no off-white panel shows on a white slide
  ab-packet  two blind reader packets in opposite orders, with headless reader commands
  ab-decide  read both readers' replies and apply the keep rule
"""
import argparse
import json
import math
import os
import shlex
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

from inspect_deck import sha256
from review_packet import CLAUDE, design_checklist, neutral_folder, scratch_folder

SUPPORTED = ("1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9", "21:9")
RATIO_TOLERANCE = 1.03     # a returned image within 3% of the requested ratio counts as that ratio
SIZE_GATE = 0.70           # B's 10th-percentile text at slide size must be at least this share of A's ...
MIN_POINTS = 11.0          # ... and at least this many points; below either, B fails without readers
NO_CAVEAT = 0.90           # from this share on, size is no longer a caveat for the readers' decision
CAP_HEIGHT = 0.72          # cap and ascender height as a share of the font size, for Arial-like faces


def ratio_value(text):
    width, height = (float(part) for part in text.split(":"))
    return width / height


def slot_size(text):
    try:
        width, height = (float(part) for part in text.lower().split("x"))
    except ValueError:
        raise SystemExit(f"give the slot as WIDTHxHEIGHT in inches, for example 12.3x5.2: {text!r}")
    return width, height


def nearest(value):
    return min(SUPPORTED, key=lambda name: abs(math.log(ratio_value(name) / value)))


def ratio(args):
    width, height = slot_size(args.slot)
    best = nearest(width / height)
    print(f"slot {width:g} x {height:g} in ({width / height:.2f}:1): request {best}")
    if not args.image:
        return 0
    requested = args.requested or best
    with Image.open(args.image) as image:
        actual = image.width / image.height
    tolerance = math.log(RATIO_TOLERANCE)
    fits_request = abs(math.log(actual / ratio_value(requested))) <= tolerance
    fits_slot = abs(math.log(actual / (width / height))) <= tolerance
    placed = min(width, height * actual)
    fill = placed * min(height, width / actual) / (width * height)
    print(f"{args.image}: {image.width} x {image.height} px is {actual:.2f}:1; placed at {placed:.2f} in wide, "
          f"{fill:.0%} of the slot")
    # An image drawn at the slot's own ratio (an R version) or a candidate that kept the request both pass.
    if fits_slot:
        note = "" if fits_request else f" (the request was {requested}, {ratio_value(requested):.2f}:1)"
        print(f"{args.image}: matches the slot within {RATIO_TOLERANCE - 1:.0%}{note}")
        return 0
    if fits_request:
        print(f"{args.image}: matches the requested {requested}")
        return 0
    print(f"{args.image}: neither the requested {requested} ({ratio_value(requested):.2f}:1) nor the slot "
          f"({width / height:.2f}:1). Rerun the candidate or crop it; a mismatched image shrinks its text in the slot.")
    return 1


def placed_width(path, slot):
    """Width in inches of an image fitted inside the slot with its aspect ratio kept."""
    width, height = slot
    with Image.open(path) as image:
        return min(width, height * image.width / image.height)


def ink_mask(pixels):
    """Text pixels by contrast with their ground, and the number of filled regions searched.

    On the white or near-white ground, text is any pixel clearly unlike white (black, grey, sky blue, yellow).
    A filled region (a box drawn in one colour) is searched separately: pixels inside it that differ from its
    colour, so white text on a coloured box and dark text on a light fill both count.
    """
    from scipy import ndimage

    quantized = (pixels // 32).astype(int)
    code = quantized[..., 0] * 64 + quantized[..., 1] * 8 + quantized[..., 2]
    white = 7 * 64 + 7 * 8 + 7
    size = code.size
    fill_pixels = np.zeros(code.shape, bool)
    holes = np.zeros(code.shape, bool)
    fills = 0
    for value in np.nonzero(np.bincount(code.ravel(), minlength=512) > 0.003 * size)[0]:
        if value == white:
            continue
        labels, _ = ndimage.label(code == value)
        for index, box in enumerate(ndimage.find_objects(labels), 1):
            region = labels[box] == index
            area = region.sum()
            if area < 0.003 * size or area < 0.5 * region.size:
                continue   # glyphs, outlines and arrows are not fills
            fills += 1
            fill_pixels[box] |= region
            holes[box] |= ndimage.binary_fill_holes(region) & ~region
    unlike_white = np.abs(pixels.astype(int) - 255).max(axis=-1) > 60
    return (unlike_white & ~fill_pixels) | (holes & ~unlike_white), fills


def text_lines(path):
    """Heights in pixels of the text lines found in an image, and the number of filled regions searched."""
    from scipy import ndimage

    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGB"))
    ink, fills = ink_mask(pixels)
    labels, _ = ndimage.label(ink, structure=np.ones((3, 3)))
    rows = ink.shape[0]
    glyphs = []
    for index, box in enumerate(ndimage.find_objects(labels), 1):
        top, bottom = box[0].start, box[0].stop
        left, right = box[1].start, box[1].stop
        height, width = bottom - top, right - left
        if height < 4 or height > rows * 0.15 or width > 3 * height:
            continue   # specks, rules, arrows and boxes
        if (labels[box] == index).sum() < 0.08 * height * width:
            continue   # thin diagonal strokes
        glyphs.append((top, bottom, left, right))
    glyphs.sort(key=lambda glyph: glyph[2])
    parent = list(range(len(glyphs)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, (top, bottom, left, right) in enumerate(glyphs):
        for j in range(i + 1, len(glyphs)):
            other = glyphs[j]
            size = max(bottom - top, other[1] - other[0])
            if other[2] > right + size:
                break
            overlap = min(bottom, other[1]) - max(top, other[0])
            if overlap >= 0.5 * min(bottom - top, other[1] - other[0]):
                parent[root(j)] = root(i)
    lines = {}
    for i, glyph in enumerate(glyphs):
        lines.setdefault(root(i), []).append(glyph[1] - glyph[0])
    heights = []
    for members in lines.values():
        if len(members) < 4:
            continue   # a word needs a few glyphs; single marks are not text
        median = float(np.median(members))
        heights.append(max(height for height in members if height <= 1.6 * median))
    return sorted(heights), fills


def smallest_point_size(path, width_in):
    with Image.open(path) as image:
        pixels_wide = image.width
    heights, fills = text_lines(path)
    if not heights:
        raise SystemExit(f"{path}: no text lines found; measure the smallest text by eye")
    to_points = width_in / pixels_wide * 72 / CAP_HEIGHT
    return heights[0] * to_points, float(np.percentile(heights, 10)) * to_points, len(heights), fills


def textsize(args):
    slot = slot_size(args.slot)
    sizes = {}
    # The comparison uses the 10th percentile of text-line sizes: the single smallest line is often a stray mark
    # read as text (one candidate's "smallest" line was 4.5 pt where its text matched the R size by eye).
    for name, path, width, given in (("A", args.a, args.a_width, args.a_pt), ("B", args.b, args.b_width, None)):
        if given:
            sizes[name] = given
            print(f"{name}: text {given:.1f} pt (given)")
            continue
        width = width or placed_width(path, slot)
        smallest, tenth, count, fills = smallest_point_size(path, width)
        sizes[name] = tenth
        print(f"{name}: {path} placed {width:.2f} in wide; 10th percentile {tenth:.1f} pt, smallest line "
              f"{smallest:.1f} pt ({count} text lines, {fills} filled regions searched)")
    share = sizes["B"] / sizes["A"]
    passed = share >= SIZE_GATE and sizes["B"] >= MIN_POINTS
    if not passed:
        verdict = (f"fails the gate (at least {SIZE_GATE:.0%} of A and {MIN_POINTS:g} pt): keep A, no readers needed")
    elif share < NO_CAVEAT:
        verdict = "passes the gate; B's text is smaller than A's, so readers decide with the size gap noted in the record"
    else:
        verdict = "passes; size is no caveat"
    print(f"B's text is {share:.0%} of A's at the 10th percentile ({sizes['B']:.1f} pt): {verdict}. The sizes are "
          "estimates from glyph heights; check text on coloured fills, gradients and icons by eye at slide size, "
          "and look again when a result sits near the gate.")
    return 0 if passed else 1


def whiten(args):
    from scipy import ndimage

    with Image.open(args.image) as image:
        pixels = np.asarray(image.convert("RGB")).copy()
    near = (pixels >= args.min).all(axis=-1) & ~(pixels == 255).all(axis=-1)
    labels, count = ndimage.label(near)
    rows, columns = near.shape
    border = set(np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))) - {0}
    sizes = ndimage.sum(near, labels, range(1, count + 1))
    # The canvas is the near-white area touching the image edge. An enclosed area of the same colour is just the
    # canvas inside a box; one of a different near-white colour is a light fill that whitening removes.
    canvas = np.isin(labels, list(border))
    canvas_colour = np.median(pixels[canvas], axis=0) if canvas.any() else np.array([255, 255, 255])
    fills = []
    for index, size in enumerate(sizes, 1):
        if index in border or size <= 0.002 * rows * columns:
            continue
        colour = np.median(pixels[labels == index], axis=0)
        if np.abs(colour - canvas_colour).max() > 2:
            fills.append((index, int(size)))
    pixels[near] = 255
    Image.fromarray(pixels).save(args.output)
    print(f"wrote {args.output}: {near.sum() / near.size:.1%} of pixels set to white (all channels >= {args.min})")
    for index, size in fills:
        ys, xs = np.nonzero(labels == index)
        print(f"  light fill of {size} px at x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()} turned white; "
              f"keep fills darker than {args.min} in the brief, or check that its outline still groups the content")
    return 0


BRIEF = """You are seeing one slide from a research progress talk in two versions, X.png and Y.png. They carry the same \
title and the same information but draw the figure differently. before.png and after.png are the neighbouring \
slides, for context only. You know nothing else about the project; use only the files in this folder.

Reply with:
1. For X, then for Y: what the slide says, in two plain sentences, as you would retell it to a colleague.
2. For each version: any word, arrow, grouping or label you misread, could not follow, or that seems wrong or \
contradictory. Quote it.
3. Which version gets its message across faster and more accurately for a viewer seeing it for a few seconds \
during a talk: X, Y, or tie. Give the reason in two or three sentences.
4. For each version, findings against checklist.md, each marked Important or Nit, one line each.
5. Last line, exactly: {"prefer": "X|Y|tie", "misread_X": <count>, "misread_Y": <count>, "important_X": <count>, \
"important_Y": <count>}"""


def ab_packet(args):
    parent = scratch_folder("ab.") if args.parent == "-" else neutral_folder(args.parent)
    root = Path(os.environ.get("DECK_SCRATCH") or os.environ.get("TMPDIR") or "/tmp").expanduser().resolve()
    if root.is_relative_to(parent):
        raise SystemExit(f"keep the record folder {parent} outside {root}, where the reader packets go")
    parent.mkdir(parents=True, exist_ok=True)
    if any(parent.iterdir()):
        raise SystemExit(f"use an empty folder for the comparison: {parent}")
    checklist_path, checklist = design_checklist(SimpleNamespace(design_sha256=None, design_version=None), None)
    readers = []
    for number in range(1, args.readers + 1):
        order = "AB" if number % 2 else "BA"   # odd readers see A as X, even readers see B as X
        packet = scratch_folder("packet.")   # never under the record folder, which holds the key
        x, y = (args.a, args.b) if order == "AB" else (args.b, args.a)
        files = []
        for source, name in ((x, "X.png"), (y, "Y.png"), (args.before, "before.png"), (args.after, "after.png"),
                             (checklist_path, "checklist.md")):
            (packet / name).write_bytes(Path(source).read_bytes())
            files.append({"file": name, "sha256": sha256(packet / name)})
        (packet / "out").mkdir()
        prompt = (f"Your working folder is {packet}. Open nothing outside it. Change no file in it; if you write a "
                  f"file, write it only inside its out/ folder. Your reply is the report.\n\n{BRIEF}\n")
        record = parent / f"reader-{number}.json"
        prompt_path = record.with_suffix(".prompt.txt")
        report = record.with_suffix(".report.md")
        prompt_path.write_text(prompt, encoding="utf-8")
        record.write_text(json.dumps({"cwd": str(packet), "packet_files": files, "order": order,
                                      "x": "A" if order == "AB" else "B", "report": str(report),
                                      "prompt_sha256": sha256(prompt_path)}, indent=2) + "\n", encoding="utf-8")
        readers.append(str(record))
        command = shlex.join(CLAUDE + ["--"])
        print(f"(cd {shlex.quote(str(packet))} && {command} \"$(cat {shlex.quote(str(prompt_path))})\" "
              f"> {shlex.quote(str(report))})")
    (parent / "ab.json").write_text(json.dumps({
        "a": {"file": str(Path(args.a).resolve()), "sha256": sha256(Path(args.a))},
        "b": {"file": str(Path(args.b).resolve()), "sha256": sha256(Path(args.b))},
        "checklist": checklist, "readers": readers}, indent=2) + "\n", encoding="utf-8")
    print(f"Run each command in a plain terminal (an agent session may refuse the launch), then "
          f"deck.sh review check-packet on each reader record and deck.sh concept ab-decide {parent / 'ab.json'}. "
          "The packets name neither method; keep ab.json and the records away from the readers.")
    return 0


def last_vote(report):
    """The prefer value from the last JSON object in a reply, fenced or not."""
    import re

    for line in reversed(report.read_text(encoding="utf-8").splitlines()):
        found = re.search(r"\{.*\}", line)
        if not found:
            continue
        try:
            answer = json.loads(found.group())
        except json.JSONDecodeError:
            continue
        if isinstance(answer, dict) and "prefer" in answer:
            value = str(answer["prefer"]).strip().casefold()
            if value not in ("x", "y", "tie"):
                raise SystemExit(f"{report}: prefer must be X, Y or tie, not {answer['prefer']!r}")
            return value, answer
    raise SystemExit(f"{report}: no JSON line with a prefer value")


def ab_decide(args):
    """Keep B only if at least one reader in each order prefers it and no reader prefers A. Ties do not count."""
    record = json.loads(Path(args.record).read_text(encoding="utf-8"))
    votes, misreads_b = [], 0
    for path in record["readers"]:
        reader = json.loads(Path(path).read_text(encoding="utf-8"))
        report = Path(reader["report"])
        if not report.is_file():
            raise SystemExit(f"missing reply: {report}")
        value, answer = last_vote(report)
        x = reader["x"]
        preferred = {"x": x, "y": "B" if x == "A" else "A"}.get(value, "tie")
        votes.append((x, preferred))
        misreads_b += int(answer.get("misread_X" if x == "B" else "misread_Y", 0) or 0)
        print(f"{Path(path).stem} saw {x} first: prefers {preferred}")
    orders = {x for x, _ in votes}
    keep_b = (not any(vote == "A" for _, vote in votes)
              and all(any(x == order and vote == "B" for x, vote in votes) for order in orders) and len(orders) == 2)
    if keep_b and misreads_b:
        print(f"B's {misreads_b} reported misread(s): check each against the brief; a misread the brief contradicts "
              "keeps A.")
    print("keep B (PaperBanana)" if keep_b else "keep A (R)")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("ratio")
    one.add_argument("--slot", required=True, help="image slot on the slide, WIDTHxHEIGHT in inches")
    one.add_argument("--image", type=Path)
    one.add_argument("--requested", choices=SUPPORTED)
    one.set_defaults(run=ratio)
    two = commands.add_parser("textsize")
    two.add_argument("--a", type=Path, required=True, help="R version as placed in the slot")
    two.add_argument("--b", type=Path, required=True, help="PaperBanana candidate")
    two.add_argument("--slot", required=True)
    two.add_argument("--a-width", type=float)
    two.add_argument("--b-width", type=float)
    two.add_argument("--a-pt", type=float, help="the size most of A's labels use, in points at slide size, when known from R (what the 10th percentile would read; not A's smallest text)")
    two.set_defaults(run=textsize)
    three = commands.add_parser("whiten")
    three.add_argument("image", type=Path)
    three.add_argument("output", type=Path)
    three.add_argument("--min", type=int, default=240)
    three.set_defaults(run=whiten)
    four = commands.add_parser("ab-packet")
    four.add_argument("parent", help="an empty neutral folder for the packets, or - for a new one under $DECK_SCRATCH")
    four.add_argument("--a", type=Path, required=True, help="slide render with the R figure")
    four.add_argument("--b", type=Path, required=True, help="slide render with the PaperBanana figure")
    four.add_argument("--before", type=Path, required=True)
    four.add_argument("--after", type=Path, required=True)
    four.add_argument("--readers", type=int, default=2, choices=(2, 4))
    four.set_defaults(run=ab_packet)
    five = commands.add_parser("ab-decide")
    five.add_argument("record", type=Path)
    five.set_defaults(run=ab_decide)
    args = parser.parse_args()
    if getattr(args, "parent", None) not in (None, "-"):
        args.parent = Path(args.parent)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
