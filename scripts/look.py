"""Measure the look of a rendered deck against lib/style.json.

Everything is read from the PDF render, so inherited, copied and hand-edited text count alike. Text inside a picture is not
text in the PDF; it is judged by the size it has after placement.
"""
from collections import Counter
import json
from pathlib import Path

import pymupdf

from crop_exhibit import printed_text_pt

STYLE = json.loads((Path(__file__).resolve().parent.parent / "lib" / "style.json").read_text())
SIZES = sorted(set(STYLE["size"].values()))
COLORS = {value.upper() for value in [*STYLE["color"].values(), *STYLE["diagramColor"]]}
FLOOR = STYLE["exhibitTextFloor"]
HEADER = 1.35          # inches from the top in which a content slide carries its section tag and headline
BODY = (0.70, 1.29, 11.93, 5.43)
GRID = 0.25


def inside(box, regions, pad=0.03):
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return any(r[0] - pad <= x <= r[0] + r[2] + pad and r[1] - pad <= y <= r[1] + r[3] + pad for r in regions)


def spans(page, scale, skip):
    """Ordinary text pieces outside charts and the slide number, in inches. Superscripts are left out."""
    found = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            pieces = [span for span in line["spans"] if span["text"].strip()]
            largest = max((span["size"] for span in pieces), default=0)
            for span in pieces:
                box = [value / scale for value in span["bbox"]]
                if inside(box, skip) or span["flags"] & 1 or span["size"] < 0.75 * largest:
                    continue
                found.append(dict(text=span["text"].strip(), size=round(span["size"] * 2) / 2, color=f"{span['color']:06X}",
                                  bold=bool(span["flags"] & 16), box=box, baseline=span["origin"][1] / scale))
    return found


def header(texts, box=None, known=False):
    """The headline and the tag above it. The headline is the text in the title placeholder. A slide from elsewhere has no such
    placeholder, so there it is the largest text at the top."""
    top = [t for t in texts if t["box"][1] < HEADER and t["box"][0] < 6]
    if box:
        top = [t for t in top if inside(t["box"], [box], 0.1) or t["box"][3] <= box[1] + 0.12]
        titles = [t for t in texts if inside(t["box"], [box], 0.1)]
        if not titles:
            return None, None
    elif known or not any(t["size"] > STYLE["size"]["lead"] for t in top):   # a slide may go without a headline
        return None, None
    else:
        titles = top
    headline = max(titles, key=lambda t: (t["size"], -t["box"][1]))
    above = [t for t in top if t["box"][3] <= headline["box"][1] + 0.12 and t is not headline]
    return headline, min(above, key=lambda t: t["box"][1]) if above else None


def open_area(page, scale):
    """The largest empty rectangle of the slide body, as a share of it, and where it lies."""
    x0, y0, width, height = BODY
    raster = page.get_pixmap(dpi=36, colorspace=pymupdf.csGRAY)
    samples, stride = raster.samples, raster.stride
    cols, rows = int(width / GRID), int(height / GRID)
    per = 36
    inked = [[False] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            left, top = int((x0 + c * GRID) * per), int((y0 + r * GRID) * per)
            inked[r][c] = any(samples[y * stride + x] < 235
                              for y in range(top, min(top + int(GRID * per), raster.height))
                              for x in range(left, min(left + int(GRID * per), raster.width)))
    best, where = 0, None
    heights = [0] * cols
    for r in range(rows):
        heights = [0 if inked[r][c] else heights[c] + 1 for c in range(cols)]
        for c in range(cols):
            low = heights[c]
            for end in range(c, cols):
                low = min(low, heights[end])
                if not low:
                    break
                if low * (end - c + 1) > best:
                    best, where = low * (end - c + 1), (c, r - low + 1, end, r)
    share = best / (cols * rows)
    if not where:
        return 0, ""
    vertical = "bottom" if where[3] >= rows - 2 else "top" if where[1] <= 1 else "middle"
    side = "" if where[2] - where[0] > 0.8 * cols else " right" if where[0] > cols / 3 else " left"
    return round(share, 2), vertical + side


def printed_size(exhibit, root):
    """The crop's text size and width in print, read from the source PDF when it is at hand."""
    source = exhibit.get("source") or {}
    bounds = exhibit.get("sourceBounds") or exhibit.get("bounds")
    document, number = source.get("document"), source.get("page")
    if not (root and document and isinstance(number, int) and isinstance(bounds, list) and len(bounds) == 4):
        return None
    path = (Path(root).resolve() / document).resolve()
    if not path.is_relative_to(Path(root).resolve()) or not path.is_file():
        return None
    try:
        with pymupdf.open(path) as pdf:
            x, y, w, h = bounds
            size = printed_text_pt(pdf[number - 1], pymupdf.Rect(x, y, x + w, y + h))
            return size and size / (w / 72)
    except (IndexError, RuntimeError, ValueError):
        return None


def exhibit_size(picture, exhibit, root, height=BODY[3]):
    """(text size on the slide, can it still grow) for one placed picture, or None if its text size is not known."""
    if not exhibit or exhibit.get("kind") == "page1":
        return None
    x, y, w, h = picture
    per_inch = printed_size(exhibit, root)
    if per_inch is None and exhibit.get("textPt") and exhibit.get("dpi") and exhibit.get("pixels"):
        per_inch = exhibit["textPt"] / (exhibit["pixels"][0] / exhibit["dpi"])
    if per_inch is None:
        return None
    return per_inch * w, min(BODY[2] / w, height / h) > 1.08


def grouped(faults):
    """One line per fault, with the slides it is on."""
    by_text = {}
    for number, text in faults:
        by_text.setdefault(text, []).append(number)
    return [f"{text}: slide{'s' if len(numbers) > 1 else ''} {', '.join(map(str, dict.fromkeys(numbers)))}"
            for text, numbers in by_text.items()]


def measure(document, slides, width, root=None):
    """slides: [{ id, form, pictures: [(name, box, exhibit)], charts: [box], numbers: [box] }] in page order."""
    report, faults, notes, unmeasured, accented = [], [], [], [], []
    house = STYLE["size"], STYLE["color"]
    seen_sizes, seen_colors, tops = Counter(), Counter(), {}
    for number, (page, slide) in enumerate(zip(document, slides), 1):
        scale = page.rect.width / width
        texts = spans(page, scale, [*slide["charts"], *slide["numbers"]])
        entry = dict(slide=number, id=slide["id"], form=slide.get("form"))
        seen_sizes.update({t["size"] for t in texts})
        seen_colors.update({t["color"] for t in texts})
        for size in sorted({t["size"] for t in texts if min(abs(t["size"] - s) for s in SIZES) > 0.3}):
            faults.append((number, f"text in {size:g} pt, not a deck size"))
        for color in sorted({t["color"] for t in texts} - COLORS):
            faults.append((number, f"text in colour {color}, not a deck colour"))
        opening = slide.get("form") in {"cover", "titleWithPage1", "section", "closing"} or (number == 1 and not slide.get("form"))
        headline, tag = (None, None) if opening else header(texts, slide.get("headline"), slide.get("made_with_kit", False))
        if headline:
            entry["headline"] = dict(size=headline["size"], baseline=round(headline["baseline"], 2))
            tops.setdefault(round(headline["baseline"], 2), []).append(number)
            if abs(headline["size"] - house[0]["title"]) > 0.3:
                faults.append((number, f"the headline is {headline['size']:g} pt, not {house[0]['title']} pt"))
        if tag:
            entry["tag"] = dict(size=tag["size"], color=tag["color"])
            if abs(tag["size"] - house[0]["section"]) > 0.3 or tag["color"] != house[1]["tag"]:
                faults.append((number, f"the section tag is {tag['size']:g} pt in {tag['color']}, not {house[0]['section']} pt in {house[1]['tag']}"))
        accents = {t["text"] for t in texts if t["color"] == house[1]["accent"]}
        entry["accent_texts"] = len(accents)
        if len(accents) > 1:
            accented.append(number)
        two_lines = headline and any(t is not headline and t["size"] == headline["size"] and t["box"][1] > headline["box"][3] - 0.12 for t in texts if t["box"][1] < HEADER)
        height = BODY[3] - (STYLE["size"]["title"] * 1.2207 / 72 if two_lines else 0)
        sizes = []
        for name, box, exhibit in slide["pictures"]:
            found = exhibit_size(box, exhibit, root, height)
            if not found:
                if (exhibit or {}).get("kind") != "page1" and not opening:
                    unmeasured.append(number)
                continue
            size, can_grow = found
            sizes.append(round(size, 1))
            if size < FLOOR - 0.3:
                reason = (exhibit.get("smallTextReason") or "").strip()
                if can_grow and not reason and not exhibit.get("hasSmallTextReason"):
                    faults.append((number, f"{name}: the exhibit's text is {size:.1f} pt on the slide, below {FLOOR} pt, and it could be larger"))
                else:
                    notes.append(f"slide {number}, {name}: the exhibit's text is {size:.1f} pt even at this size" + (f" ({reason})" if reason else ". Name the numbers aloud or crop to the part under discussion"))
        entry["exhibit_text_pt"] = sizes
        entry["open_area"], entry["open_where"] = open_area(page, scale)
        report.append(entry)
    if unmeasured:
        notes.append("the text size inside a picture was not measured (no textPt and no source crop): slides " + ", ".join(map(str, dict.fromkeys(unmeasured))) + ". Read them at full size")
    if accented:
        notes.append("more than one text in the accent colour: slides " + ", ".join(map(str, accented)) + ". One should come first")
    if len(tops) > 1:
        usual = max(tops, key=lambda key: len(tops[key]))
        moved = [n for key, group in tops.items() if abs(key - usual) > 0.03 for n in group]
        if moved:
            faults.extend((number, "the headline sits at a different height from the rest") for number in sorted(moved))
    return dict(slides=report, text_sizes=sorted(seen_sizes), text_colours=sorted(seen_colors)), grouped(faults), notes
