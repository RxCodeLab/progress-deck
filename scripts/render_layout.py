"""Conservative text layout checks against the emitted PDF glyphs."""
from collections import defaultdict
from ctypes import c_void_p, cast
from math import ceil
from unicodedata import normalize

from pypdfium2 import PdfiumError, raw


EDGE_TOLERANCE = 0.75  # points in the PDF
BOX_TOLERANCE = 2.0


def normalized(text):
    return "".join(ch for ch in normalize("NFKC", text) if ch.isalnum() or ch.isprintable() and not ch.isspace())


def rendered_glyphs(page):
    textpage = page.get_textpage()
    glyphs = []
    try:
        for index in range(textpage.count_chars()):
            value = raw.FPDFText_GetUnicode(textpage, index)
            if not value or value > 0x10ffff:
                continue
            text = normalized(chr(value))
            if not text:
                continue
            try:
                box = textpage.get_charbox(index)
            except PdfiumError:
                continue
            left, bottom, right, top = box
            if right - left < 0.35 or top - bottom < 0.35:
                continue
            obj = raw.FPDFText_GetTextObject(textpage, index)
            object_id = cast(obj, c_void_p).value if obj else None
            glyphs.extend((ch, box, object_id) for ch in text)
    finally:
        textpage.close()
    return glyphs


def exceeds(box, bounds, tolerance):
    return any(a < b - tolerance for a, b in zip(box[:2], bounds[:2])) or any(
        a > b + tolerance for a, b in zip(box[2:], bounds[2:])
    )


def overlapping_glyphs(glyphs):
    by_left = sorted(glyphs, key=lambda glyph: glyph[1][0])
    collisions = defaultdict(int)
    for index, (_, a, first) in enumerate(by_left):
        if first is None:
            continue
        for next_index in range(index + 1, len(by_left)):
            _, b, second = by_left[next_index]
            if b[0] >= a[2]:
                break
            if second is None or first == second:
                continue
            horizontal = min(a[2], b[2]) - max(a[0], b[0])
            vertical = min(a[3], b[3]) - max(a[1], b[1])
            if vertical <= 0:
                continue
            larger = max((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
            if horizontal * vertical >= 0.65 * larger:
                pair = tuple(sorted((first, second)))
                collisions[pair] += 1
    return sum(count >= 2 for count in collisions.values())


def text_box_problems(slide, glyphs, width, height, slide_width, slide_height):
    """Match unique editable text to rendered glyphs where extraction preserves order."""
    rendered_text = "".join(ch for ch, _, _ in glyphs)
    scale_x, scale_y = width / slide_width, height / slide_height
    issues = []
    for shape in slide.shapes:
        if not shape.has_text_frame or shape.rotation or getattr(shape, "left", None) is None:
            continue
        if None in (shape.top, shape.width, shape.height):
            continue
        text = normalized(shape.text_frame.text)
        if len(text) < 4:
            continue
        start = rendered_text.find(text)
        if start < 0 or rendered_text.find(text, start + 1) >= 0:
            continue
        bounds = (
            shape.left * scale_x,
            height - (shape.top + shape.height) * scale_y,
            (shape.left + shape.width) * scale_x,
            height - shape.top * scale_y,
        )
        if any(exceeds(box, bounds, BOX_TOLERANCE) for _, box, _ in glyphs[start:start + len(text)]):
            issues.append(f"text overflow beyond {shape.name!r}: {shape.text_frame.text[:72]!r}")
    return issues


def inspect_page(page, slide, slide_width, slide_height):
    width, height = page.get_size()
    glyphs = rendered_glyphs(page)
    issues = text_box_problems(slide, glyphs, width, height, slide_width, slide_height)
    cropped = sum(exceeds(box, (0, 0, width, height), EDGE_TOLERANCE) for _, box, _ in glyphs)
    if cropped:
        issues.append(f"slide-edge text clipping: {cropped} rendered glyph(s) extend beyond the page")
    pairs = overlapping_glyphs(glyphs)
    if pairs:
        issues.append(f"text overprint: {pairs} pair(s) of text objects have overlapping glyphs")
    return issues


def contact_sheets(out, slide_numbers):
    from PIL import Image, ImageDraw

    columns, cell_width, cell_height = 4, 320, 205
    per_sheet = 36
    written = []
    for start in range(0, len(slide_numbers), per_sheet):
        group = slide_numbers[start:start + per_sheet]
        sheet = Image.new("RGB", (columns * cell_width, ceil(len(group) / columns) * cell_height), "#e7e7e7")
        draw = ImageDraw.Draw(sheet)
        for index, slide in enumerate(group):
            left = index % columns * cell_width
            top = index // columns * cell_height
            with Image.open(out / f"slide-{slide:02d}.png") as preview:
                preview.thumbnail((cell_width - 10, cell_height - 25))
                sheet.paste(preview, (left + (cell_width - preview.width) // 2, top + 20))
            draw.text((left + 6, top + 4), f"Slide {slide}", fill="#202020")
        path = out / f"main-contact-sheet-{start // per_sheet + 1:02d}.png"
        sheet.save(path)
        written.append(path)
    return written
