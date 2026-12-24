"""Compare a placed image with a declared PDF crop in top-left page points."""
import io
import json
import math
from pathlib import Path
import re
from statistics import median
import sys

from PIL import Image
import pymupdf


SIZE = 32
FREQUENCIES = 12
HASH_DISTANCE_LIMIT = 16
COSINES = [
    [math.cos(math.pi * (x + 0.5) * freq / SIZE) for x in range(SIZE)]
    for freq in range(FREQUENCIES)
]


def perceptual_hash(image, frequencies=FREQUENCIES):
    """Compute the low-frequency DCT hash after compositing on white."""
    rgba = image.convert("RGBA")
    white = Image.new("RGBA", rgba.size, "white")
    white.alpha_composite(rgba)
    gray = white.convert("RGB").resize((SIZE, SIZE), Image.Resampling.LANCZOS).convert("L")
    data = gray.tobytes()
    bases = COSINES[:frequencies]
    horizontal = [
        [sum(data[y * SIZE + x] * basis[x] for x in range(SIZE)) for basis in bases]
        for y in range(SIZE)
    ]
    coefficients = [
        sum(horizontal[y][x] * basis[y] for y in range(SIZE))
        for basis in bases for x in range(frequencies)
    ][1:]
    pivot = median(coefficients)
    return sum(1 << bit for bit, value in enumerate(coefficients) if value > pivot + 1e-8)


def document_name(source):
    if source.get("document"):
        return source["document"]
    # The file may be the first component of the locator.
    locator = source.get("locator")
    match = re.match(r"^([^,]+\.pdf)(?:,|$)", locator, re.I) if isinstance(locator, str) else None
    return match.group(1) if match else None


def source_crop(exhibit, root, cache):
    source = exhibit.get("source")
    if not isinstance(source, dict):
        return None, "No source document, page and crop box were declared"
    document = document_name(source)
    page_no = source.get("page")
    bounds = exhibit.get("sourceBounds", exhibit.get("bounds"))
    units = source.get("units", "PDF points" if source.get("document") else "")
    if (not isinstance(document, str) or type(page_no) is not int or page_no < 1
            or not isinstance(bounds, list) or len(bounds) != 4
            or not all(type(value) in (int, float) and math.isfinite(value) for value in bounds)
            or not isinstance(units, str) or units.casefold() not in {"pdf points", "points", "pt"}):
        return None, "No source document, page and crop box in PDF points were declared"
    x, y, w, h = bounds
    if min(w, h) <= 0:
        return False, "Source crop has empty or negative dimensions"
    if not root:
        return None, "Use --sources to locate the declared source document"
    root = root.resolve()
    path = (root / Path(document)).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() != ".pdf" or not path.is_file():
        return None, "Declared source PDF is unavailable under --sources"
    key = (path, page_no, *bounds)
    if key in cache:
        return cache[key]
    try:
        with pymupdf.open(path) as pdf:
            if page_no > len(pdf):
                return False, "Declared source page is outside the PDF"
            page = pdf[page_no - 1]
            clip = pymupdf.Rect(x, y, x + w, y + h)
            boundary = pymupdf.Rect(page.rect.x0 - 0.1, page.rect.y0 - 0.1,
                                    page.rect.x1 + 0.1, page.rect.y1 + 0.1)
            if not boundary.contains(clip):
                return False, "Declared source crop is outside the PDF page"
            scale = max(768 / max(w, h), 128 / min(w, h))   # a thin strip, such as a table header, needs enough height to compare
            raster = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=clip,
                                     colorspace=pymupdf.csRGB, alpha=False)
            result = (w / h, perceptual_hash(Image.frombytes("RGB", (raster.width, raster.height), raster.samples)))
    except (OSError, ValueError, RuntimeError):
        return None, "Could not render the declared source PDF"
    cache[key] = result, None
    return cache[key]


def image_distance(blob, expected, frequencies=FREQUENCIES):
    with Image.open(io.BytesIO(blob)) as asset:
        return (perceptual_hash(asset, frequencies) ^ expected).bit_count()


def proportions_match(pixels, ratio):
    px, py = pixels
    return min(px, py) > 0 and ratio > 0 and math.isclose(px / py, ratio, rel_tol=max(0.001, 2 / min(px, py)))


def compare_source(exhibit, blob, pixels, root, cache):
    crop, message = source_crop(exhibit, root, cache)
    if crop is None or crop is False:
        return ("unassessed" if crop is None else "mismatch"), message, None
    ratio, expected = crop
    if not proportions_match(pixels, ratio):
        return "mismatch", "Embedded pixels do not match the declared source crop proportions", None
    distance = image_distance(blob, expected)
    if distance > HASH_DISTANCE_LIMIT:
        return "mismatch", "Embedded image differs from the declared PDF crop", distance
    return "matched", None, distance


if __name__ == "__main__":
    hashes = []
    for file in json.load(sys.stdin):
        with Image.open(file) as image:
            hashes.append(f"{perceptual_hash(image):036x}")
    json.dump(hashes, sys.stdout)
