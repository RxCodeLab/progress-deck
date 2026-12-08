"""Inspect a PowerPoint and optionally render it with LibreOffice."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER

import image_text
from pptx.util import Emu

RENDERER_FAILED = 3                     # exit status deck.sh reads to tell a renderer failure from a deck failure
MAX_MAIN_WORDS = 60
MAX_MAIN_EXHIBITS = 2
MAX_NOTE_LINES = 3
LINT = [
    (re.compile(r"(?<![\w.])<\s?(5|10|11)\b"), "masked count"),
    (re.compile(r"\b(Codex|Claude|ChatGPT|GPT-?\d|Copilot|Gemini)\b", re.I), "possible production tool name"),
    (re.compile(r"(/home/|/Users/|/tmp/|\w+\.(R|py|js|csv|tsv|rds|sql)\b)"), "file path"),
]
YEAR = re.compile(r"\b(19|20)\d{2}\b")
FULL = re.compile(r"(19|20)\d{2};\s?\d|doi|PMID|https?://|ahead of print", re.I)
# Only source items that read as a publication need volume and pages or an identifier: an author list next to a
# year, either "et al" or "외" anywhere, or an item that opens with a surname and one or two initials ("Brown AB,").
# Internal labels such as "Analysis plan v3, 2026-11-20" or "Data Extract DB, 2026" are allowed as they are.
# A lone surname with a year ("Brown 2026, preprint") reads like an internal label and is not flagged.
PUBLISHED = re.compile(r"\bet al\b|\S\s*외\b|^\s*[A-Z][a-z][A-Za-z'’-]* [A-Z]{1,2}(?:,|\.|\s+et\b)")
REVEAL = re.compile(r"Reveal step (\d+)")
# Paper sections that every main content slide names in its header line ("Results · Walking recovery").
LABELLED = ("Background", "Methods", "Results", "Discussion")
SECTIONS = ("Cover", *LABELLED, "Section divider", "Backup divider", "Backup")
RENAMED = {"project overview": "Background", "summary": "Discussion", "interpretation": "Discussion"}
HEADER_KEYS = (*LABELLED, "Backup")    # deck_sections.txt may also translate the Backup header word
SUBLABEL = "Section sub-label"         # optional Slide plan column: "Discussion · Limitations", "Backup · question"
TITLE_FONT, TITLE_POINTS, TITLE_INCHES = "Arial", 28.0, 12.333   # deck_lib's claim title: font, size, box width


def section_labels(config):
    """Display label per section key and the Backup word: English by default, or as mapped in deck_sections.txt."""
    labels = {key: key for key in HEADER_KEYS}
    path = config / "deck_sections.txt"
    if path.is_file():
        for row, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            fields = [field.strip() for field in line.split("\t")]
            if len(fields) != 2 or fields[0] not in HEADER_KEYS or not fields[1]:
                raise SystemExit(f"{path}:{row}: expected a section key ({', '.join(HEADER_KEYS)}), a tab and its label")
            labels[fields[0]] = fields[1]
    return labels


def header_parts(slide, name="Section label"):
    """The header line of the shape with this name, split at " · ", or None; "several" when the name repeats."""
    named = [shape for shape in shapes(slide.shapes) if shape.name == name and shape.has_text_frame]
    if len(named) != 1:
        return None if not named else "several"
    return " ".join(named[0].text_frame.text.split()).split(" · ")


def header_label(slide):
    """Section label shown in the header line: the text before " · " in the shape named Section label."""
    parts = header_parts(slide)
    return parts if parts in (None, "several") else parts[0]


def plan_rows(path):
    """Header and body rows of the storyline's Slide plan table."""
    if not path.is_file():
        raise SystemExit(f"slide plan not found: {path}")
    # The plan ends at the next heading of any level, so a ### table below it is not read as plan rows.
    found = re.search(r"^## Slide plan[ \t]*\n(.*?)(?=^#{1,6}[ \t]|\Z)", path.read_text(encoding="utf-8"), re.M | re.S)
    rows = []
    if found:
        for line in found[1].splitlines():
            line = line.strip()
            if line.startswith("|") and line.endswith("|"):
                rows.append([cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", line[1:-1])])
    for index, row in enumerate(rows[2:], 1):
        if rows and len(row) != len(rows[0]):
            raise SystemExit(f"Slide plan row {index} has {len(row)} cells; the header has {len(rows[0])}. "
                             "A literal | inside a cell splits it: write it as \\|.")
    return rows


def plan_column(path, name):
    """One optional Slide plan column, in slide order, or None when the plan has no such column."""
    rows = plan_rows(path)
    if not rows or rows[0].count(name) != 1:
        return None
    col = rows[0].index(name)
    return [" ".join(row[col].split()) if len(row) > col else "" for row in rows[2:]]


def slide_plan(path):
    """Rows of the storyline's numbered Slide plan table as (section, title), in physical slide order."""
    rows = plan_rows(path)
    keys = ("Order", "Section", "Slide claim and title")
    if len(rows) < 3 or not all(rows[0].count(key) == 1 for key in keys):
        raise SystemExit("approved Slide plan needs Order, Section and Slide claim and title columns")
    order_col, section_col, title_col = (rows[0].index(key) for key in keys)
    plan = []
    for index, row in enumerate(rows[2:], 1):
        if len(row) != len(rows[0]) or row[order_col] != str(index) or not row[title_col] or not row[section_col]:
            raise SystemExit("number every slide and give it a section and title in the approved Slide plan")
        section = next((name for name in SECTIONS if name.casefold() == row[section_col].casefold()), None)
        if not section:
            renamed = RENAMED.get(row[section_col].casefold())
            hint = (f" Rename it {renamed!r}: the overview is part of Background and the closing summary part of "
                    "Discussion (Project overview → Background; Summary or Interpretation → Discussion).") if renamed else ""
            raise SystemExit(f"slide plan row {index}: section {row[section_col]!r} is not one of "
                             f"{', '.join(SECTIONS)}.{hint}")
        plan.append((section, " ".join(row[title_col].split())))
    return plan




def policy_entries(config, filename, envvar):
    path = config / filename
    if not path.is_file():
        raise SystemExit(f"missing {path}; create it during the storyline phase")
    entries = [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines()]
    saved = [line for line in entries if line and not line.startswith("#")]
    extra = [term.strip() for term in os.environ.get(envvar, "").split(",") if term.strip()]
    return list(dict.fromkeys(saved + extra))


def phrase_pattern(phrase):
    return re.compile(r"\s+".join(map(re.escape, phrase.split())), re.I)


def allow_entries(config):
    path = config / "deck_allow.txt"
    if not path.exists():
        return []
    entries = []
    for row, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        fields = [field.strip() for field in line.split("\t")]
        if len(fields) != 4 or not all(fields) or not fields[0].isdecimal() or int(fields[0]) < 1:
            raise SystemExit(f"{path}:{row}: expected slide number, exact hit, allowed phrase and reason, separated by tabs")
        slide, hit, phrase, reason = fields
        if hit not in phrase:
            raise SystemExit(f"{path}:{row}: the exact hit must occur in the allowed phrase")
        entries.append({"slide": int(slide), "hit": hit, "phrase": phrase, "reason": reason})
    return entries


def policy_matches(texts, patterns, allow):
    exceptions = [
        (entry, re.compile(r"(?<!\w)" + re.escape(entry["phrase"]) + r"(?!\w)"))
        for entry in allow
    ]
    failed, allowed = [], []
    for text in texts:
        spans = [(entry, span) for entry, rx in exceptions for span in rx.finditer(text)]
        for rx, label in patterns:
            for match in rx.finditer(text):
                covered = next((entry for entry, span in spans
                                if entry["hit"] == match.group() and
                                span.start() <= match.start() and match.end() <= span.end()), None)
                if covered:
                    allowed.append(f"{label} in {covered['phrase']!r}: {covered['reason']}")
                else:
                    failed.append(f"{label} in {text[:70]!r}")
    return list(dict.fromkeys(failed)), list(dict.fromkeys(allowed))


def matches(texts, patterns):
    for rx, label in patterns:
        for text in texts:
            if rx.search(text):
                yield f"{label} in {text[:70]!r}"
                break


def shapes(collection):
    for shape in collection:
        yield shape
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from shapes(shape.shapes)


def chart_text(chart):
    root = chart._element
    titles = []
    for title in root.xpath(".//c:title"):
        paragraphs = ["".join(p.xpath(".//a:t/text()")) for p in title.xpath(".//a:p")]
        text = "\n".join(paragraphs).strip()
        if text:
            titles.append(text)
        else:
            titles.extend(title.xpath(".//c:pt/c:v/text()"))
    series = root.xpath(".//c:ser/c:tx/c:v/text() | .//c:ser/c:tx//c:pt/c:v/text()")
    categories = root.xpath(".//c:ser/c:cat//c:pt/c:v/text()")
    for label, values in (("title", titles), ("series", series), ("category", categories)):
        for value in dict.fromkeys(value.strip() for value in values if value.strip()):
            yield label, value


def reveal_steps(slide):
    """Count progressive-reveal outlines and confirm the slide carries their click timing."""
    numbers = sorted(int(m.group(1)) for shape in shapes(slide.shapes) if (m := REVEAL.fullmatch(shape.name)))
    if not numbers:
        return 0, None
    if numbers != list(range(1, len(numbers) + 1)):
        return len(numbers), "reveal steps must be numbered 1 to N without gaps"
    if not slide._element.xpath("./p:timing"):
        return len(numbers), "reveal step outlines without click timing (build them with D.revealSteps)"
    return len(numbers), None


def inches(shape):
    return tuple(value / 914400 for value in (shape.left, shape.top, shape.left + shape.width, shape.top + shape.height))


def reveal_crossings(slide, tolerance=0.03):
    """Reveal outlines are drawn over the live slide: an outline edge must not cut through a native text box."""
    outlines, texts = [], []
    for shape in shapes(slide.shapes):
        if None in (shape.left, shape.top, shape.width, shape.height):
            continue
        if (match := REVEAL.fullmatch(shape.name)):
            outlines.append((match.group(1), inches(shape)))
        elif shape.has_text_frame and shape.text_frame.text.strip():
            texts.append((shape.name, inches(shape)))
    problems = []
    for step, (x0, y0, x1, y1) in outlines:
        for name, (a0, b0, a1, b1) in texts:
            across = any(b0 + tolerance < y < b1 - tolerance for y in (y0, y1)) and x0 < a1 - tolerance and x1 > a0 + tolerance
            down = any(a0 + tolerance < x < a1 - tolerance for x in (x0, x1)) and y0 < b1 - tolerance and y1 > b0 + tolerance
            if across or down:
                problems.append(f"reveal step {step} outline edge crosses the text box {name!r}; draw the step as a "
                                "band that avoids text, or move the text")
    return problems


FONT_FILES = {}
METRIC_TWINS = {"arial": ("arial", "liberation sans", "arimo"), "helvetica": ("helvetica", "liberation sans", "arimo")}


def font_file(name, bold):
    """Path of an installed font face with the same metrics as `name`, or None."""
    key = (name.casefold(), bold)
    if key in FONT_FILES:
        return FONT_FILES[key]
    accepted = METRIC_TWINS.get(name.casefold(), (name.casefold(),))
    found = None
    if shutil.which("fc-match"):
        result = subprocess.run(["fc-match", "-f", "%{file}\n%{family}", f"{name}:{'bold' if bold else 'regular'}"],
                                capture_output=True, text=True)
        path, _, families = result.stdout.partition("\n")
        if result.returncode == 0 and any(family.strip().casefold() in accepted for family in families.split(",")):
            found = path.strip() or None
    if not found and name.casefold() == "arial":
        for candidate in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
                          "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else
                          "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
            if Path(candidate).is_file():
                found = candidate
                break
    FONT_FILES[key] = found
    return found


def charset(path):
    """Code points a font file covers, from fc-query, or None when fontconfig is unavailable."""
    if not shutil.which("fc-query"):
        return None
    result = subprocess.run(["fc-query", "-f", "%{charset}\n", "--index", "0", path], capture_output=True, text=True)
    covered = set()
    for part in result.stdout.split():
        low, _, high = part.partition("-")
        try:
            covered.update(range(int(low, 16), int(high or low, 16) + 1))
        except ValueError:
            return None
    return covered or None


def covering_font(face, bold, characters, lang):
    """A font file for the title: the face itself when it has every glyph, else fontconfig's choice for the language."""
    path = font_file(face, bold)
    needed = {ord(ch) for ch in characters if not ch.isspace()}
    if path:
        covered = charset(path)
        if covered is not None and needed <= covered:
            return path, face
        if covered is None and all(code < 0x250 for code in needed):
            return path, face      # no fontconfig: trust the Latin face for Latin text only
    if lang and shutil.which("fc-match"):
        # the face asked for the language, then fontconfig's default face for it, as a renderer would fall back
        for pattern in (f"{face}:lang={lang}", f":lang={lang}"):
            result = subprocess.run(["fc-match", "-f", "%{file}\n%{family}", f"{pattern}:{'bold' if bold else 'regular'}"],
                                    capture_output=True, text=True)
            fallback, _, family = result.stdout.partition("\n")
            covered = charset(fallback.strip()) if fallback.strip() else None
            if covered is not None and needed <= covered:
                return fallback.strip(), family.split(",")[0].strip() + " (fallback)"
    return None, face


def text_inches(texts, face, size, bold=False, lang=None):
    """Width in inches of text runs set in a face at a size, and the face measured, or (None, face) when no installed
    font has the face's metrics and every glyph. The build check and the storyline title check both use it."""
    path, measured_face = covering_font(face, bold, "".join(texts), lang)
    if not path:
        return None, face
    from PIL import ImageFont
    font = ImageFont.truetype(path, int(size * 20))
    return sum(font.getlength(text) for text in texts) / 20 / 72, measured_face


def width_verdict(measured, usable, size, face, section):
    """(failure, warning) for a one-line title of this measured width in a box this wide."""
    if measured > usable * 1.02:
        remedy = ("Keep the estimate, interval and contrast and move population, scale, a required label such as the "
                  "dataset or rehearsal, or a second panel's numbers to the exhibit header"
                  if section == "Results" else "Shorten the claim and carry the detail in the exhibit")
        return (f"title measures {measured:.2f} in at {size:g} pt in {face}; its box holds {usable:.2f} in. "
                f"{remedy}"), None
    if measured > usable * 0.97:
        return None, f"title measures {measured:.2f} in of {usable:.2f} in: near the edge, confirm in the render"
    return None, None


def title_width(slide, section="Results"):
    """Measure a one-line claim title against its box with the font's metrics: (failure, warning)."""
    named = [shape for shape in shapes(slide.shapes) if shape.name == "Slide title" and shape.has_text_frame]
    if len(named) != 1 or not named[0].text_frame.text.strip() or "\n" in named[0].text_frame.text.strip():
        return None, None
    shape = named[0]
    frame = shape.text_frame
    runs = [run for paragraph in frame.paragraphs for run in paragraph.runs if run.text]
    size = next((run.font.size.pt for run in runs if run.font.size), 18.0)
    face = next((run.font.name for run in runs if run.font.name), None) or "Arial"
    bold = any(run.font.bold for run in runs)
    lang = next((run._r.rPr.get("lang") for run in runs if run._r.rPr is not None and run._r.rPr.get("lang")), None)
    measured, measured_face = text_inches([run.text for run in runs], face, size, bold, (lang or "").split("-")[0] or None)
    if measured is None:
        return None, f"title width not measured: no installed font with {face}'s metrics and every title glyph"
    usable = (shape.width - (frame.margin_left or 0) - (frame.margin_right or 0)) / 914400
    return width_verdict(measured, usable, size, measured_face, section)


def plan_titles(path, face=TITLE_FONT, size=TITLE_POINTS, usable=TITLE_INCHES, lang=None):
    """Storyline-stage title check: every Slide plan title measured as the build check measures it."""
    failures = 0
    keys = [key for key in (plan_column(path, "Key") or []) if key]
    repeated = sorted({key for key in keys if keys.count(key) > 1})
    if repeated:
        print(f"warning: slide keys used more than once: {', '.join(repeated)}; every slide needs its own key")
    print(f"Slide plan titles at {size:g} pt in {face}, box {usable:.2f} in (the build check fails above "
          f"{usable * 1.02:.2f} in and warns from {usable * 0.97:.2f} in on Background, Methods, Results, "
          "Discussion and Backup slides)")
    for number, (section, title) in enumerate(slide_plan(path), 1):
        if section in ("Cover", "Section divider", "Backup divider"):
            continue
        measured, measured_face = text_inches([title], face, size, False, lang)
        if measured is None:
            print(f"{number:>3}  {section:<10}  not measured: no installed font with {face}'s metrics and every glyph")
            continue
        too_wide, near_edge = width_verdict(measured, usable, size, measured_face, section)
        # Backup titles share the main title box, so a second line overflows it there too.
        verdict = "FAIL" if too_wide else "near the edge" if near_edge else "ok"
        failures += bool(too_wide)
        print(f"{number:>3}  {section:<10}  {measured:5.2f} in  {verdict:<14}  {title}")
    print(f"{failures} titles too wide" if failures else "every main and Backup title fits")
    line, over = budget_report(path, sum(section in MAIN_SECTIONS for section, _ in slide_plan(path)))
    print(("warning: " if over else "") + line)
    roles, problems = role_plan(path)
    for problem in problems:
        print("warning: " + problem + " (the build check fails it)")
    sections = [section for section, _ in slide_plan(path)]
    for problem in pacing(sections, [role for role, _ in roles]):
        print("warning: pacing: " + problem)
    form_runs(path)
    return int(bool(failures))


MAIN_SECTIONS = ("Background", "Methods", "Results", "Discussion")
SLIDES_PER_MINUTE = 1.0   # guidance, not evidence: about one main slide per minute (references/slide_roles.md)
ROLES = ("signpost", "emphasis", "explanation", "reference")
GUIDE_MARGIN = 1.5        # body words above 1.5 times the role's guide draw a warning ...
CONCEPT_MARGIN = 1.2      # ... and above 1.2 times on a concept slide, the type readers found too wordy
DENSE_WORDS = 100         # a slide with this many body words or more is dense; three dense main slides in a row warn
ROW_WORDS = 15            # a fixed-form table (Background questions, the Discussion, Next decisions): about 15 a body row


def role_guide(role, form, rows=None):
    """(slide type, body-word guide or None, hard 60-word ceiling?) for a role and its exhibit form
    (references/slide_roles.md). The Role cell alone decides the hard ceiling: signpost, emphasis and explanation
    keep it, reference has none, and no exhibit form lifts it. The form only picks the guide within the role."""
    family = (form or "").split(" + ")[0]
    if role in ("signpost", "emphasis"):
        return role, 15, True
    if role == "explanation":
        if not family or family == "?":
            return "explanation of unknown form", None, True
        if family == "overview":
            return "overview", 50, True
        if family in ("diagram", "timeline"):
            return "diagram", 50, True
        if family in ("chart", "image"):
            return "figure", 30, True
        if family == "fixed table":
            return "fixed-form table", max(35, ROW_WORDS * (rows or 0)), True
        return "concept", 25, True   # a concept, a text-only slide or any other table that explains
    if role == "reference":
        if not family or family == "?":
            return "reference of unknown form", None, False
        return ("reference table", None, False) if family in ("table", "fixed table") else ("reference detail", 100, False)
    return None, None, True


def plan_forms(path):
    """The exhibit form of each Slide plan row (“table”, “chart + chart”, “text only”), or None per row when the
    manifest or the Exhibit IDs column is missing."""
    rows = plan_rows(path)
    forms = exhibit_forms(path.parent / "figure_manifest.md")
    head = rows[0] if rows else []
    if forms is None or "Exhibit IDs" not in head:
        return [None] * max(len(rows) - 2, 0)
    col = head.index("Exhibit IDs")
    result = []
    for row in rows[2:]:
        cell = row[col] if len(row) > col else ""
        ids = [match[1] for part in cell.split(",") if (match := re.match(r"\s*([A-Z]{1,2}\d+[A-Za-z]?)\b", part))]
        result.append(" + ".join(form_family(forms[i]) if i in forms else "?" for i in ids) if ids
                      else "text only" if re.fullmatch(NO_EXHIBIT, cell, re.I) else "?")
    return result


def role_plan(path):
    """Per Slide plan row: (role, form) and the problems with the Role column. Every slide before Backup needs a
    role from ROLES."""
    plan = slide_plan(path)
    roles = plan_column(path, "Role")
    forms = plan_forms(path)
    rows, problems = [], []
    if roles is None:
        problems.append("the Slide plan has no Role column: give every slide before Backup a role (signpost, "
                        "emphasis, explanation or reference; references/slide_roles.md)")
        roles = [""] * len(plan)
    manifest = exhibit_forms(path.parent / "figure_manifest.md")
    if manifest is None:
        problems.append("no figure_manifest.md with an Exhibits table (ID and Type) beside the storyline: exhibit "
                        "forms are unknown, so explanation slides get no word guide (the ceiling still applies)")
    cells = plan_column(path, "Exhibit IDs") or []
    for number, cell in enumerate(cells, 1):
        if not re.fullmatch(NO_EXHIBIT, cell, re.I) and not re.match(r"\s*[A-Z]{1,2}\d+[A-Za-z]?\b", cell):
            problems.append(f"slide plan row {number}: Exhibit IDs {cell!r} names no exhibit ID; write the IDs, or "
                            "— for a slide with no exhibit")
    for ident, kind in (manifest or {}).items():
        if form_family(kind) == "?":
            problems.append(f"manifest exhibit {ident}: Type {kind!r} names no exhibit form; use a Type with one of: "
                            f"{FORM_HELP} (a concept, however drawn, says “concept”)")
    in_main = True
    for number, ((section, _), role, form) in enumerate(zip(plan, roles, forms), 1):
        in_main &= section not in ("Backup divider", "Backup")
        role = role.casefold()
        if role and role not in ROLES:
            problems.append(f"slide plan row {number}: role {role!r} is not one of {', '.join(ROLES)}")
        elif not role and in_main:
            problems.append(f"slide plan row {number}: no role; write each slide's role before drawing")
        rows.append((role if role in ROLES else "", form))
    return rows, problems


def pacing(sections, roles, counts=None):
    """Pacing lint over the main sequence: runs of three or more dense slides (measured body words, or reference
    slides when only the plan is known)."""
    found = []
    run = []
    for number, section in enumerate(sections, 1):
        if section not in MAIN_SECTIONS:
            run = []
            continue
        dense = counts[number - 1] >= DENSE_WORDS if counts else roles[number - 1] == "reference"
        run = run + [number] if dense else []
        if len(run) == 3:
            what = "slides of 100 or more body words" if counts else "reference slides, likely dense"
            found.append(f"three or more consecutive {what} from slide {run[0]}: put a light slide (a signpost, "
                         "an emphasis slide or a figure) between them, or move one to Backup")
    return found


def slide_budget(path):
    """(talk minutes or None, main-slide budget or None, how the budget was set) from the storyline's bullets:
    “**Talk length** · 20 minutes” (a range such as 20–25 minutes uses its upper end; “1 hour” and “Talk length:”
    also read) and an optional “**Main-slide budget** · 18” (or “none”) set by a recorded deck decision."""
    text = path.read_text(encoding="utf-8")
    talk = re.search(r"\*\*Talk length\*\*\s*[·:]\s*(?:\d+(?:\.\d+)?\s*(?:-|–|to)\s*)?(\d+(?:\.\d+)?)\s*"
                     r"(min|minutes?|h|hours?)\b", text, re.I)
    minutes = float(talk[1]) * (60 if talk and talk[2].lower().startswith("h") else 1) if talk else None
    fixed = re.search(r"\*\*Main-slide budget\*\*\s*[·:]\s*(\d+|none)\b", text, re.I)
    if fixed:
        return minutes, None if fixed[1].lower() == "none" else int(fixed[1]), "the storyline's Main-slide budget"
    if minutes is None:
        return None, None, None
    raw = os.environ.get("DECK_SLIDES_PER_MINUTE", "").strip()
    try:
        rate = float(raw) if raw else SLIDES_PER_MINUTE
    except ValueError:
        raise SystemExit(f"DECK_SLIDES_PER_MINUTE must be a positive number, not {raw!r}")
    if rate <= 0:
        raise SystemExit(f"DECK_SLIDES_PER_MINUTE must be a positive number, not {raw!r}")
    return minutes, round(minutes * rate), f"{minutes:g} minutes at {rate:g} main slide{'' if rate == 1 else 's'} a minute"


def budget_report(path, main_count):
    """One line on the main-slide count against the talk's budget, and whether it is over."""
    minutes, budget, basis = slide_budget(path)
    if minutes is None and basis is None:
        return ("talk length not recorded: add “**Talk length** · N minutes” to the storyline's audience lines", True)
    if budget is None:
        talk = f" for a {minutes:g}-minute talk" if minutes else ""
        return f"{main_count} main slides{talk}; a recorded deck decision sets no main-slide budget", False
    if main_count <= budget:
        return f"{main_count} main slides within the budget of {budget} ({basis})", False
    return (f"{main_count} main slides, {main_count - budget} over the budget of {budget} ({basis}): move supporting "
            "slides to Backup before splitting further, or merge two slides that serve one question", True)


def exhibit_forms(manifest):
    """Exhibit ID → its Type in the figure manifest beside the storyline (R table, R chart, Concept, R diagram ...)."""
    rows = []
    if manifest.is_file():
        found = re.search(r"^## Exhibits[ \t]*\n(.*?)(?=^#{1,6}[ \t]|\Z)", manifest.read_text(encoding="utf-8"),
                          re.M | re.S)
        for line in (found[1].splitlines() if found else []):
            line = line.strip()
            if line.startswith("|") and line.endswith("|"):
                rows.append([cell.strip() for cell in re.split(r"(?<!\\)\|", line[1:-1])])
    if len(rows) < 3 or "ID" not in rows[0] or "Type" not in rows[0]:
        return None
    ident, kind = rows[0].index("ID"), rows[0].index("Type")
    return {row[ident]: row[kind] for row in rows[2:] if len(row) > max(ident, kind)}


# Manifest Type words, by exhibit form. “overview”, then “concept”, then a fixed-form table word win over the rest;
# otherwise the first word in the Type decides. A Type with none of them fails the check.
# Manifest Type words, by exhibit form, matched case-insensitively (plurals and affixes such as “R … table” are fine).
# “overview”, then “concept”, then a fixed-form table word win; then the first explicit form word; then a content word.
FIXED_TABLES = {"question table": r"questions?\s+tables?", "discussion table": r"discussions?\s+tables?",
                "decision table": r"decisions?\s+tables?", "summary table": r"summary\s+tables?|summaries\s+tables?"}
# Where each fixed-form table belongs; elsewhere it is a plain table (for the run lint).
FIXED_HOME = {"question table": "Background", "discussion table": "Discussion", "decision table": "Discussion",
              "summary table": "Discussion"}
FORM_WORDS = (("timeline", r"time ?lines?"), ("table", r"tables?|matrix|matrices|lookups?"),
              ("chart", r"charts?|plots?|graphs?|bars?\b|curves?|histograms?|forest|scatter|heat ?maps?|waterfall|"
                        r"sankey|alluvial"),
              ("diagram", r"diagrams?|flows?|schematics?|\bmaps?\b|\bdags?\b|\btrees?\b"), ("text", r"\btext\b"),
              ("image", r"images?|screenshots?|photos?|photographs?"))
CONTENT_WORDS = (("diagram", r"\bdesign\b"), ("chart", r"incidence|survival|kaplan|figures?"))
FORM_HELP = ("overview; concept; question, discussion, decision or summary table; table, matrix, lookup; timeline; "
             "chart, plot, graph, bar, curve, histogram, forest, scatter, heatmap, waterfall, Sankey, alluvial; "
             "diagram, flow, schematic, map, DAG, tree; text; image, screenshot, photo; or, with none of these, "
             "design (a diagram) or incidence, survival, Kaplan–Meier, figure (a chart)")


def fixed_table(kind):
    """The fixed-form table a Type names (“R next decisions table” → decision table), or None."""
    return next((name for name, pattern in FIXED_TABLES.items() if re.search(pattern, kind, re.I)), None)


def form_family(kind):
    """A manifest Type reduced to its exhibit form: overview, concept, fixed table, timeline, table, chart, diagram,
    text or image ("R three-step flow with conditions box" → diagram), or "?" when the Type names no known form."""
    if re.search(r"\boverview\b", kind, re.I):
        return "overview"   # the project overview map: its own type, whatever drew it
    if re.search(r"concept", kind, re.I):
        return "concept"    # a concept stays a concept however it was drawn
    if fixed_table(kind):
        return "fixed table"
    for words in (FORM_WORDS, CONTENT_WORDS):
        hits = [(match.start(), name) for name, pattern in words if (match := re.search(pattern, kind, re.I))]
        if hits:
            return min(hits)[1]
    return "?"


NO_EXHIBIT = r"\s*(|[-–—]+|none|n/?a)\s*"


def form_runs(path, minimum=3):
    """Deck rhythm lint (a warning, never a failure): runs of three or more consecutive main slides whose exhibits
    have the same form and arrangement, read from the Slide plan's Exhibit IDs and the manifest's Type column."""
    forms = exhibit_forms(path.parent / "figure_manifest.md")
    if forms is None:
        print("exhibit-form runs: not checked (no figure_manifest.md with ID and Type beside the storyline)")
        return []
    rows = plan_rows(path)
    head = rows[0] if rows else []
    if not all(name in head for name in ("Section", "Exhibit IDs")):
        print("exhibit-form runs: not checked (the Slide plan has no Section or Exhibit IDs column)")
        return []
    col = {name: head.index(name) for name in ("Section", "Exhibit IDs", "Key") if name in head}
    runs, current = [], []
    for number, row in enumerate(rows[2:], 1):
        section = row[col["Section"]] if len(row) > col["Section"] else ""
        # The exhibit ID that starts each comma-separated part; older plans add a description after it.
        cell = row[col["Exhibit IDs"]] if len(row) > col["Exhibit IDs"] else ""
        ids = [match[1] for part in cell.split(",") if (match := re.match(r"\s*([A-Z]{1,2}\d+[A-Za-z]?)\b", part))]
        key = row[col["Key"]] if "Key" in col and len(row) > col["Key"] and row[col["Key"]] else (
            ids[0] if ids else str(number))
        # A fixed-form table counts as one only in its own section (questions in Background; Discussion, decisions
        # and the summary in Discussion); elsewhere it is a plain table.
        parts = [("fixed table" if FIXED_HOME[fixed_table(forms[i])] == section else "table")
                 if i in forms and form_family(forms[i]) == "fixed table" else
                 form_family(forms[i]) if i in forms else "?" for i in ids]
        form = (" + ".join(parts) if ids else "text only" if re.fullmatch(NO_EXHIBIT, cell, re.I) else "?")
        if section not in MAIN_SECTIONS or "?" in form.split(" + ") or "fixed table" in form.split(" + "):
            # A slide whose form is unknown breaks the run rather than joining it, and so do the fixed-form tables
            # in their own sections, whose forms the rules set.
            current = []
            continue
        if current and current[-1][2] == form:
            current.append((number, key, form))
        else:
            current = [(number, key, form)]
            runs.append(current)
    found = [run for run in runs if len(run) >= minimum]
    if not found:
        print(f"exhibit-form runs: none of {minimum} or more consecutive main slides")
    for run in found:
        print(f"warning: {len(run)} consecutive main slides in the same exhibit form ({run[0][2]}): "
              f"{', '.join(key for _, key, _ in run)} (slides {run[0][0]}–{run[-1][0]}). Give each the form its "
              "content needs, or keep the tables where exact lookup is the point.")
    return found


def read_slide(slide, number, width, height):
    texts, body, sources, notes, lines, off, pictures = [], [], [], [], [], [], []
    exhibits = 0
    backup_divider = False
    content_shapes = 0
    for shape in shapes(slide.shapes):
        if REVEAL.fullmatch(shape.name):
            continue  # click-step outline drawn over existing content, not content of its own
        content_shapes += 1
        backup_divider |= shape.name == "Backup divider"
        if None not in (shape.left, shape.top, shape.width, shape.height):
            if shape.left < 0 or shape.top < 0 or shape.left + shape.width > width + Emu(9525) or shape.top + shape.height > height + Emu(9525):
                off.append(f"{shape.name!r} ends at {(shape.left + shape.width) / 914400:.2f} x "
                           f"{(shape.top + shape.height) / 914400:.2f} in")
        if shape.has_text_frame and shape.text_frame.text.strip():
            text = shape.text_frame.text.strip()
            lines.append(text)
            runs = [run for para in shape.text_frame.paragraphs for run in para.runs]
            small = bool(runs) and runs[0].font.size is not None and runs[0].font.size.pt <= 10
            footer = shape.top is not None and shape.top > height * 0.85 and small
            placeholder = shape.is_placeholder and shape.placeholder_format.type == PP_PLACEHOLDER.SLIDE_NUMBER
            right_footer = footer and shape.left is not None and shape.left >= width * 0.9 and shape.name != "Source block"
            page_number = text == str(number) and (shape.name == "Slide number" or placeholder or right_footer)
            texts.append((text, page_number))
            if page_number:
                content_shapes -= 1
                continue
            if shape.name == "Source block" or footer:
                sources.append(text)
            else:
                body.append(text)
            if shape.name == "Exhibit note":
                notes.append(len(text.splitlines()))
        elif shape.shape_type in (MSO_SHAPE_TYPE.PICTURE, MSO_SHAPE_TYPE.LINKED_PICTURE):
            exhibits += 1
            descriptions = shape._element.xpath(".//p:cNvPr/@descr")
            lines.append(f"[image: {descriptions[0] if descriptions else 'Figure'}]")
            try:
                blob = shape.image.blob
            except (AttributeError, KeyError, ValueError):
                blob = None   # a linked picture has no embedded bytes
            pictures.append({"blob": blob, "alt": image_text.alt_text(shape), "name": shape.name})
        elif shape.has_table:
            exhibits += 1
            for row in shape.table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                lines.append("| " + " | ".join(cells) + " |")
                texts.extend((cell, False) for cell in cells)
                body.extend(cells)
        elif shape.has_chart:
            exhibits += 1
            for label, text in chart_text(shape.chart):
                lines.append(f"[chart {label}] {text}")
                texts.append((text, False))
                body.append(text)
    standalone = content_shapes == 1 and len(body) == 1 and not sources and not exhibits
    return texts, body, sources, notes, lines, off, exhibits, backup_divider, standalone, pictures


THEME_FILE = "deck-theme.txt"
IMAGE_TEXT = "image-text.json"
HEADING_SHAPES = ("Slide title", "Section label", "Analysis tag", "Backup label")   # not body words


def contrast(hex_colour):
    """WCAG contrast ratio of a colour on white."""
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (0, 2, 4))
    return 1.05 / (0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b) + 0.05)


def write_theme(presentation, path):
    """Font, size, weight and colour of each named text role as set in the file, for the design reviewer."""
    styles = {}
    for number, slide in enumerate(presentation.slides, 1):
        for shape in shapes(slide.shapes):
            if not shape.has_text_frame or not shape.text_frame.text.strip():
                continue
            role = shape.name if not re.fullmatch(r"(Text|TextBox|Rectangle) ?\d+", shape.name) else "other text"
            for paragraph in shape.text_frame.paragraphs:
                for run in paragraph.runs:
                    if not run.text.strip():
                        continue
                    font = run.font
                    try:
                        colour = str(font.color.rgb) if font.color and font.color.type is not None else "000000"
                    except AttributeError:
                        colour = "000000"
                    key = (role, font.name or "theme font", font.size.pt if font.size else None, bool(font.bold), colour)
                    styles.setdefault(key, set()).add(number)
    lines = ["# Text styles as set in the deck file", "",
             "Sizes are points at slide size; contrast is the nominal colour on the white slide. Read sizes and "
             "colours here instead of estimating them from rendered pixels.", "",
             "| Role | Font | Size | Weight | Colour | Contrast on white | Slides |", "|---|---|---|---|---|---|---|"]
    for (role, face, size, bold, colour), numbers in sorted(styles.items(), key=lambda item: (item[0][0], min(item[1]))):
        ordered = sorted(numbers)
        span = ", ".join(str(n) for n in ordered[:12]) + (f" and {len(ordered) - 12} more" if len(ordered) > 12 else "")
        lines.append(f"| {role} | {face} | {f'{size:g} pt' if size else 'default'} | {'bold' if bold else 'regular'} | "
                     f"#{colour} | {contrast(colour):.1f}:1 | {span} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def check(deck, md, config, plan_path=None, drawn=()):
    codes = policy_entries(config, "deck_codes.txt", "DECK_CODES")
    banned = policy_entries(config, "deck_banned.txt", "DECK_BANNED")
    allow = allow_entries(config)
    policy = {"codes": codes, "banned": banned, "allow": allow}
    (md.parent / "wording-policy.json").write_text(json.dumps(policy, indent=2) + "\n", encoding="utf-8")
    code_patterns = [
        (re.compile(r"(?<!\w)" + re.escape(code) + r"(?!\w)", re.I), f"working code {code!r}")
        for code in codes
    ]
    banned_patterns = [(phrase_pattern(phrase), f"banned phrase {phrase!r}") for phrase in banned]
    presentation = Presentation(deck)
    width, height = presentation.slide_width, presentation.slide_height
    lines = [f"# {deck.stem} slide text", ""]
    failures, warnings, allowed_hits = [], [], []
    in_backup = False
    main = []
    plan = sublabels = None
    labels = section_labels(config)
    if plan_path is None:
        failures.append("no slide plan: pass --slide-plan or keep storyline.md in the policy directory")
    else:
        plan = slide_plan(plan_path)
        sublabels = plan_column(plan_path, SUBLABEL)
        if len(plan) != len(presentation.slides):
            failures.append(f"the deck has {len(presentation.slides)} slides; the slide plan has {len(plan)}")
    working = list(image_text.WORKING)
    if plan_path is not None:
        manifest = exhibit_forms(plan_path.parent / "figure_manifest.md") or {}
        ids = {key for key in (plan_column(plan_path, "Key") or []) + list(manifest)
               if re.fullmatch(r"[A-Z]{1,2}\d+[a-z]?", key or "")}
        working += [(re.compile(r"(?<![\w-])" + re.escape(key) + r"(?![\w-])"), f"slide key or exhibit ID {key}")
                    for key in sorted(ids)]
    roles = None
    if plan_path is not None and plan is not None:
        roles, role_problems = role_plan(plan_path)
        # A missing or unknown role never lifts the ceiling; a missing manifest only loses the guides.
        failures.extend(problem for problem in role_problems if not problem.startswith("no figure_manifest"))
        warnings.extend(problem for problem in role_problems if problem.startswith("no figure_manifest"))
    body_counts, slide_guides, infos = [], [], []
    records = image_text.load_records(drawn)
    engine = image_text.ocr_engine()
    image_record = {"from_records": 0, "ocr": engine[1] if engine else None, "read_by_ocr": 0, "to_read": []}
    for number, slide in enumerate(presentation.slides, 1):
        (texts, body, sources, notes, slide_lines, off, exhibits, marked, standalone,
         pictures) = read_slide(slide, number, width, height)
        prefix = f"slide {number}: "
        if marked and not standalone:
            failures.append(prefix + "marked Backup divider must be standalone")
        if standalone and (marked or body[0].casefold() == "backup"):
            if in_backup or number in (1, len(presentation.slides)):
                failures.append(prefix + "Backup requires one divider between main slides and a nonempty supplement")
            else:
                in_backup = True
        failures.extend(prefix + problem for problem in off)
        slide_allow = [entry for entry in allow if entry["slide"] == number]
        all_text = [text for text, _ in texts]
        code_text = [text for text, page_number in texts if not page_number]
        code_violations, code_exceptions = policy_matches(code_text, code_patterns, slide_allow)
        banned_violations, banned_exceptions = policy_matches(all_text, banned_patterns, slide_allow)
        exceptions = code_exceptions + banned_exceptions
        failures.extend(prefix + problem for problem in code_violations + banned_violations)
        allowed_hits.extend(prefix + problem for problem in exceptions)
        warnings.extend(prefix + problem for problem in matches(all_text, LINT))
        # Text outside the native boxes: words drawn inside images, alt text and speaker notes get the same lists.
        other, drawn_words, table_rows = [], 0, 0
        for index, picture in enumerate(pictures, 1):
            if picture["alt"]:
                other.append(("alt text", picture["alt"]))
            item = image_text.drawn_strings(picture["blob"], records) if picture["blob"] else None
            read = None
            if engine and picture["blob"]:
                with tempfile.TemporaryDirectory() as scratch:
                    png = Path(scratch) / "image.png"
                    png.write_bytes(picture["blob"])
                    read = image_text.ocr(engine[0], png)
            if item:
                image_record["from_records"] += 1
                other += [("drawn text", text) for text in item["strings"]]
                drawn_words += image_text.drawn_words(item["strings"])
                table_rows += item.get("rows") or 0
                slide_lines.append(f"[drawn text in {item['file']}: " +
                                   " · ".join(" ".join(text.split()) for text in item["strings"]) + "]")
                # A hand-listed record (base graphics) can miss a string: OCR, when installed, reads it too.
                missing = image_text.unrecorded_words(read, item["strings"]) if read else []
                if missing:
                    other += [("image text (OCR)", line) for line in read.splitlines() if line.strip()]
                    warnings.append(prefix + f"image {index} ({item['file']}): OCR reads words its drawn-text record "
                                    f"lacks ({', '.join(missing[:5])}); list every drawn string")
                continue
            if read is not None:
                image_record["read_by_ocr"] += 1
                other += [("image text (OCR)", line) for line in read.splitlines() if line.strip()]
                drawn_words += image_text.drawn_words(read.splitlines())
                slide_lines.append(f"[image text by OCR: {' '.join(read.split())}]")
            else:
                image_record["to_read"].append({"slide": number, "image": index, "shape": picture["name"],
                                                "alt": picture["alt"]})
                warnings.append(prefix + f"image {index} has no drawn-text record and no OCR read it: its words are "
                                "not counted; read it against the wording lists and record the result in "
                                "visual_scan.md")
        speaker = image_text.notes_text(slide)
        if speaker:
            other.append(("speaker notes", speaker))
            slide_lines.append(f"[speaker notes: {' '.join(speaker.split())}]")
        for kind in dict.fromkeys(kind for kind, _ in other):
            found = [text for k, text in other if k == kind]
            code_hits, code_allowed = policy_matches(found, code_patterns, slide_allow)
            banned_hits, banned_allowed = policy_matches(found, banned_patterns, slide_allow)
            failures.extend(prefix + f"{kind}: {problem}" for problem in code_hits + banned_hits)
            allowed_hits.extend(prefix + f"{kind}: {problem}" for problem in code_allowed + banned_allowed)
            warnings.extend(prefix + f"{kind}: {problem}" for problem in matches(found, LINT))
        working_hits, working_allowed = policy_matches(all_text + [text for _, text in other], working, slide_allow)
        warnings.extend(prefix + f"working identifier: {problem}" for problem in working_hits)
        allowed_hits.extend(prefix + problem for problem in working_allowed)
        for source in sources:
            for part in source.split("; "):
                if YEAR.search(part) and PUBLISHED.search(part) and not FULL.search(part):
                    warnings.append(prefix + f"publication without volume and pages, DOI, PMID or URL (check it): {part[:70]!r}")
        steps, reveal_problem = reveal_steps(slide)
        if reveal_problem:
            failures.append(prefix + reveal_problem)
        failures.extend(prefix + problem for problem in reveal_crossings(slide))
        # Claim titles on main content and Backup slides must hold one line; cover and divider titles may wrap to two.
        planned_section = plan[number - 1][0] if plan and number <= len(plan) else None
        if planned_section in (*LABELLED, "Backup"):
            too_wide, near_edge = title_width(slide, planned_section)
            if too_wide:
                failures.append(prefix + too_wide)
            if near_edge:
                warnings.append(prefix + near_edge)
        shown = header_label(slide)
        backup_line = header_parts(slide, "Backup label")
        if plan and number <= len(plan):
            planned = plan[number - 1][0]
            sublabel = sublabels[number - 1] if sublabels else ""
            if planned in LABELLED and shown != labels[planned]:
                failures.append(prefix + f"header section label {shown or 'none'!r}; the slide plan says {planned} "
                                f"(shown as {labels[planned]!r})")
            elif planned not in LABELLED and shown:
                failures.append(prefix + f"header section label {shown!r} on a {planned} slide")
            elif planned in LABELLED and sublabel:
                parts = header_parts(slide)
                if len(parts) < 2 or parts[1] != sublabel:
                    failures.append(prefix + f"header sub-label {(parts[1] if len(parts) > 1 else 'none')!r}; the slide "
                                    f"plan's {SUBLABEL} says {sublabel!r}")
            if backup_line and planned != "Backup":
                failures.append(prefix + f"Backup header line on a {planned} slide")
            elif backup_line == "several" or backup_line and (backup_line[0] != labels["Backup"] or len(backup_line) < 2):
                failures.append(prefix + f"Backup header line must read “{labels['Backup']} · question”")
            elif backup_line and sublabel and backup_line[1] != sublabel:
                failures.append(prefix + f"Backup header {backup_line[1]!r}; the slide plan's {SUBLABEL} says {sublabel!r}")
        native_words = sum(image_text.words(text) for text in body)
        words = native_words + drawn_words
        heading = sum(image_text.words(shape.text_frame.text) for shape in shapes(slide.shapes)
                      if shape.name in HEADING_SHAPES and shape.has_text_frame)
        body_counts.append(words - heading)
        if not in_backup:
            main.append(number)
            role, form = roles[number - 1] if roles and number <= len(roles) else ("", None)
            # Every word a reader sees counts, drawn words included. The role governs: signpost, emphasis and
            # concept slides (and a slide whose role or form is unknown) keep the hard 60-word ceiling; the others
            # get their type's guide.
            kind, guide, hard = role_guide(role, form, table_rows)
            ceiling = words if hard else 0
            margin = CONCEPT_MARGIN if kind == "concept" else GUIDE_MARGIN
            if guide and planned_section in MAIN_SECTIONS and words - heading > guide * margin:
                warnings.append(prefix + f"{words - heading} body words on a {kind} slide ({role}); its guide is about "
                                f"{guide}")
            slide_guides.append((role, kind, guide))
            for count, limit, label in (
                (ceiling, MAX_MAIN_WORDS,
                 f"words on a {kind or 'main'} slide ({native_words} native, {drawn_words} drawn in images)"
                 + ("; cut words or split the slide by claim; only if it is material to look up, set its Role to "
                    "reference" if hard and role != "reference" else "")),
                (exhibits, MAX_MAIN_EXHIBITS, "exhibits on main slide"),
                (max(notes, default=0), MAX_NOTE_LINES, "explicit lines under an exhibit"),
            ):
                if count > limit:
                    failures.append(prefix + f"{count} {label} (maximum {limit})")
        section = "Backup" if in_backup else "Main"
        lines += [f"<!-- Slide {number} | {section} | {native_words} native words | {drawn_words} drawn words | "
                  f"{body_counts[-1]} body words | "
                  + (f"role {slide_guides[-1][0] or 'none'}, {slide_guides[-1][1] or 'no type'}, "
                     f"guide {slide_guides[-1][2] or 'none'} | " if not in_backup and roles else "") +
                  f"{exhibits} exhibits -->", *slide_lines]
        if steps:
            lines.append(f"[progressive reveal: {steps} click steps; the static render shows every step outline at once]")
        lines.append("")
        lines += [f"Allowed wording · {exception}" for exception in exceptions]
        if exceptions:
            lines.append("")
    md.write_text("\n".join(lines), encoding="utf-8")
    if roles and len(plan) == len(body_counts):
        sections = [section for section, _ in plan]
        warnings.extend("pacing: " + problem for problem in
                        pacing(sections, [role for role, _ in roles], body_counts))
    if plan_path is not None:
        line, over = budget_report(plan_path, sum(1 for number in main if plan and number <= len(plan)
                                                  and plan[number - 1][0] in MAIN_SECTIONS))
        (warnings if over else infos).append(line)
    write_theme(presentation, md.parent / THEME_FILE)
    (md.parent / "main-slides.json").write_text(json.dumps(main) + "\n", encoding="utf-8")
    keys = plan_column(plan_path, "Key") if plan_path is not None and plan is not None else None
    (md.parent / SLIDE_KEYS).write_text(json.dumps(keys or []) + "\n", encoding="utf-8")
    (md.parent / IMAGE_TEXT).write_text(json.dumps(image_record, indent=2) + "\n", encoding="utf-8")
    to_read = image_record["to_read"]
    if to_read:
        (md.parent / image_text.TO_READ).write_text(
            "Images without a drawn-text record, read by no OCR engine. Read each against deck_codes.txt and "
            "deck_banned.txt and record the result in visual_scan.md, one line per image starting “slide N, image M”; "
            "deck.sh lock refuses the delivered check until it does.\n" +
            "".join(f"slide {item['slide']}, image {item['image']} ({item['shape']}): {item['alt'] or 'no alt text'}\n"
                    for item in to_read), encoding="utf-8")
    print(f"opened: {len(presentation.slides)} slides; text written to {md}")
    for info in infos:
        print(info)
    print(f"image text: {image_record['from_records']} images from drawn-text records, "
          f"{image_record['read_by_ocr']} by OCR ({image_record['ocr'] or 'no engine found'}), "
          f"{len(to_read)} to read by eye" + (f" (listed in {image_text.TO_READ})" if to_read else ""))
    print("check failures: none" if not failures else "check failures:\n  " + "\n  ".join(failures))
    print("lint warnings: none" if not warnings else "lint warnings:\n  " + "\n  ".join(warnings))
    if allowed_hits:
        print("allowed wording:\n  " + "\n  ".join(allowed_hits))
    return int(bool(failures))


def render(deck, out, renderer):
    import pypdfium2 as pdfium

    from render_layout import contact_sheets, inspect_page

    pdf = out / (deck.stem + ".pdf")
    with tempfile.TemporaryDirectory(prefix=".lo-profile-", dir=out) as profile:
        try:
            result = subprocess.run(
                [renderer, f"-env:UserInstallation={Path(profile).as_uri()}",
                 "--headless", "--convert-to", "pdf", "--outdir", str(out), str(deck)],
                capture_output=True, text=True, timeout=600,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise SystemExit(f"renderer failed: {error}") from error
    if result.returncode:
        reason = result.stderr.strip() or result.stdout.strip() or "no message"
        print(f"{renderer} exited {result.returncode}: {reason}\n"
              "LibreOffice usually cannot start inside an agent sandbox. Run this check outside the "
              "sandbox or on an authorized host; no check.json was written.", file=sys.stderr)
        raise SystemExit(RENDERER_FAILED)
    if not pdf.is_file() or pdf.stat().st_mtime_ns <= deck.stat().st_mtime_ns:
        raise SystemExit("renderer did not produce a PDF newer than the checked deck")
    presentation = Presentation(deck)
    expected = len(presentation.slides)
    layout_issues = []
    with pdfium.PdfDocument(pdf) as doc:
        if len(doc) != expected:
            raise SystemExit(f"rendered PDF has {len(doc)} pages; expected {expected} slides")
        for index, page in enumerate(doc, 1):
            problems = inspect_page(page, presentation.slides[index - 1],
                                    presentation.slide_width, presentation.slide_height)
            layout_issues.extend(f"slide {index}: {problem}" for problem in problems)
            bitmap = page.render(scale=100 / 72)
            bitmap.to_pil().save(out / f"slide-{index:02d}.png")
            bitmap.close()
            page.close()
    print(f"rendered {expected} slides to {out}/slide-NN.png")
    main = json.loads((out / "main-slides.json").read_text(encoding="utf-8"))
    sheets = contact_sheets(out, main)
    report = out / "render-layout.txt"
    report.write_text("\n".join(layout_issues) + "\n" if layout_issues else "No detected text-layout defects.\n", encoding="utf-8")
    if sheets:
        print(f"main-slide contact sheets: {out}/main-contact-sheet-*.png")
    if layout_issues:
        raise SystemExit("rendered text-layout failures:\n  " + "\n  ".join(layout_issues))
    return pdf, sheets


def sha256(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def finish(deck, out, renderer):
    pdf, sheets = render(deck, out, renderer) if renderer else (None, [])
    slides = len(Presentation(deck).slides)
    policy = out / "wording-policy.json"
    record = {
        "deck": deck.name,
        "pptx_sha256": sha256(deck),
        "slides": slides,
        "mode": "rendered" if pdf else "inspection-only",
        "wording_policy": policy.name,
        "wording_policy_sha256": sha256(policy),
    }
    # Files the design reviewer reads beside the images: native slide text, text styles and the layout report.
    support = [(deck.with_suffix(".md").name, "slide_text"), (THEME_FILE, "theme"), ("render-layout.txt", "render_layout"),
               (IMAGE_TEXT, "image_text"), (image_text.TO_READ, "images_to_read")]
    for name, key in support:
        if (out / name).is_file():
            record[key] = {"file": name, "sha256": sha256(out / name)}
    if pdf:
        record.update(pdf=pdf.name, pdf_sha256=sha256(pdf), renderer=renderer)
        record["main_slides"] = json.loads((out / "main-slides.json").read_text(encoding="utf-8"))
        record["contact_sheets"] = [{"file": path.name, "sha256": sha256(path)} for path in sheets]
        record["images"] = [
            {"file": f"slide-{number:02d}.png", "sha256": sha256(out / f"slide-{number:02d}.png")}
            for number in range(1, slides + 1)
        ]
    (out / "check.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def verify_file(directory, filename, digest):
    if not filename or Path(filename).name != filename or filename in (".", ".."):
        raise SystemExit(f"invalid artifact filename: {filename!r}")
    path = directory / filename
    if not path.is_file() or sha256(path) != digest:
        raise SystemExit(f"missing or changed artifact: {path}")


def main_slide_title(slide):
    candidates = [shape for shape in shapes(slide.shapes)
                  if shape.has_text_frame and shape.text_frame.text.strip()]
    named = [shape for shape in candidates if shape.name == "Slide title"]
    if len(named) > 1:
        raise SystemExit("last main slide has more than one named title")
    title = named[0] if named else slide.shapes.title
    if title is None:
        # Older decks may use a plain text box for the title.
        def title_rank(shape):
            sizes = [run.font.size.pt for paragraph in shape.text_frame.paragraphs
                     for run in paragraph.runs if run.font.size]
            return max(sizes, default=0), -(shape.top or 0)

        title = max(candidates, key=title_rank, default=None)
    return " ".join(title.text_frame.text.split()) if title is not None else ""


def verify(run, packet, *, expected_main=None):
    identity = run / "check.json"
    if not identity.is_file():
        raise SystemExit(f"no completed check record: {identity}")
    identity_bytes = identity.read_bytes()
    record = json.loads(identity_bytes)
    verify_file(run, record["deck"], record["pptx_sha256"])
    verify_file(run, record["wording_policy"], record["wording_policy_sha256"])
    images = record.get("images", [])
    if record["mode"] == "rendered":
        verify_file(run, record["pdf"], record["pdf_sha256"])
        expected = [f"slide-{n:02d}.png" for n in range(1, record["slides"] + 1)]
        if [image["file"] for image in images] != expected:
            raise SystemExit("image list does not match the checked slide order")
        for item in images + record.get("contact_sheets", []):
            verify_file(run, item["file"], item["sha256"])
    if packet:
        if not images:
            raise SystemExit("a rendered check is required to stage reviewer images")
        if expected_main is not None:
            main = record.get("main_slides")
            if not main or main != list(range(1, len(main) + 1)) or len(main) > len(images):
                raise SystemExit("recheck the deck to identify its main slides before first-viewer review")
            count, title = expected_main
            if len(main) != count:
                raise SystemExit(f"checked deck has {len(main)} main slides; approved slide plan has {count}")
            actual_title = main_slide_title(Presentation(run / record["deck"]).slides[count - 1])
            if actual_title != title:
                raise SystemExit(f"last main title in the checked deck differs from the approved slide plan: {actual_title!r}")
            images = images[:len(main)]
            record["images"] = images
        packet.mkdir(parents=True, exist_ok=True)
        if any(packet.iterdir()):
            raise SystemExit(f"use an empty reviewer image directory: {packet}")
        for image in images:
            shutil.copyfile(run / image["file"], packet / image["file"])
            verify_file(packet, image["file"], image["sha256"])
        print(f"staged {len(images)} verified images in {packet}")
    digest = hashlib.sha256(identity_bytes).hexdigest()
    print(f"verified {record['mode']} check identity: {digest}")
    return record, digest


def slide_text_file(run, text_only):
    """The slide text file of a passing check run, or with text_only any check folder or .md file."""
    if run.is_file() and text_only:
        return run
    if (run / "check.json").is_file():
        record = json.loads((run / "check.json").read_text(encoding="utf-8"))
        return run / (Path(record["deck"]).stem + ".md")
    if not text_only:
        raise SystemExit(f"no check.json in {run}: diff compares passing checks only; add --text to compare the "
                         "slide text of structural checks")
    found = [path for path in sorted(run.glob("*.md"))
             if path.read_text(encoding="utf-8").startswith("# ") and "<!-- Slide 1 |" in path.read_text(encoding="utf-8")]
    if len(found) != 1:
        raise SystemExit(f"expected one slide text file in {run}; pass the .md file itself")
    return found[0]


def slide_texts(run, text_only=False):
    """Native text per slide from a check run's slide text file, keyed by physical slide number."""
    text = slide_text_file(run, text_only).read_text(encoding="utf-8")
    slides = {}
    pieces = re.split(r"(?m)^<!-- Slide (\d+) \|[^\n]*-->\n", text)
    for number, body in zip(pieces[1::2], pieces[2::2]):
        slides[int(number)] = [line for line in body.strip().splitlines() if not line.startswith("Allowed wording")]
    return slides


SLIDE_KEYS = "slide-keys.json"
OVERTURN_OPTIONS = ("Delete or merge", "Detail to Backup", "Split by claim", "Exhibit form", "Role")
# Change in kind takes one or more of these values, separated by “; ”. Only a split or a move to another slide lets
# a stalled slide gain words.
CHANGES = ("none", "reworded", "gloss replacing words", "cut", "split", "moved to Backup", "moved to another slide",
           "merged", "deleted", "new form", "new role")
# Change in kind is read case-insensitively; the Overturn record's option names are accepted for the same changes.
CHANGE_SYNONYMS = {"split by claim": "split", "detail to backup": "moved to Backup", "exhibit form": "new form",
                   "role": "new role", "delete": "deleted", "merge": "merged", "gloss": "gloss replacing words"}
GROWTH_ALLOWED = ("split", "moved to Backup", "moved to another slide")
GONE_ALLOWED = ("split", "moved to Backup", "moved to another slide", "merged", "deleted")
STALL_COLUMNS = ("Round", "Reader", "Slide key", "Stuck", "Stuck reason", "Change in kind", "Disposition")


def slide_words(run, text_only=False):
    """{slide number: visible words (native plus drawn)} and {slide key: number} for a check run or slide text file.
    A run without slide keys cannot be compared by key and fails."""
    path = slide_text_file(run, text_only)
    words = {int(m[1]): int(m[2]) + int(m[3] or 0) for m in re.finditer(
        r"(?m)^<!-- Slide (\d+) \|[^|]*\| (\d+) native words(?: \| (\d+) drawn words)?", path.read_text(encoding="utf-8"))}
    keys_file = path.parent / SLIDE_KEYS
    keys = json.loads(keys_file.read_text(encoding="utf-8")) if keys_file.is_file() else []
    if not any(keys):
        raise SystemExit(f"no slide keys beside {path} ({SLIDE_KEYS}): rerun deck.sh check with the slide plan, so "
                         "stalled slides can be followed by key")
    return words, {key: number for number, key in enumerate(keys, 1) if key}


def pipe_tables(path):
    """Every pipe table in a Markdown file: (first line number, header cells, body rows as cell lists)."""
    tables, current = [], None
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if line.startswith("|") and line.endswith("|") and len(line) > 1:
            cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line[1:-1])]
            if current is None:
                current = [number, cells, []]
                tables.append(current)
            elif not all(re.fullmatch(r":?-+:?", cell) for cell in cells if cell):
                current[2].append((number, cells))
        else:
            current = None
    return tables


def header_name(cell):
    """A column name as compared: letter case, punctuation such as “?” and extra spaces ignored."""
    return " ".join(re.sub(r"[^\w ]+", " ", cell).split()).casefold()


def empty_dash(cell):
    """A cell of only dashes (“—”, “-”) reads as empty."""
    return "" if re.fullmatch(r"\s*[-–—]+\s*", cell) else cell


OVERTURN_COLUMNS = ("Slide key", *OVERTURN_OPTIONS, "Chosen and why")


def fix_log_tables(path):
    """Every stall table and Overturn record table in the fix log, found by its header wherever it sits.
    Returns (stall rows, overturn rows, lines describing each table found, problems). A table whose header has a
    slide column and a stuck or stall column but is neither kind, a row whose cell count differs from its header,
    and a “… stalls” heading whose section holds no stall table are problems; nothing stall-like is skipped."""
    stall_rows, overturn_rows, found, problems = [], [], [], []
    stall_names = {header_name(c): c for c in STALL_COLUMNS}
    overturn_names = {header_name(c): c for c in OVERTURN_COLUMNS}
    stall_lines = []
    for line, head, body in pipe_tables(path):
        names = [header_name(cell) for cell in head]
        if set(stall_names) <= set(names):
            kind, columns, target = "stall", stall_names, stall_rows
            stall_lines.append(line)
        elif set(overturn_names) <= set(names):
            kind, columns, target = "Overturn record", overturn_names, overturn_rows
        else:
            if any(name.startswith("slide") for name in names) and any("stuck" in n or "stall" in n for n in names):
                problems.append(f"line {line}: a table with slide and stuck columns that is neither a stall table "
                                f"({' | '.join(STALL_COLUMNS)}) nor an Overturn record; it is not read")
            continue
        found.append(f"{kind} table at line {line}: {len(body)} rows")
        for number, row in body:
            if len(row) != len(head):
                problems.append(f"line {number}: {len(row)} cells; the {kind} table header has {len(head)}")
            else:
                target.append({"line": number, **{columns.get(name, cell): empty_dash(value)
                                                  for name, cell, value in zip(names, head, row)}})
    # Every heading about stalls must hold a stall table in its section (to the next heading of its level or higher).
    lines = path.read_text(encoding="utf-8").splitlines()
    headings = [(number, len(m[1]), m[2]) for number, text in enumerate(lines, 1)
                if (m := re.match(r"(#{1,6})[ \t]+(.*)", text))]
    for index, (number, level, text) in enumerate(headings):
        if "stalls" not in header_name(text).split():
            continue
        stop = next((n for n, lvl, _ in headings[index + 1:] if lvl <= level), len(lines) + 1)
        if not any(number < line < stop for line in stall_lines):
            problems.append(f"line {number}: heading “{text.strip()}” holds no stall table; record a round with no "
                            "stalls as a row with Slide key none")
    return stall_rows, overturn_rows, found, problems


def round_order(cell):
    """(round number, 0 for a full round or 1 for a short pass) from “R3”, “3”, “R4 short”."""
    match = re.fullmatch(r"\s*R?(\d+)\s*(short)?\s*", cell or "", re.I)
    return (int(match[1]), int(bool(match[2]))) if match else None


def reader_of(cell):
    """(reader, readers) from “1”, “A”, “1/2”, “1 of 2”, “2/2”."""
    match = re.fullmatch(r"\s*(\w+)\s*(?:(?:/|of)\s*(\d+))?\s*", cell or "", re.I)
    return (match[1], int(match[2]) if match[2] else None) if match else None


def change_values(cell):
    """The Change-in-kind values in a cell, canonical, and the parts that are not on the list."""
    values, unknown = [], []
    for part in (part.strip() for part in cell.split(";")):
        if not part:
            continue
        key = part.casefold()
        value = next((c for c in CHANGES if c.casefold() == key), None) or CHANGE_SYNONYMS.get(key)
        (values if value else unknown).append(value or part)
    return values, unknown


def overturn_check(previous, current, fix_log, text_only=False):
    """Stalled-slide rules for the latest round in the fix log (references/fix_log.md). Fails closed: anything the
    parser cannot read is a failure. Returns failures."""
    stalls, records, found, failures = fix_log_tables(fix_log)
    for line in found:
        print(line)
    headings = re.findall(r"(?im)^#{1,6}[ \t]+first-viewer stalls\b.*$", fix_log.read_text(encoding="utf-8"))
    if not any(line.startswith("stall") for line in found):
        failures.append(f"{fix_log.name}: no stall table with the columns {', '.join(STALL_COLUMNS)}"
                        + (f" (under {len(headings)} “First-viewer stalls” heading{'s' if len(headings) > 1 else ''})"
                           if headings else ""))
    elif not stalls and not failures:
        failures.append(f"{fix_log.name}: the stall table has no rows; record a round with no stalls as "
                        "“| R1 | 1 | none | no | | none | |”")
    by_round = {}
    for row in stalls:
        order, reader = round_order(row["Round"]), reader_of(row["Reader"])
        stuck = row["Stuck"].strip().casefold()
        key = row["Slide key"].strip()
        changes, unknown = change_values(row["Change in kind"])
        none_row = key.casefold() == "none"
        if (order is None or reader is None or stuck not in ("yes", "no") or not key or unknown
                or (not changes and not none_row) or (none_row and (stuck != "no" or set(changes) - {"none"}))):
            failures.append(f"line {row['line']} ({row['Round']}, {key or 'no key'}): unreadable; Round is R<n> or "
                            "“R<n> short”, Reader a name or “1/2”, Stuck yes or no, Change in kind one or more of "
                            f"{', '.join(CHANGES)}; a round with no stalls is one row with Slide key none, Stuck no"
                            + (f" (not {', '.join(unknown)})" if unknown else ""))
            continue
        entry = by_round.setdefault(order, {})
        if not none_row:
            entry.setdefault(key, []).append((reader, stuck == "yes", changes))
    if failures:
        return failures
    ordered = sorted(by_round)
    latest = ordered[-1]

    def readers_in(order, key):
        marks = by_round[order].get(key, [])
        return max([len(marks)] + [total for (_, total), _, _ in marks if total])

    def counted(order, key):
        """Stuck in this round unit: its one reader, or every reader of a pass with two or more."""
        marks = by_round.get(order, {}).get(key, [])
        return bool(marks) and sum(stuck for _, stuck, _ in marks) == readers_in(order, key)
    # Only the latest round is checked: a slide its reader passed is not failed for an older stall.
    twice = {}
    for key in by_round[latest]:
        if not counted(latest, key):
            continue
        label = f"R{latest[0]}{' short' if latest[1] else ''}"
        if readers_in(latest, key) >= 2:
            twice[key] = f"{label}, every reader"
        before = (latest[0], 0) if latest[1] else (latest[0] - 1, 0)
        if counted(before, key):
            twice.setdefault(key, f"R{before[0]} and {label}")
    before, before_keys = slide_words(previous, text_only)
    after, after_keys = slide_words(current, text_only)
    flagged = [key for key, marks in by_round[latest].items() if any(stuck for _, stuck, _ in marks)]
    print(f"Word change on slides flagged in round R{latest[0]}{' short' if latest[1] else ''}"
          + ("" if flagged else ": none flagged"))
    for key in flagged:
        changes = {change for _, _, row_changes in by_round[latest][key] for change in row_changes}
        if key not in before_keys:
            failures.append(f"{key}: flagged, but not a slide key of the previous check")
            continue
        if key not in after_keys:
            if changes & set(GONE_ALLOWED):
                print(f"  {key}: gone from the new check ({', '.join(sorted(changes & set(GONE_ALLOWED)))})")
            else:
                failures.append(f"{key}: gone from the new check, but Change in kind records no split, move, merge "
                                "or deletion")
            continue
        old, new = before[before_keys[key]], after[after_keys[key]]
        print(f"  {key}: {old} → {new} visible words ({new - old:+d})")
        if new > old and not changes & set(GROWTH_ALLOWED):
            failures.append(f"{key}: a stalled slide grew from {old} to {new} visible words; its fix may add words "
                            "only with split, moved to Backup or moved to another slide in Change in kind")
    overturn = {row["Slide key"]: row for row in records}
    for key, when in twice.items():
        record = overturn.get(key)
        if record is None:
            failures.append(f"{key}: stuck twice ({when}) with no Overturn record row")
            continue
        cells = [record[option].strip().casefold() for option in OVERTURN_OPTIONS]
        chosen = next((index for index, cell in enumerate(cells) if cell.startswith("chosen")), None)
        if chosen is None or not record["Chosen and why"].strip():
            failures.append(f"{key}: the Overturn record chooses none of the five options, or gives no reason; "
                            "rewording alone is not a fix")
        elif any(not re.match(r"rejected\b\W*\w", cell) for cell in cells[:chosen]):
            failures.append(f"{key}: the Overturn record must reject each earlier option with a reason "
                            f"(“rejected: …”) before choosing {OVERTURN_OPTIONS[chosen]!r}")
    return failures


def diff(previous, current, text_only=False, fix_log=None):
    """Print changed text per slide between two check runs, for the fix log's qualifier diff."""
    import difflib

    before, after = slide_texts(previous, text_only), slide_texts(current, text_only)
    changed = 0
    for number in sorted(set(before) | set(after)):
        old, new = before.get(number, []), after.get(number, [])
        if old == new:
            continue
        changed += 1
        print(f"## Slide {number}" + (" (new)" if not old else " (removed)" if not new else ""))
        for line in difflib.unified_diff(old, new, lineterm="", n=0):
            if not line.startswith(("---", "+++", "@@")):
                print(line)
        print()
    print(f"{changed} slides with changed text. Physical slide numbers are compared; a moved slide shows as changed "
          "at both places. Text drawn in images appears as its [drawn text …] or [image text by OCR …] line; an image "
          "with neither is not compared.")
    if fix_log:
        failures = overturn_check(previous, current, fix_log, text_only)
        print("stalled-slide failures: none" if not failures else "stalled-slide failures:\n  " + "\n  ".join(failures))
        return int(bool(failures))
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspection = commands.add_parser("check")
    for name in ("deck", "md", "config"):
        inspection.add_argument(name, type=Path)
    inspection.add_argument("--slide-plan", type=Path)
    inspection.add_argument("--drawn-text", type=Path, action="append", default=[],
                            help="the deck's .drawn-text.json, or a folder searched for it and for .text.json sidecars")
    final = commands.add_parser("finish")
    for name in ("deck", "out"):
        final.add_argument(name, type=Path)
    final.add_argument("--renderer")
    verification = commands.add_parser("verify")
    verification.add_argument("run", type=Path)
    verification.add_argument("packet", type=Path, nargs="?")
    titles = commands.add_parser("titles", help="measure every Slide plan title as the build check will")
    titles.add_argument("storyline", type=Path)
    titles.add_argument("--font", default=TITLE_FONT)
    titles.add_argument("--size", type=float, default=TITLE_POINTS)
    titles.add_argument("--width", type=float, default=TITLE_INCHES, help="title box width in inches")
    titles.add_argument("--lang", help="language code for a fallback face, such as ko")
    comparison = commands.add_parser("diff")
    comparison.add_argument("previous", type=Path)
    comparison.add_argument("current", type=Path)
    comparison.add_argument("--fix-log", type=Path, help="the fix log: check the stalled-slide rules against it")
    comparison.add_argument("--text", action="store_true",
                            help="compare slide text of any two check folders or slide text files, passing or not")
    args = parser.parse_args()
    if args.command == "check":
        plan = args.slide_plan or (args.config / "storyline.md" if (args.config / "storyline.md").is_file() else None)
        raise SystemExit(check(args.deck, args.md, args.config, plan, args.drawn_text))
    if args.command == "titles":
        raise SystemExit(plan_titles(args.storyline, args.font, args.size, args.width, args.lang))
    if args.command == "finish":
        finish(args.deck, args.out, args.renderer)
    elif args.command == "diff":
        raise SystemExit(diff(args.previous, args.current, args.text, args.fix_log))
    else:
        verify(args.run, args.packet)
