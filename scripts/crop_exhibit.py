"""Cut an exhibit out of its source PDF and measure its text.

deck.sh crop SOURCE.pdf PAGE X Y W H OUT.png     bounds in PDF points from the top left; PAGE counts from 1
deck.sh crop SOURCE.pdf PAGE                     lists the text blocks of the page with their bounds, to find a crop

Saves OUT.png at the printed size and OUT.png.json with the options for slide.figure() or deck.layouts.exhibits().
"""
import json
from pathlib import Path
import sys

import pymupdf

SCALE = 6   # 432 dpi: sharp when a printed exhibit is enlarged to a slide


def printed_text_pt(page, clip):
    """The size of the exhibit's smallest ordinary text: superscripts and a few stray characters do not count."""
    sizes = []
    for block in page.get_text("dict", clip=clip)["blocks"]:
        for line in block.get("lines", []):
            largest = max(span["size"] for span in line["spans"])
            for span in line["spans"]:
                if span["size"] >= 0.75 * largest and not span["flags"] & 1:
                    sizes += [round(span["size"], 2)] * len(span["text"].strip())
    if not sizes:
        return None
    sizes.sort()
    return sizes[len(sizes) // 20]


def main(argv):
    if len(argv) not in (2, 7):
        raise SystemExit(__doc__)
    source, number = Path(argv[0]), int(argv[1])
    with pymupdf.open(source) as pdf:
        page = pdf[number - 1]
        if len(argv) == 2:
            for x0, y0, x1, y1, text, *_ in page.get_text("blocks"):
                print(f"{x0:.0f} {y0:.0f} {x1 - x0:.0f} {y1 - y0:.0f}  {' '.join(text.split())[:80]}")
            return
        x, y, w, h = map(float, argv[2:6])
        out = Path(argv[6])
        clip = pymupdf.Rect(x, y, x + w, y + h)
        raster = page.get_pixmap(matrix=pymupdf.Matrix(SCALE, SCALE), clip=clip, alpha=False)
        raster.set_dpi(72 * SCALE, 72 * SCALE)
        raster.save(out)
        size = printed_text_pt(page, clip)
    options = dict(path=str(out.resolve()), textPt=size,
                   exhibit=dict(source=dict(document=source.name, page=number, units="PDF points"), bounds=[x, y, w, h]))
    Path(f"{out}.json").write_text(json.dumps(options, indent=2) + "\n")
    print(json.dumps(options))
    if size is None:
        print("No text could be measured (the exhibit is a picture in the PDF). Measure its smallest label and set textPt by hand.", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1:])
