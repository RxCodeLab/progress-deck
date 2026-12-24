"""Read and validate the staged outline and form choices."""
import argparse
import json
from pathlib import Path

from jsonschema import Draft202012Validator


STAGES = Path(__file__).resolve().parents[1] / "stages"
SCHEMAS = {"outline": "outline.schema.json", "forms": "form_choices.schema.json"}


def unique_ids(records, label):
    ids = [record["id"] for record in records]
    if len(set(ids)) != len(ids):
        raise ValueError(f"Duplicate {label} ID")
    return ids


def load_record(path, kind, outline=None):
    document = json.loads(path.read_bytes())
    schema = json.loads((STAGES / SCHEMAS[kind]).read_text(encoding="utf-8"))
    error = next(Draft202012Validator(schema).iter_errors(document), None)
    if error:
        raise ValueError(f"{error.json_path}: {error.message}")

    slides = unique_ids(document["slides"], "slide")
    if outline and slides != [slide["id"] for slide in outline["slides"]]:
        raise ValueError("Form choices must follow the outline's slide IDs in order")
    overview_ids = {slide["id"] for slide in outline["slides"] if slide.get("overview")} if outline else None
    for slide in document["slides"]:
        sid = slide["id"]
        if kind == "outline":
            unique_ids(slide["items"], f"{sid} item")
            unique_ids(slide["exhibits"], f"{sid} exhibit")
            visible = {item["id"] for item in slide["items"] if item["delivery"] == "visible"}
            for item in slide["items"]:
                repeats = item.get("removal", {}).get("repeats")
                if repeats and repeats not in visible:
                    raise ValueError(f"{sid}/{item['id']}: duplicate must refer to a visible item on the same slide")
        else:
            if overview_ids is not None and (sid in overview_ids) != ("overview" in slide):
                raise ValueError(f"{sid}: overview choice must match the outline and include the generated asset and receipt")
            # Review the rendered form for eligibility under stages/03_form.md.
            if len(slide["rounds"][0]) < 2 and "kept_form" not in slide:
                raise ValueError(f"{sid}: the first round needs two or three candidates, or kept_form with the owner's instruction to keep this slide's form")
            candidates = [candidate for round_ in slide["rounds"] for candidate in round_]
            if slide["chosen"] not in unique_ids(candidates, f"{sid} candidate"):
                raise ValueError(f"{sid}: chosen form must refer to a reviewed candidate")
    return document


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=SCHEMAS)
    parser.add_argument("file", type=Path)
    parser.add_argument("--outline", type=Path)
    args = parser.parse_args()
    try:
        outline = load_record(args.outline, "outline") if args.outline else None
        record = load_record(args.file, args.kind, outline)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(f"{args.kind}: {len(record['slides'])} slides")
