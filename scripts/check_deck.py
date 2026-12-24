"""Render and inspect a PowerPoint, writing check.json, slide PNGs and contact sheets.

Exit 1 marks a failed check. Exit 2 marks an incomplete check.
Use --inspection-only for structure without the LibreOffice render.
"""
import argparse
from hashlib import sha256
import io, json, math, os, re, shutil, subprocess, sys, tempfile, unicodedata, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path


def code_pattern(line):
    """A label code matches as a whole token, case-sensitively: "aR" does not hit "ar", "Design A" does not hit "design and"."""
    return re.compile(r"(?<![\w])" + re.escape(line) + r"(?![\w])")


if sys.argv[1:2] == ["--test-codes"]:   # self-test, needs no other packages
    pat = code_pattern("Design A")
    for text, want in [("design and balance", False), ("Design and", False), ("design balance", False), ("Design A is shown", True), ("see Design A.", True), ("Design Alpha", False)]:
        assert bool(pat.search(text)) == want, (text, want)
    assert not code_pattern("aR").search("ordinary words") and code_pattern("aR").search("the aR code")
    print("codes ok"); sys.exit(0)


from pptx import Presentation
from pptx.util import Emu
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
import pymupdf as fitz
from PIL import Image

from deck_content import CropCheck, check_preservation, is_page_number, load_evidence, load_roles, ocr
from look import measure
from stage_records import load_record

EPS = 0.02  # inches


def render(deck, out, soffice):
    """Convert in a fresh folder so a stale PDF can never be mistaken for this render."""
    work = Path(tempfile.mkdtemp(prefix="render_", dir=str(out)))
    prof = Path(tempfile.gettempdir()) / f"lo_profile_{os.getpid()}"
    cmd = [soffice, f"-env:UserInstallation=file://{prof}", "--headless", "--convert-to", "pdf", "--outdir", str(work), str(deck)]
    env = dict(os.environ)
    if sys.platform == "darwin" and "FONTCONFIG_FILE" not in env:
        # the LibreOffice app only sees its own bundled fonts; let it see the system fonts too (Korean and other CJK faces)
        bundled = next((str(Path(d) / "Contents/Resources/fonts/truetype") for d in ("/Applications/LibreOffice.app",) if (Path(d) / "Contents/Resources/fonts/truetype").exists()), "")
        dirs = ["/System/Library/Fonts", "/System/Library/Fonts/Supplemental", "/Library/Fonts", str(Path.home() / "Library/Fonts"), bundled]
        conf = work / "fonts.conf"
        conf.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>' + "".join(f"<dir>{d}</dir>" for d in dirs if d)
                        + f"<cachedir>{work}/fccache</cachedir></fontconfig>")
        env["FONTCONFIG_FILE"] = str(conf)
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300, env=env)
    except Exception as e:
        shutil.rmtree(work, ignore_errors=True)
        return None, f"renderer did not run: {e}"
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    made = work / (deck.stem + ".pdf")
    if r.returncode != 0 or not made.exists():
        shutil.rmtree(work, ignore_errors=True)
        return None, f"renderer failed (exit {r.returncode}): {r.stderr.strip()[:300]}. LibreOffice usually cannot start inside a sandbox; run the check outside it."
    if made.stat().st_mtime < deck.stat().st_mtime - 2:
        shutil.rmtree(work, ignore_errors=True)
        return None, "the PDF is older than the deck: the render is stale"
    pdf = out / (deck.stem + ".pdf")
    shutil.move(str(made), str(pdf)); shutil.rmtree(work, ignore_errors=True)
    return pdf, None


HANGUL = re.compile("[\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]")


# ---- machine paths: a local path (not a URL) in any XML or relationship part, an embedded workbook or the rendered text ----
URL = re.compile(r"\b(?!file:)[A-Za-z][A-Za-z0-9+.\-]*://[^\s\"'<>]+", re.I)   # a URL is exempt as a whole, query string included
LOCAL_PATH = re.compile(r"(?<![\w:/.\-@\\])(?:/Volumes/|/Users/|/home/|/private/|/tmp/|/var/folders/|/mnt/|/opt/|[A-Za-z]:[\\/])[^\s\"'<>]+|(?<![\w\\])\\\\[\w.$\-]+\\[\w.$\- ]+[^\s\"'<>]*|file:///[^\s\"'<>]+")
SCRIPT_EXT = r"(?:R|py|js|sh|mjs|cjs|ts|zsh|bash|ps1|rb|pl)"
SCRIPT_TOKEN = rf"[\w-]+\.{SCRIPT_EXT}\b"
SCRIPT_PATH = re.compile(rf"(?<![\w.\-@])(?:[\w.\-]+[/\\])+{SCRIPT_TOKEN}", re.I)
SCRIPT_CONTEXT = re.compile(
    rf"\b(?:run|execute|invoke|path|script|file|filename|python3?|node|bash|zsh|Rscript)"
    rf"(?:\s+(?:the|named))?\s*[:=]?\s+[\"'`]?({SCRIPT_TOKEN})|[`]({SCRIPT_TOKEN})[`]", re.I,
)
BARE_SCRIPT = re.compile(rf"(?<![\w.\-@]){SCRIPT_TOKEN}", re.I)
CODE_FONT = re.compile(r"monospace|mono|courier|consolas|menlo|monaco", re.I)
PATH_FIELDS = {"Target", "file", "filename", "href", "src", "path"}
BARE_PRODUCT_NAMES = {"node.js", "d3.js"}
SHEET_XML = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
SHEET_COORDINATES = {
    "c": {"r"}, "row": {"r"}, "dimension": {"ref"}, "mergeCell": {"ref"},
    "hyperlink": {"ref"}, "selection": {"activeCell", "sqref"}, "pane": {"topLeftCell"},
    "autoFilter": {"ref"}, "conditionalFormatting": {"sqref"}, "dataValidation": {"sqref"},
}
FILE_URI = re.compile(r"\bfile:/{1,3}[^\s\"'<>]*", re.I)   # file: URIs in any form   # a relative script name in visible text
ROLES_PART = "customXml/researchDeckRoles.xml"
BUILD_MARKER = "Research deck with embedded roles"
INTERNAL_REFERENCE = re.compile(r"\b(?:internal|project|skill) (?:rule|decision)\s+(?:[A-Z]?\d+[a-z]?)\b", re.I)


def local_paths(text):
    text = URL.sub(" ", str(text))
    return [m.group(0) for m in LOCAL_PATH.finditer(text)] + [m.group(0) for m in FILE_URI.finditer(text)]


def disclosure_hits(text, patterns, code_context=False):
    yield from (("local path", match) for match in local_paths(text))
    content = URL.sub(" ", text)
    scripts = set(SCRIPT_PATH.findall(content))
    contextual = {match[0] or match[1] for match in SCRIPT_CONTEXT.findall(content)}
    if code_context:
        contextual.update(BARE_SCRIPT.findall(content))
    scripts.update(match for match in contextual if match.casefold() not in BARE_PRODUCT_NAMES)
    yield from (("script name", match) for match in sorted(scripts))
    for pattern in [INTERNAL_REFERENCE, *patterns]:
        yield from (("internal label", match.group()) for match in pattern.finditer(text))


def embedded_roles(zf):
    core = ET.fromstring(zf.read("docProps/core.xml")) if "docProps/core.xml" in zf.namelist() else None
    marked = core is not None and core.findtext("{http://purl.org/dc/elements/1.1/}subject") == BUILD_MARKER
    if ROLES_PART not in zf.namelist():
        marked = marked or any(
            re.search(rb' name="Research Deck (?:Text|Picture|Chart|Table) \d+"', zf.read(part))
            for part in zf.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", part)
        )
        return None, marked
    try:
        rels = ET.fromstring(zf.read("_rels/.rels"))
        if not any(rel.get("Target", "").lstrip("/") == ROLES_PART for rel in rels):
            return None, True
        part = ET.fromstring(zf.read(ROLES_PART))
        if part.tag == "researchDeckRoles":
            record = json.loads(part.text or "null")
            return (record if isinstance(record, dict) else None), True
    except (ET.ParseError, KeyError, ValueError):
        pass
    return None, True


def part_texts(name, data):
    """Every string an XML or .rels part carries: attribute values, text nodes, and paragraphs reassembled from their runs."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return [(name, data.decode("utf-8", "replace"), False)]
    out = []; in_para = set()
    for el in root.iter():   # runs inside a paragraph are read only through the joined paragraph, so a URL split over runs is judged whole
        if el.tag.rsplit("}", 1)[-1] in ("p", "si"):
            in_para |= {id(t) for t in el.iter() if t.tag.rsplit("}", 1)[-1] == "t"}
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        coordinates = SHEET_COORDINATES.get(tag, set()) if el.tag.startswith(SHEET_XML) else set()
        out += [(name, v, key.rsplit("}", 1)[-1] in PATH_FIELDS)
                for key, v in el.attrib.items() if key not in coordinates and v and v.strip()]
        if el.text and el.text.strip() and id(el) not in in_para: out.append((name, el.text, False))
        if tag in ("p", "si"):   # a path split over several runs is one string
            joined = "".join(t.text or "" for t in el.iter() if t.tag.rsplit("}", 1)[-1] == "t")
            if joined.strip():
                out.append((name, joined, False))
            for run in el:
                if run.tag.rsplit("}", 1)[-1] not in ("r", "fld"):
                    continue
                if any(CODE_FONT.search(font.get("typeface", "")) for font in run.iter()):
                    words = "".join(t.text or "" for t in run.iter() if t.tag.rsplit("}", 1)[-1] == "t")
                    if words:
                        out.append((name, words, True))
    return out


def scan_zip(zf, prefix, texts):
    for part in zf.namelist():
        low = part.lower()
        if low.endswith((".xml", ".rels")):
            texts += part_texts(prefix + part, zf.read(part))
        elif low.endswith((".xlsx", ".xlsm", ".docx", ".pptx")):   # embedded workbooks (chart data) and documents
            try:
                with zipfile.ZipFile(io.BytesIO(zf.read(part))) as inner: scan_zip(inner, prefix + part + "!", texts)
            except zipfile.BadZipFile:
                texts.append((prefix + part, "/Volumes/(embedded file is not a readable package)", False))


# ---- geometry with group transforms ----
EMU = 914400.0


def _xfrm(g):
    xs = g._element.xpath("./p:grpSpPr/a:xfrm")
    if not xs: return None
    x = xs[0]
    def pt(tag):
        e = x.find("{http://schemas.openxmlformats.org/drawingml/2006/main}" + tag)
        return None if e is None else (float(e.get("x", e.get("cx", 0))), float(e.get("y", e.get("cy", 0))))
    return dict(off=pt("off"), ext=pt("ext"), choff=pt("chOff"), chext=pt("chExt"), rot=float(x.get("rot", 0)) / 60000.0, flipH=x.get("flipH") in ("1", "true"), flipV=x.get("flipV") in ("1", "true"))


def _rot(pt, c, deg):
    if not deg: return pt
    a = math.radians(deg); dx, dy = pt[0] - c[0], pt[1] - c[1]
    return (c[0] + dx * math.cos(a) - dy * math.sin(a), c[1] + dx * math.sin(a) + dy * math.cos(a))


def transformed_corners(sp, ancestors):
    """The shape's corners after group transforms and rotation, in EMU."""
    if sp.left is None: return None
    x, y, w, h = float(sp.left), float(sp.top), float(sp.width), float(sp.height)
    pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    rot = getattr(sp, "rotation", 0) or 0
    if rot: c = (x + w / 2, y + h / 2); pts = [_rot(p, c, rot) for p in pts]
    for g in reversed(ancestors):
        t = _xfrm(g)
        if not t or not t["off"] or not t["ext"] or not t["choff"] or not t["chext"]: continue
        sx = t["ext"][0] / t["chext"][0] if t["chext"][0] else 1.0
        sy = t["ext"][1] / t["chext"][1] if t["chext"][1] else 1.0
        pts = [(t["off"][0] + (px - t["choff"][0]) * sx, t["off"][1] + (py - t["choff"][1]) * sy) for px, py in pts]
        cx, cy = t["off"][0] + t["ext"][0] / 2, t["off"][1] + t["ext"][1] / 2
        if t["flipH"]: pts = [(2 * cx - px, py) for px, py in pts]   # a flipped group mirrors its children about its centre
        if t["flipV"]: pts = [(px, 2 * cy - py) for px, py in pts]
        if t["rot"]: pts = [_rot(p, (cx, cy), t["rot"]) for p in pts]
    return pts


def abs_box(sp, ancestors):
    pts = transformed_corners(sp, ancestors)
    if pts is None:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs) / EMU, min(ys) / EMU, (max(xs) - min(xs)) / EMU, (max(ys) - min(ys)) / EMU)


HANGUL = re.compile("[\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]")


def walk(shapes, ancestors=()):
    """Every shape with its enclosing groups, descending into groups."""
    for sp in shapes:
        yield sp, list(ancestors)
        if sp.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from walk(sp.shapes, [*ancestors, sp])


def frame_text(shape):
    parts = []
    if shape.has_text_frame:
        parts.append(shape.text_frame.text)
    if getattr(shape, "has_table", False) and shape.has_table:
        for row in shape.table.rows:
            for c in row.cells:
                parts.append(c.text)
    if getattr(shape, "has_chart", False) and shape.has_chart:
        parts += chart_strings(shape.chart)
    return "\n".join(p for p in parts if p)


def chart_strings(chart):
    """The strings a chart displays: its title, axis titles, category labels, and series names only when a legend shows them."""
    out = []
    def add(f):
        try:
            v = f()
            if v: out.extend(v if isinstance(v, list) else [v])
        except Exception:
            pass
    add(lambda: chart.chart_title.text_frame.text if chart.has_title else None)
    for ax in ("category_axis", "value_axis"):
        add(lambda ax=ax: getattr(chart, ax).axis_title.text_frame.text if getattr(chart, ax).has_title else None)
    add(lambda: [str(c) for plot in chart.plots for c in plot.categories] if chart.category_axis.visible else None)
    pie = any(k in str(chart.chart_type) for k in ("PIE", "DOUGHNUT"))   # a pie's legend lists the categories; other charts list series names
    if pie: add(lambda: [str(c) for plot in chart.plots for c in plot.categories] if chart.has_legend else None)
    else: add(lambda: [se.name for plot in chart.plots for se in plot.series if se.name] if chart.has_legend else None)
    return [t for t in out if t]


def norm(t):
    return re.sub(r"[\s\u00a0\u200b]+", "", unicodedata.normalize("NFKC", str(t))).replace("\u2011", "-")


def hangul_of(t):
    return "".join(HANGUL.findall(unicodedata.normalize("NFKC", str(t))))   # composed form on both sides


def elements_with_hangul(shape, box=None):
    """Each text element on its own with the region it must appear in: a frame in its box, a table cell in its column band,
    a chart label in the chart's box. Yields (kind, text, region)."""
    if shape.has_text_frame and HANGUL.search(shape.text_frame.text):
        yield "frame", shape.text_frame.text, box
    if getattr(shape, "has_table", False) and shape.has_table:
        cols = [c.width for c in shape.table.columns]; tot = float(sum(cols)) or 1.0
        edges = [0.0]
        for c in cols: edges.append(edges[-1] + c / tot)
        for row in shape.table.rows:
            for j, c in enumerate(row.cells):
                if HANGUL.search(c.text):
                    reg = (box[0] + edges[j] * box[2], box[1], (edges[j + 1] - edges[j]) * box[2], box[3]) if box else None
                    yield "cell", c.text, reg
    if getattr(shape, "has_chart", False) and shape.has_chart:
        for t in chart_strings(shape.chart):
            if HANGUL.search(t): yield "chart", t, box


def region_text(page, box, scale, pad=0.08):
    from pymupdf import Rect
    x, y, w, h = box
    r = Rect((x - pad) * scale, (y - pad) * scale, (x + w + pad) * scale, (y + h + pad) * scale)
    return "".join(wd[4] for wd in page.get_text("words", clip=r))


def lost_korean(hangul_els, page, scale, ptxt):
    """Korean elements whose Hangul is not in the element's own region of the page (a label shown elsewhere does not count)."""
    lost = []
    for kind_, t, region in hangul_els:
        h = hangul_of(t)
        where = hangul_of(region_text(page, region, scale)) if region else hangul_of(ptxt)
        if h and h not in where: lost.append(t.replace("\n", " ")[:40])
    return lost


def missing_lines(frames, page, scale):
    """Every source line of every text frame (one character or more) must be in the frame's own region of the render."""
    cut = []
    for box, paras in frames:
        if not box: continue
        got = norm(region_text(page, box, scale))
        cut += [pa for pa in paras if norm(pa) and norm(pa) not in got]
    return cut


def slide_images(page, out, number):
    path = out / f"s{number:02d}.png"
    page.get_pixmap(dpi=110).save(str(path))
    return path


def contact_sheets(pngs, out):
    per, cols = 12, 3
    for offset in range(0, len(pngs), per):
        batch = pngs[offset:offset + per]
        with Image.open(batch[0]) as image:
            thumb_width = 640
            thumb_height = round(image.height * thumb_width / image.width)
        rows = math.ceil(len(batch) / cols)
        sheet = Image.new("RGB", (cols * (thumb_width + 10) + 10, rows * (thumb_height + 10) + 10), "#888888")
        for i, path in enumerate(batch):
            with Image.open(path) as image:
                sheet.paste(image.resize((thumb_width, thumb_height)), (10 + i % cols * (thumb_width + 10),
                                                                       10 + i // cols * (thumb_height + 10)))
        sheet.save(out / f"sheet{offset // per + 1}.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deck", type=Path)
    parser.add_argument("out", nargs="?", type=Path)
    parser.add_argument("--codes", type=Path)
    parser.add_argument("--roles", type=Path, help="kit sidecar file or folder to search by record ID")
    parser.add_argument("--outline", type=Path, help="the outline JSON content contract")
    parser.add_argument("--evidence", type=Path, help="reviewer's visible-item observations for this deck and outline")
    parser.add_argument("--sources", type=Path, help="private directory containing the original source PDFs")
    parser.add_argument("--look", choices=["auto", "block", "report"], default="auto",
                        help="house-style findings: auto blocks a deck made with the kit and only reports any other deck")
    parser.add_argument("--inspection-only", action="store_true")
    args = parser.parse_args()
    if args.evidence and not args.outline:
        parser.error("--evidence requires --outline")
    deck = args.deck.resolve()
    requested = (args.out or deck.parent / "render").absolute()
    requested.parent.mkdir(parents=True, exist_ok=True)
    if args.out and not requested.exists():
        try:
            requested.mkdir()
            out = requested
        except FileExistsError:
            out = Path(tempfile.mkdtemp(prefix=f"{requested.name}.", dir=requested.parent))
    else:
        out = Path(tempfile.mkdtemp(prefix=f"{requested.name}.", dir=requested.parent))

    failures, errors, flags = [], [], []
    with zipfile.ZipFile(deck) as package:
        roles, requires_record = embedded_roles(package)
        texts = []
        scan_zip(package, "", texts)
    records, origin = {}, "missing"
    try:
        records, origin, issue = load_roles(roles, deck, args.roles, requires_record)
        if issue:
            errors.append(issue)
    except (OSError, ValueError, KeyError, AttributeError) as exc:
        errors.append(f"Crop record could not be read: {exc}")
    outline, evidence = None, {}
    try:
        if args.outline:
            outline = load_record(args.outline, "outline")
        if args.evidence:
            evidence = load_evidence(args.evidence, deck, args.outline)
    except (OSError, ValueError) as exc:
        errors.append(f"Content contract could not be read: {exc}")

    codes = args.codes or deck.parent / "deck_codes.txt"
    patterns = []
    if codes.is_file():
        with codes.open(encoding="utf-8") as handle:
            patterns = [code_pattern(value) for line in handle if (value := line.strip()) and not value.startswith("#")]
    elif args.codes:
        errors.append(f"the codes file {codes} does not exist")
    seen = set()

    def scan_disclosure(part, value, code_context=False, original=False):
        for kind, match in disclosure_hits(value, [] if original else patterns, code_context):
            key = part, kind, match
            if key in seen:
                continue
            seen.add(key)
            if kind == "script name":
                flags.append(dict(gate="script-name", target=match, message=f"Possible script name in {part}: {match}"))
            else:
                failures.append(f"{kind} in {part}: {match[:100]}")

    for part, value, context in texts:
        scan_disclosure(part, value, context)
    prs = Presentation(str(deck))
    sw, sh = Emu(prs.slide_width).inches, Emu(prs.slide_height).inches
    crops = CropCheck(args.sources)
    outlines = {slide["id"]: slide for slide in outline["slides"]} if outline else {}
    slides, public_slides, image_exceptions, look_slides = [], [], [], []
    shape_ids = {}
    for sid, record in records.items():
        for item in [*record.get("text", []), *record.get("visuals", []), *record.get("exhibits", [])]:
            if item.get("shape"):
                shape_ids.setdefault(item["shape"], set()).add(sid)
    seen_exhibits = set()
    image_text = {}

    for n, slide in enumerate(prs.slides, 1):
        objects = list(walk(slide.shapes))
        sid = slide.name or f"slide-{n}"
        if sid not in records and origin == "sidecar":
            matches = set().union(*(ids for shape, _ in objects if len(ids := shape_ids.get(shape.name, set())) == 1))   # names shared by every slide, such as Headline, say nothing
            if len(matches) == 1:
                sid = matches.pop()
        frames, hangul, picture_shapes, visible, outside = [], [], [], [], []
        placed = dict(id=sid, form=records.get(sid, {}).get("form"), pictures=[], charts=[], numbers=[])
        exhibits = {item["shape"]: item for item in records.get(sid, {}).get("exhibits", [])}
        for shape, ancestors in objects:
            kind = shape.shape_type
            if kind == MSO_SHAPE_TYPE.GROUP:
                continue
            box = abs_box(shape, ancestors)
            if shape.has_table and box:
                box = (*box[:3], max(box[3], sum(row.height for row in shape.table.rows) / EMU))
            text = frame_text(shape)
            if box and shape.has_chart:
                placed["charts"].append(box)
            if box and shape.is_placeholder and text.strip() and shape.placeholder_format.type in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE):
                placed["headline"] = box
                placed["made_with_kit"] = roles is not None or requires_record
            if box and is_page_number(shape):
                placed["numbers"].append(box)
            if not is_page_number(shape):
                if shape.has_text_frame and text:
                    frames.append((box, [paragraph.text for paragraph in shape.text_frame.paragraphs]))
                if shape.has_table:
                    visible += [cell.text for row in shape.table.rows for cell in row.cells if not cell.is_spanned]
                elif shape.has_chart:
                    visible += chart_strings(shape.chart)
                elif text:
                    visible.append(text)
            if box and (kind == MSO_SHAPE_TYPE.PICTURE or shape.has_table or shape.has_chart or text):
                x, y, w, h = box
                if x < -EPS or y < -EPS or x + w > sw + EPS or y + h > sh + EPS:
                    outside.append(shape.name)
                    failures.append(f"slide {n}, {shape.name}: object outside the slide")
            hangul.extend(elements_with_hangul(shape, box))
            if kind != MSO_SHAPE_TYPE.PICTURE:
                continue
            picture_shapes.append(shape)
            points = transformed_corners(shape, ancestors)
            dims = (math.dist(points[0], points[1]) / EMU, math.dist(points[0], points[3]) / EMU) if points else None
            exhibit = exhibits.get(shape.name)
            if box:
                placed["pictures"].append((shape.name, box, exhibit))
            if exhibit:
                key = sid, shape.name
                if key in seen_exhibits:
                    crops.failures.append(f"{sid}, {shape.name}: duplicate declared picture name")
                seen_exhibits.add(key)
            crops.picture(sid, shape, dims, exhibit)
            blob = shape.image.blob
            image_hash = sha256(blob).digest()
            if image_hash not in image_text:
                image_text[image_hash] = ocr(blob)
            if image_text[image_hash] is None:
                image_exceptions.append(dict(slide_id=sid, exhibit=shape.name))
            else:
                scan_disclosure(f"{sid}, {shape.name} image", image_text[image_hash],
                                original=bool(exhibit and exhibit.get("original")))
        if sid in outlines:
            crops.outline(outlines[sid], picture_shapes)
        notes_frame = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
        slides.append(dict(id=sid, frames=frames, hangul=hangul, text=visible,
                           notes=notes_frame.text if notes_frame is not None else ""))
        look_slides.append(placed)
        public_slides.append(dict(id=sid, slide=n, outside=outside))
    for sid, record in records.items():
        for item in record.get("exhibits", []):
            if (sid, item["shape"]) not in seen_exhibits:
                crops.failures.append(f"{sid}, {item['shape']}: the recorded picture is missing")

    pages, rendered, look, look_notes = None, {}, None, []
    if not args.inspection_only:
        pdf, err = render(deck, out, os.environ.get("DECK_SOFFICE", "soffice"))
        if err:
            errors.append(err)
        else:
            with fitz.open(pdf) as doc:
                pages = len(doc)
                if pages != len(slides):
                    failures.append(f"page count {pages} differs from slide count {len(slides)}")
                pngs = []
                for i, page in enumerate(doc, 1):
                    text = page.get_text()
                    scan_disclosure(f"slide {i} render", text)
                    if i <= len(slides):
                        saved = slides[i - 1]
                        rendered[saved["id"]] = text
                        scale = page.rect.width / sw
                        bad = {span["font"] for block in page.get_text("dict")["blocks"] for line in block.get("lines", [])
                               for span in line["spans"] if HANGUL.search(span["text"])
                               and re.search(r"Carlito|Calibri|Liberation|DejaVu|Libertine|FrankRuhl", span["font"])}
                        if bad:
                            failures.append(f"slide {i}: Hangul drawn with a face that has no Hangul glyphs ({', '.join(sorted(bad))})")
                        lost = lost_korean(saved["hangul"], page, scale, text)
                        if lost:
                            failures.append(f"slide {i}: Korean text missing from the render (e.g. {lost[0]})")
                        cut = missing_lines(saved["frames"], page, scale)
                        if cut:
                            failures.append(f"slide {i}: {len(cut)} source text line(s) missing from the render (e.g. {cut[0][:40]})")
                    pngs.append(slide_images(page, out, i))
                contact_sheets(pngs, out)
                if pages == len(slides):
                    look, faults, look_notes = measure(doc, look_slides, sw, args.sources)
                    if args.look == "block" or (args.look == "auto" and (roles is not None or requires_record)):
                        failures.extend(faults)
                    else:
                        look_notes = faults + look_notes
    findings = []
    if outline:
        findings, lost, pending = check_preservation(outline, slides, evidence, rendered)
        failures.extend(lost)
        errors.extend(pending)
    failures.extend(crops.failures)
    errors.extend(crops.pending)
    inspection_passed = not (failures or errors or flags)
    result = dict(
        deck=deck.name, slides=len(slides), pages=pages, per_slide=public_slides,
        gates=dict(
            crop_fidelity="partial" if crops.pending else "failed" if crops.failures else
                          "ran" if records or outlines else "geometry only",
            role_record=origin,
            internal_labels="ran" if codes.is_file() else "partial" if args.codes else "not configured",
            content_preservation="ran" if outline else "not assessed",
            look="ran" if look else "not assessed",
            render="skipped" if args.inspection_only else "ran" if pages == len(slides) else "incomplete",
        ),
        source_assessments=crops.assessments, image_encodings=crops.encodings,
        disclosure_exceptions=[dict(exhibits=image_exceptions)] if image_exceptions else [],
        look=look, look_notes=look_notes, content_items=findings, flags=flags, failures=failures, errors=errors,
        inspection_passed=inspection_passed, passed=inspection_passed and not args.inspection_only,
        status="failed" if failures else "incomplete" if errors or flags else "inspected" if args.inspection_only else "passed",
    )
    (out / "check.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"slides {len(slides)}, pages {pages}, outline items {len(findings)}, failures {len(failures)}")
    for note in look_notes:
        print("LOOK:", note)
    paces = [slide.get("pace") for slide in outline["slides"]] if outline else []
    if "study" in paces:
        runs = "".join("s" if pace == "study" else "-" for pace in paces).split("-")
        print(f"LOOK: longest run of dense slides: {max(map(len, runs))} of {len(paces)}")
    if look:
        widest = sorted((s for s in look["slides"] if s["form"] not in {"cover", "titleWithPage1", "section", "closing"}), key=lambda s: -s["open_area"])[:3]
        print("LOOK: most open space (look, then decide):", "; ".join(f"slide {s['slide']} {s['open_area']:.0%} {s['open_where']}" for s in widest))
    for flag in flags:
        print(f"FLAG: {flag['message']}")
    for failure in failures:
        print("FAIL:", failure)
    for error in errors:
        print("ERROR:", error)
    print("check.json:", out / "check.json")
    return 1 if failures else 2 if errors or flags else 0


if __name__ == "__main__":
    sys.exit(main())
