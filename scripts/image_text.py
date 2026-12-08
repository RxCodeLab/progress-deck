"""Text a reader sees outside the native text boxes: words drawn inside images, alt text and speaker notes.

The skill's R helpers write the strings they draw beside each PNG as <file>.text.json (templates/drawn_text.R), and
the deck library writes <deck>.drawn-text.json beside the PowerPoint, one entry per placed image keyed by the SHA-256
of its embedded bytes. The check reads drawn text from those records, so the label scan and the word ceiling need no
OCR. An image with no record, such as a concept image from an image model or a third-party figure, is read with an
OCR engine when one is installed (DECK_OCR, else tesseract on PATH); otherwise it is listed for a reader.
"""
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

SIDECAR = ".text.json"
INDEX = ".drawn-text.json"
TO_READ = "images-to-read.txt"
# A status word from the fixed vocabulary (references/status.md) reads as one word.
STATUS_WORDS = ("Design open", "Not estimable", "Planned", "Pending", "Preliminary", "Inconclusive", "Finding")
# Working identifiers of the skill's own process. They belong in the storyline, manifest and fix log, not on slides.
WORKING = [
    (re.compile(r"\bBK\d{1,3}\b"), "Backup slide key"),
    (re.compile(r"\bQ\d{1,2}\b(?!\s*(?:19|20)\d{2})(?!\s*[-–]\s*Q?\d)"), "question ID"),
    (re.compile(r"\b(?:round|Round) \d\b"), "review round"),
    (re.compile(r"\b[Vv]erdict \d\b"), "review verdict number"),
    (re.compile(r"\b\d+ (?:Important|Nits?)\b|\b(?:Important|Nit)\s*[:·]"), "review severity"),
]


def drawn_words(strings):
    """Words a reader meets in drawn strings. A string with no letter, such as an axis tick or a bare number cell,
    is read as a value, not as words, and is not counted."""
    return sum(words(text) for text in strings if re.search(r"[^\W\d_]", text))


def words(text):
    for status in STATUS_WORDS:
        text = text.replace(status, status.replace(" ", ""))
    return len(re.findall(r"\b[^\W_]+(?:[-’'][^\W_]+)*\b", text))


def digest(data, kind="sha256"):
    return hashlib.new(kind, data).hexdigest()


def load_records(paths):
    """(by SHA-256 of embedded bytes, by MD5 of the PNG file) → {"file", "strings" or None, "stale"}."""
    by_sha, by_md5 = {}, {}
    for path in paths:
        path = Path(path)
        indexes = [path] if path.is_file() else sorted(path.glob("*" + INDEX)) if path.is_dir() else []
        for index in indexes:
            for item in json.loads(index.read_text(encoding="utf-8")).get("figures", []):
                by_sha[item["sha256"]] = item
        if path.is_dir():
            for sidecar in [p for depth in ("*", "*/*", "*/*/*") for p in path.glob(depth + SIDECAR)]:
                try:
                    record = json.loads(sidecar.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                by_md5.setdefault(record.get("md5"), {"file": record.get("png"), "strings": record.get("strings", []),
                                                      "rows": record.get("rows"), "stale": False})
    return by_sha, by_md5


def drawn_strings(blob, records):
    """The record for an embedded image: its drawn strings, or None when the skill did not draw it."""
    by_sha, by_md5 = records
    item = by_sha.get(digest(blob)) or by_md5.get(digest(blob, "md5"))
    if not item or item.get("stale") or item.get("strings") is None:
        return None
    return item


def ocr_engine():
    """The OCR command to run on a PNG path, or None. DECK_OCR is a command that prints the text of the image path
    appended to it; tesseract is used when it is on PATH."""
    custom = os.environ.get("DECK_OCR", "").strip()
    if custom:
        return shlex.split(custom), custom
    tesseract = shutil.which("tesseract")
    if tesseract:
        return [tesseract], "tesseract"
    return None


def ocr(command, png):
    """The engine's text for one image, or None when the engine is missing, fails or hangs (the image is then
    listed for a visual read)."""
    argv = command + [str(png)] + (["stdout"] if Path(command[0]).name == "tesseract" else [])
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout if result.returncode == 0 else None


def unrecorded_words(read, strings):
    """Words of four or more letters that OCR found in an image but its drawn-text record lacks; two or more are
    reported, so a single misread does not warn."""
    recorded = {word.casefold() for text in strings for word in re.findall(r"[^\W\d_]{4,}", text)}
    missing = [word for word in dict.fromkeys(re.findall(r"[^\W\d_]{4,}", read)) if word.casefold() not in recorded]
    return missing if len(missing) >= 2 else []


def alt_text(shape):
    return " ".join(d for d in shape._element.xpath(".//p:cNvPr/@descr") if d.strip())


def notes_text(slide):
    if not slide.has_notes_slide:
        return ""
    frame = slide.notes_slide.notes_text_frame
    return frame.text.strip() if frame is not None else ""
