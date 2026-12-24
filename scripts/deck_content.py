"""Check original crops and the slide outline against the saved PowerPoint."""
from collections import Counter
from hashlib import file_digest, sha256
import json
import math
import os
import re
import subprocess
import unicodedata

from pptx.enum.shapes import PP_PLACEHOLDER

from source_fidelity import HASH_DISTANCE_LIMIT, compare_source, image_distance, proportions_match


POINTER = re.compile(r"^(?:see|refer to|details in|same as|covered by|as above)\b", re.I)


def canonical(text):
    return " ".join(unicodedata.normalize("NFKC", text).split()).casefold()


def has_text(parts, text):
    wanted = canonical(text)
    before = r"(?<![\w+−-])(?<!\d[.,])" if wanted[:1].isdigit() else r"(?<!\w)"
    pattern = re.compile(before + re.escape(wanted) + r"(?!\w|[.,]\d|\s*%)")
    return bool(wanted) and any(pattern.search(canonical(part)) for part in parts)


def is_page_number(shape):
    return bool(shape.is_placeholder and shape.placeholder_format.type == PP_PLACEHOLDER.SLIDE_NUMBER
                and shape._element.xpath(".//a:fld[@type='slidenum']"))


def ocr(blob):
    """Read image text for disclosure scanning."""
    cmd = [os.environ.get("DECK_TESSERACT", "tesseract"), "stdin", "stdout"]
    if os.environ.get("DECK_OCR_LANG"):
        cmd += ["-l", os.environ["DECK_OCR_LANG"]]
    try:
        run = subprocess.run(cmd, input=blob, capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    text = run.stdout.decode("utf-8", errors="replace").strip()
    return text if run.returncode == 0 and text else None


def find_sidecar(roles, deck, explicit):
    preferred = deck.with_name(f"{deck.name}.roles.json")
    digest = (roles or {}).get("sidecarSha256")
    if not digest and (explicit is None or not explicit.is_dir()):
        path = explicit or preferred
        return json.loads(path.read_bytes()) if path.is_file() else None
    if not digest:
        raise ValueError("Pass the sidecar file for a deck without an embedded record ID")
    candidates = [explicit] if explicit and not explicit.is_dir() else [
        preferred, *sorted((explicit or deck.parent).glob("*.json"))
    ]
    for path in dict.fromkeys(candidates):
        if path.is_file():
            data = path.read_bytes()
            if sha256(data).hexdigest() == digest:
                full = json.loads(data)
                if full.get("recordId") == roles.get("recordId"):
                    return full
    return None


def load_roles(roles, deck, explicit, requires_record):
    if explicit and not explicit.exists():
        raise ValueError("The requested slide record does not exist")
    sidecar = find_sidecar(roles, deck, explicit)
    origin = "embedded" if roles else "missing"
    if sidecar is not None:
        roles, origin = sidecar, "embedded+sidecar" if roles else "sidecar"
    issue = None
    if roles is None:
        if requires_record or explicit:
            issue = "The original crop record is missing. Supply the deck's sidecar."
        return {}, origin, issue
    if sidecar is None and roles.get("sidecarSha256"):
        issue = "Sidecar not found or changed. Source crop provenance may be incomplete."
    if roles.get("version") not in (1, 2) or not isinstance(roles.get("slides"), list):
        raise ValueError("Unsupported slide record format")
    records = {slide["id"]: slide for slide in roles["slides"]}
    if len(records) != len(roles["slides"]):
        raise ValueError("Duplicate IDs in the slide record")
    return records, origin, issue


class CropCheck:
    def __init__(self, sources):
        self.sources = sources
        self.cache = {}
        self.assessments = []
        self.encodings = []
        self.failures = []
        self.pending = []

    def picture(self, sid, picture, dimensions, exhibit):
        name = picture.name
        w, h = dimensions or (0, 0)
        blob, pixels = picture.image.blob, picture.image.size
        if any((picture.crop_left, picture.crop_top, picture.crop_right, picture.crop_bottom)):
            self.failures.append(f"{sid}, {name}: the placed exhibit has a non-zero crop (srcRect)")
        if not proportions_match(pixels, w / h if h else 0):
            self.failures.append(f"{sid}, {name}: the exhibit proportions differ from its embedded pixels")
        if not exhibit:
            return
        bounds = exhibit.get("bounds")
        if (not isinstance(bounds, list) or len(bounds) != 4
                or not all(type(v) in (int, float) and math.isfinite(v) for v in bounds)
                or min(bounds[2:]) <= 0 or not proportions_match(pixels, bounds[2] / bounds[3])):
            self.failures.append(f"{sid}, {name}: embedded image aspect differs from the declared crop bounds")
        source_status = None
        if exhibit.get("original"):
            source_status, message, distance = compare_source(exhibit, blob, pixels, self.sources, self.cache)
            self.record(sid, name, source_status, message, distance)
        if sha256(blob).hexdigest() == exhibit.get("sha256"):
            return
        approved = exhibit.get("perceptualHash")
        legacy = approved and len(approved) == 16
        distance = image_distance(blob, int(approved, 16), 8 if legacy else 12) if approved else None
        if source_status == "matched" or (distance is not None and distance <= (6 if legacy else HASH_DISTANCE_LIMIT)):
            self.encodings.append(dict(slide_id=sid, exhibit=name, status="re-encoded", hash_distance=distance))
        elif source_status != "mismatch":
            if distance is not None and not legacy:
                self.failures.append(f"{sid}, {name}: embedded image differs from the approved visual")
            else:
                self.pending.append(f"{sid}, {name}: image bytes changed. Visual identity was not assessed")

    def record(self, sid, name, status, message=None, distance=None):
        self.assessments.append(dict(slide_id=sid, exhibit=name, status=status, detail=message, hash_distance=distance))
        if status == "mismatch":
            self.failures.append(f"{sid}, {name}: {message}")
        elif status == "unassessed":
            self.pending.append(f"{sid}, {name}: fidelity against the source not assessed. {message}")

    def outline(self, slide, pictures):
        """Match every outlined crop against a distinct actual image on its slide."""
        available = list(pictures)
        for exhibit in slide["exhibits"]:
            crop = exhibit.get("crop")
            if not crop:
                continue
            sid, eid = slide["id"], exhibit["id"]
            description = dict(source={"document": crop["document"], "page": crop["page"]}, bounds=crop["bounds"])
            if not available:
                self.record(sid, eid, "mismatch", "No picture carries the outlined PDF crop")
                continue
            for picture in available:
                status, message, distance = compare_source(description, picture.image.blob,
                                                           picture.image.size, self.sources, self.cache)
                if status == "matched":
                    available.remove(picture)
                    self.record(sid, eid, status, message, distance)
                    break
                if status == "unassessed":
                    self.record(sid, eid, status, message, distance)
                    break
            else:
                self.record(sid, eid, "mismatch", "No placed picture matches the outlined PDF crop")


def load_evidence(path, deck, outline):
    with deck.open("rb") as handle:
        deck_hash = file_digest(handle, "sha256").hexdigest()
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict) or data.get("deck_sha256") != deck_hash or data.get("outline_sha256") != sha256(outline.read_bytes()).hexdigest():
        raise ValueError("Visual evidence must match the reviewed deck and outline")
    visible = data.get("visible")
    if not isinstance(visible, dict) or any(
        not isinstance(items, dict)
        or any(not isinstance(observation, str) or not observation.strip() or POINTER.match(observation.strip())
               for observation in items.values())
        for items in visible.values()
    ):
        raise ValueError("Visual evidence needs an observation for each claimed visible item")
    return visible


def check_preservation(outline, slides, evidence, rendered):
    by_id = {slide["id"]: slide for slide in slides}
    counts = Counter(slide["id"] for slide in slides)
    findings, failures, pending = [], [], []
    ordered_ids = [slide["id"] for slide in outline["slides"]]
    scoped_ids = set(ordered_ids)
    actual_order = [slide["id"] for slide in slides if slide["id"] in scoped_ids]
    if actual_order != ordered_ids:
        failures.append("Outline slide IDs are missing, repeated or out of order")
    for planned in outline["slides"]:
        sid = planned["id"]
        if counts[sid] != 1:
            continue
        saved = by_id[sid]
        notes, native = saved["notes"], saved["text"]
        rendered_text = rendered.get(sid)
        visible_items = {}
        for item in sorted(planned["items"], key=lambda item: item["delivery"] == "removed"):
            iid, text, delivery = item["id"], item["text"], item["delivery"]
            status, detail = "missing", None
            if delivery != "removed" and POINTER.match(text.strip()):
                detail = "a pointer alone does not deliver the item"
            elif delivery == "spoken":
                if has_text([notes], text):
                    status = "notes"
                else:
                    detail = "spoken item missing from this slide's speaker notes"
            elif delivery == "visible":
                if has_text(native, text) and (rendered_text is None or has_text([rendered_text], text)):
                    status = "slide-text"
                elif iid in evidence.get(sid, {}) and rendered_text is not None:
                    detail = evidence[sid][iid]
                    status = "reviewed-visual"
                else:
                    status = "unverified-visual"
                    detail = "item needs matching slide text or evidence from inspection of this slide's render"
                visible_items[iid] = status
            else:
                removal = item["removal"]
                status, detail = "removed", removal
                if "repeats" in removal and visible_items.get(removal["repeats"]) not in {"slide-text", "reviewed-visual"}:
                    status, detail = "missing", "the visible item cited as a duplicate was not confirmed"
                if "owner_instruction" in removal and has_text([*native, notes], text):
                    status, detail = "missing", "the item marked removed is still present"
            findings.append(dict(slide_id=sid, item_id=iid, delivery=delivery, status=status, detail=detail))
            if status == "missing":
                failures.append(f"{sid}/{iid}: {detail}")
            elif status == "unverified-visual":
                pending.append(f"{sid}/{iid}: {detail}")
    return findings, failures, pending
