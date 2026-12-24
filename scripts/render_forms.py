"""Render the candidate deck and emit only anonymous slide PNGs for the critic."""
import json
import os
from pathlib import Path
import sys

import pymupdf

from check_deck import render
from look import measure


def main(run):
    pdf, error = render(run / "candidates.pptx", run, os.environ["DECK_SOFFICE"])
    if error:
        raise SystemExit(error)
    with pymupdf.open(pdf) as document:
        if len(document) not in (1, 2, 3):
            raise SystemExit("Candidate render must contain one to three pages")
        anonymous = run / "renders"
        anonymous.mkdir()
        for i, page in enumerate(document, 1):
            png = anonymous / f"candidate-{i}.png"
            page.get_pixmap(dpi=110).save(png)
            print(png)
        record = json.loads((run / "candidates.pptx.roles.json").read_text(encoding="utf-8"))
        slides = [dict(id=slide["id"], form=slide.get("form") or "candidate", pictures=[], numbers=[], made_with_kit=True,
                       headline=next(([t["box"][k] for k in "xywh"] for t in slide["text"] if t["role"] == "headline"), None),
                       charts=[[v["box"][k] for k in "xywh"] for v in slide["visuals"] if v["kind"] == "chart"]) for slide in record["slides"]]
        _, faults, _ = measure(document, slides, 13.333)
        if faults:
            raise SystemExit("The candidates leave the house style:\n" + "\n".join(faults))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
