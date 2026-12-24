"""Run check and kit fixtures with scripts/deck.sh test-check."""
import importlib.util, io, json, os, shutil, subprocess, sys, tempfile, zipfile
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt
from PIL import Image
import pymupdf

HERE = Path(__file__).resolve().parent
CHECK = HERE / "check_deck.py"
DECK_SH = HERE / "deck.sh"
MAC_VOLUME = "/" + "Volumes"
MAC_USERS = "/" + "Users"
TMP = Path(tempfile.mkdtemp(prefix="test_check_"))
spec = importlib.util.spec_from_file_location("check_deck", CHECK); cd = importlib.util.module_from_spec(spec); spec.loader.exec_module(cd)


def deck(name):
    p = Presentation(); p.slide_width, p.slide_height = Inches(13.333), Inches(7.5)
    return p, p.slides.add_slide(p.slide_layouts[6]), TMP / name


def text(slide, s, x=1, y=1, w=6, h=1):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tb.text_frame.text = s; return tb


def inspect(path, *extra, render=False, env=None):
    dest = TMP / "out"
    cmd = [str(DECK_SH), "check", str(path), str(dest), *extra]
    if not render:
        cmd.append("--inspection-only")
    run = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env)
    details = run.stdout + run.stderr
    receipt = next((line.removeprefix("check.json: ") for line in run.stdout.splitlines()
                    if line.startswith("check.json: ")), None)
    result = json.loads(Path(receipt).read_text()) if receipt else {}
    return run.returncode, details, result


def run(path, *extra, render=False):
    rc, out, result = inspect(path, *extra, render=render)
    if not result:
        raise RuntimeError(out)
    return rc, out



results = []
def case(label, ok, detail=""):
    results.append(bool(ok)); print(("PASS  " if ok else "FAIL  ") + label + (f"  ({detail})" if detail and not ok else ""))


# 1. a visible local path fails; a URL that contains /home/ passes; a hyperlink URL passes
p, s, f = deck("path.pptx"); text(s, f"Data are in {MAC_VOLUME}/ExampleDisk/project/figure.png"); p.save(f)
rc, out = run(f); case("visible /Volumes path fails", rc == 1 and "local path" in out, out)
for bad in [f"{MAC_USERS}/someone/x.R", "/home/someone/x.R", "C:\\Users\\someone\\x.R", "see /private/tmp/x"]:
    p, s, f = deck("p2.pptx"); text(s, bad); p.save(f); rc, out = run(f); case(f"local path fails: {bad}", rc == 1, out)
p, s, f = deck("url.pptx"); tb = text(s, "Read https://example.org/home/help for the notes")
r = tb.text_frame.paragraphs[0].runs[0]; r.hyperlink.address = "https://example.org/home/help"; p.save(f)
rc, out = run(f); case("URL containing /home/ passes", rc == 0, out)

# 2. a path only inside an embedded workbook fails
p, s, f = deck("wb.pptx"); cdat = CategoryChartData(); cdat.categories = ["a", "b"]; cdat.add_series("s", (1, 2))
s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(1), Inches(5), Inches(3), cdat); p.save(f)
with zipfile.ZipFile(f) as zf: emb = [n for n in zf.namelist() if n.endswith(".xlsx")][0]; wbdata = zf.read(emb)
inner = zipfile.ZipFile(io.BytesIO(wbdata)); buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z2:
    for n in inner.namelist():
        d = inner.read(n)
        if n == "xl/sharedStrings.xml": d = d.replace(b"<t>a</t>", f"<t>{MAC_VOLUME}/example/secret.csv</t>".encode())
        z2.writestr(n, d)
g = TMP / "wb2.pptx"
with zipfile.ZipFile(f) as zin, zipfile.ZipFile(g, "w") as zout:
    for n in zin.namelist(): zout.writestr(n, buf.getvalue() if n == emb else zin.read(n))
rc, out = run(g); case("local path inside an embedded workbook fails", rc == 1 and "embeddings" in out, out)
rc, out = run(f); case("same chart without the path passes", rc == 0, out)

# 3. a missing codes file fails clearly
p, s, f = deck("codes.pptx"); text(s, "Design A shown"); p.save(f)
rc, out = run(f, "--codes", str(TMP / "nope.txt")); case("missing --codes file stops the inspection", rc == 2 and "does not exist" in out, out)
(TMP / "codes.txt").write_text("Design A\n"); rc, out = run(f, "--codes", str(TMP / "codes.txt")); case("a listed code in text fails", rc == 1 and "internal label" in out, out)
p, s, f = deck("codes2.pptx"); text(s, "the design and design balance"); p.save(f)
rc, out = run(f, "--codes", str(TMP / "codes.txt")); case("code does not match inside ordinary phrases", rc == 0, out)

# 4. group transforms: an off-slide grouped shape fails; a translated group that lands on the slide passes
p, s, f = deck("grp_off.pptx"); grp = s.shapes.add_group_shape(); grp.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1)).text_frame.text = "inside in local coordinates"
grp.left = Inches(14); p.save(f); rc, out = run(f); case("off-slide grouped shape is flagged", rc == 1 and "outside" in out, out)
p, s, f = deck("grp_ok.pptx"); grp = s.shapes.add_group_shape(); grp.shapes.add_textbox(Inches(20), Inches(1), Inches(3), Inches(1)).text_frame.text = "outside in local coordinates"
grp.left = Inches(2); p.save(f); rc, out = run(f); case("translated group that lands on the slide passes", rc == 0, out)

# 5. chart labels count as Korean elements
p, s, f = deck("kr.pptx"); cdat = CategoryChartData(); cdat.categories = ["보행 속도", "b"]; cdat.add_series("재활", (1, 2))
sh = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(1), Inches(5), Inches(3), cdat); sh.chart.has_legend = True; p.save(f)
els = list(cd.elements_with_hangul(sh)); case("chart labels are Korean elements", [k for k, _, in [(e[0], e[1]) for e in els]].count("chart") == 2, str(els))
class FakePage:   # a page whose text layer lost the chart label
    def get_text(self, kind="text", clip=None): return [] if kind == "words" else "재활"
lost = cd.lost_korean([("chart", "보행 속도", None), ("chart", "재활", None)], FakePage(), 72.0, "재활")
case("a Korean label missing from the page is reported", lost == ["보행 속도"], str(lost))

# 6b. paths and codes that the first version missed
p, s, f = deck("split.pptx"); tb = s.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(1)); para = tb.text_frame.paragraphs[0]
for piece in ["/Vol", "umes/ExampleDisk/pro", "ject/figure.png"]: para.add_run().text = piece
p.save(f); rc, out = run(f); case("a path split over runs fails", rc == 1 and f"{MAC_VOLUME}/ExampleDisk" in out, out)
for bad in ["\\\\fileserver\\share\\notes.docx", "D:/data/x.csv"]:
    p, s, f = deck("unc.pptx"); text(s, bad); p.save(f); rc, out = run(f); case(f"UNC or drive path fails: {bad}", rc == 1, out)
p, s, f = deck("urlq.pptx"); text(s, f"Open https://example.org/x?next=/home/a and https://example.org{MAC_USERS}/x/y"); p.save(f)
rc, out = run(f); case("a URL with a path in its query string passes", rc == 0, out)
for name in ["make_figures.R", "run.py", "build.js", "setup.sh"]:
    p, s, f = deck("script.pptx"); text(s, f"Run {name} first"); p.save(f); rc, out, report = inspect(f)
    case(f"relative script name is a disclosure flag: {name}", rc == 2 and not report["failures"] and "Possible script name" in out, out)
p, s, f = deck("wbcode.pptx"); cdat = CategoryChartData(); cdat.categories = ["Cohort ZQX7", "b"]; cdat.add_series("s", (1, 2))
s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(1), Inches(5), Inches(3), cdat); p.save(f)
(TMP / "c2.txt").write_text("ZQX7\n"); rc, out = run(f, "--codes", str(TMP / "c2.txt")); case("an internal code in an embedded workbook is found", rc == 1 and "internal label" in out, out)

# 6c. relative script paths with a directory, file: URIs in any form, a safe URL split over runs
for bad in ["Run scripts/build.js first", "see figures/make.R", "tools/run.sh now"]:
    p, s, f = deck("sp.pptx"); text(s, bad); p.save(f); rc, out, report = inspect(f)
    case(f"script path with a directory is flagged: {bad}", rc == 2 and not report["failures"] and "Possible script name" in out, out)
for bad in ["file://server/share/notes.pdf", "FILE:///etc/hosts", "File:/tmp/x"]:
    p, s, f = deck("fu.pptx"); text(s, "Open " + bad); p.save(f); rc, out = run(f); case(f"file: URI in visible text fails: {bad}", rc == 1, out)
p, s, f = deck("fu2.pptx"); tb = text(s, "link"); tb.text_frame.paragraphs[0].runs[0].hyperlink.address = "file://server/share/notes.pdf"; p.save(f)
rc, out = run(f); case("file: URI in a relationship target fails", rc == 1 and "file:" in out.lower(), out)
p, s, f = deck("urlsplit.pptx"); tb = s.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(1)); para = tb.text_frame.paragraphs[0]
for piece in ["Read https://example.org", "/home/help and", f" https://example.org{MAC_USERS}/x/notes"]: para.add_run().text = piece
p.save(f); rc, out = run(f); case("a safe URL split over runs passes", rc == 0, out)

# 4b. a flipped group mirrors its children about its centre
p, s, f = deck("flip.pptx"); grp = s.shapes.add_group_shape()
ca = grp.shapes.add_textbox(Inches(1), Inches(1), Inches(1), Inches(1)); grp.shapes.add_textbox(Inches(11), Inches(1), Inches(1), Inches(1))
x0 = cd.abs_box(ca, [grp])[0]
grp._element.xpath("./p:grpSpPr/a:xfrm")[0].set("flipH", "1"); x1 = cd.abs_box(ca, [grp])[0]
case("a flipped group moves its left child to the right", abs(x0 - 1.0) < 0.01 and abs(x1 - 11.0) < 0.01, f"{x0:.2f} -> {x1:.2f}")

# 5a. a pie chart's legend shows the categories, not the series name
p, s, f = deck("pie.pptx"); cdat = CategoryChartData(); cdat.categories = ["보행 회복", "그 외"]; cdat.add_series("시리즈", (60, 40))
sh = s.shapes.add_chart(XL_CHART_TYPE.PIE, Inches(1), Inches(1), Inches(5), Inches(3), cdat); sh.chart.has_legend = True
labs = [e[1] for e in cd.elements_with_hangul(sh, (1, 1, 5, 3))]
case("a pie legend lists the categories and not the series name", labs == ["보행 회복", "그 외"], str(labs))
# 5c. lines of one or two characters are checked too
class EmptyPage:
    def get_text(self, kind="text", clip=None): return []
miss = cd.missing_lines([((1, 1, 2, 1), ["10", "ab"])], EmptyPage(), 72.0)
case("one- and two-character lines are checked", "10" in miss and "ab" in miss, str(miss))

# 5b. Korean: NFC/NFD, repeated labels, axis titles, hidden series names
import unicodedata
ko = "보행 속도"; nfd = unicodedata.normalize("NFD", ko)
class WordsPage:
    def __init__(self, words): self.words = words
    def get_text(self, kind="text", clip=None):
        if kind == "words": return [(0, 0, 1, 1, w) for w in self.words]
        return "".join(self.words)
case("decomposed Hangul matches composed Hangul", cd.lost_korean([("frame", ko, (0, 0, 1, 1))], WordsPage([nfd]), 72.0, nfd) == [], "")
p, s, f = deck("kr2.pptx"); cdat = CategoryChartData(); cdat.categories = ["a", "b"]; cdat.add_series("재활군", (1, 2))
sh = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(1), Inches(5), Inches(3), cdat)
sh.chart.has_legend = False; sh.chart.value_axis.has_title = True; sh.chart.value_axis.axis_title.text_frame.text = "보행 속도"
labs = [e[1] for e in cd.elements_with_hangul(sh, (1, 1, 5, 3))]
case("a Korean axis title counts and a hidden series name does not", labs == ["보행 속도"], str(labs))
sh.chart.has_legend = True; labs = [e[1] for e in cd.elements_with_hangul(sh, (1, 1, 5, 3))]
case("a series name counts when the legend shows it", "재활군" in labs, str(labs))
class RegionPage:   # the label exists only at the right of the page; the element's own region is on the left
    def get_text(self, kind="text", clip=None):
        if kind == "text": return "통상 치료"
        return [(0, 0, 1, 1, "통상 치료")] if clip is not None and clip.x0 > 400 else []
case("a label shown elsewhere does not satisfy an element", cd.lost_korean([("cell", "통상 치료", (1.0, 1.0, 2.0, 1.0))], RegionPage(), 72.0, "통상 치료") == ["통상 치료"], "")

# 7. render cases (LibreOffice): Korean chart label renders; a text box that overflows loses its last lines
soffice = os.environ.get("DECK_SOFFICE") or shutil.which("soffice") or next((x for x in ["/Applications/LibreOffice.app/Contents/MacOS/soffice"] if Path(x).exists()), None)
if soffice:
    os.environ["DECK_SOFFICE"] = soffice
    p, s, f = deck("render_kr.pptx"); tb = text(s, "고관절 골절 후 보행 회복"); tb.text_frame.paragraphs[0].runs[0].font.name = "Apple SD Gothic Neo" if sys.platform == "darwin" else "Noto Sans CJK KR"
    p.save(f); rc, out = run(f, render=True); case("Korean text that renders passes", rc == 0, out)
    p, s, f = deck("render_cut.pptx"); tb = text(s, " ".join(f"word{i}" for i in range(400)), w=2, h=0.5); tb.text_frame.word_wrap = True; p.save(f)
    rc, out = run(f, render=True); case("a text frame whose lines fall outside the box is flagged", rc == 1 and ("missing from the render" in out or "outside" in out), out)
    p, s, f = deck("render_mid.pptx"); tb = text(s, "First paragraph is present here.", w=5, h=1.2); tb.text_frame.add_paragraph().text = "Second paragraph also shows."
    tb.text_frame.add_paragraph().text = "Third paragraph ends it."; p.save(f)
    rc, out = run(f, render=True); case("a frame whose every line renders passes", rc == 0, out)
    p, s, f = deck("hidden-slide.pptx")
    text(s, "Visible slide")
    hidden = p.slides.add_slide(p.slide_layouts[6])
    hidden._element.set("show", "0")
    text(hidden, "Hidden slide")
    p.save(f)
    rc, out = run(f, render=True)
    case("the render cannot pass with a missing page", rc == 1 and "page count 1 differs from slide count 2" in out, out)
else:
    print("SKIP  render cases (no LibreOffice)")

Image.new("RGB", (900, 600), "white").save(TMP / "fixture.png", dpi=(300, 300))
with pymupdf.open() as pdf:
    page = pdf.new_page(width=420, height=140)
    page.draw_rect(pymupdf.Rect(12, 15, 45, 130), fill=(0, 0, 0))
    page.draw_rect(pymupdf.Rect(60, 60, 200, 95), fill=(0, 0, 0))
    page.draw_circle(pymupdf.Point(322, 70), 54, fill=(0, 0, 0))
    pdf.save(TMP / "crop-reference.pdf")
    for image, start in [("source-matched.png", 0), ("source-other.png", 210)]:
        page.get_pixmap(matrix=pymupdf.Matrix(3, 3), clip=pymupdf.Rect(start, 0, start + 210, 140)).save(TMP / image)
built = subprocess.run([str(DECK_SH), "build", str(HERE / "test_kit.js"), str(TMP)],
                       capture_output=True, text=True, env=dict(os.environ, DECK_RUN_DIR=str(TMP)))
if built.returncode:
    raise RuntimeError(built.stdout + built.stderr)

wrapping = Presentation(TMP / "column-wrapping.pptx").slides[0]
wrapped = {shape.text.replace("\xa0", " "): shape for shape in wrapping.shapes if shape.has_text_frame}
duration = wrapped["Silent deployment for 3 months."]
case("slide text binds a number to its unit across differently styled runs",
     duration.text == "Silent deployment for 3\xa0months." and duration.text_frame.paragraphs[0].runs[-1].font.bold)
case("headings and labels keep the final pair together and retain authored breaks",
     wrapped["Compare how the reviewers identified the same set of events from reports collected in three phases"].text.endswith("three\xa0phases")
     and wrapped["Does it hold on new notes in real time?"].text.endswith("real\xa0time?")
     and wrapped["Does it make human reviewers faster, more accurate, more consistent?"].text.endswith("more\xa0consistent?")
     and wrapped["First line\nThese are the final review labels"].text == "First line\nThese are the final review\xa0labels")
heading_names = ["Past notes?", "Does it hold on new notes in real time?",
                 "Does it make human reviewers faster, more accurate, more consistent?"]
headings = [wrapped[name] for name in heading_names]
bodies = [wrapped[name] for name in ("Review 26 notes.", "Silent deployment for 3 months.", "Review 17 records.")]
case("three columns align their bodies below the tallest question",
     len({shape.height for shape in headings}) == 3
     and len({shape.top for shape in bodies}) == 1
     and bodies[0].top > max(shape.top + shape.height for shape in headings))

expected = {
    "status": ("workStates", "Plan the applicable work states.", "status", "Running"),
    "codes": ("codeLists", "Plan the code-list table.", "codes", 19),
    "codes-supplement-only": ("codeLists", "Plan the code-list table.", "codes", 19),
    "owner": ("ownerDecision", "Plan the owner decision.", "owner", "Sample node"),
    "downstream": ("downstreamUse", "Plan the reported use of the method.", "downstream", "Sample node"),
    "cohort": ("cohortTemplates", "Select any applicable cohort template.", "design", "Observation"),
    "cohort-published": ("cohortTemplates", "Select any applicable cohort template.", "design", "Observation"),
}
for path in sorted(TMP.glob("*.facts.json")):
    name = path.name.removesuffix(".facts.json")
    label, state = name.rsplit("-", 1)
    if label.startswith("overview"):
        edition = Presentation(TMP / f"{name}.pptx")
        workflow = json.loads(subprocess.check_output([str(DECK_SH), "plan", str(path)], text=True))
        case(f"{name}: overview remains available for every study",
             any(slide.name == "overview" and any(shape.shape_type == 13 for shape in slide.shapes)
                 for slide in edition.slides) and "generatedOverview" in workflow["review"])
        continue
    part, prompt, sid, element = expected[label]
    on = state == "on"
    plan = subprocess.check_output([str(DECK_SH), "plan", str(path)], text=True)
    workflow = json.loads(plan)
    record = json.loads((TMP / f"{name}.pptx.roles.json").read_text())
    edition = Presentation(TMP / f"{name}.pptx")
    saved = {slide.name: slide for slide in edition.slides}
    objects = saved[sid].shapes if sid in saved else []
    present = any(o.shape_type == element if isinstance(element, int) else o.has_text_frame and element in o.text for o in objects)
    case(f"{name}: plan template, saved deck and review checklist follow the fixture",
         present == on and (prompt in workflow["template"]) == on and (part in workflow["review"]) == on)
    if label in {"cohort", "cohort-published"}:
        explicit = " ".join(o.text for o in saved["cohort"].shapes if o.has_text_frame)
        case(f"{name}: a cohort does not imply a measure, risk row or label",
             "Mean score" in explicit and "Month" in explicit
             and "Cumulative incidence" not in explicit and "Number at risk" not in explicit)
        case(f"{name}: a labelled flow mock draws for any study",
             any(o.has_text_frame and "An invented sample" in o.text for o in saved["flow"].shapes))
        if name == "cohort-off":
            custom_text = " ".join(o.text for o in saved["custom"].shapes if o.has_text_frame)
            case("non-cohort curve uses supplied labels instead of cohort defaults",
                 all(label in custom_text for label in ["Day of review", "Share complete", "Available for review"])
                 and "Number at risk" not in custom_text and "Days since day 0" not in custom_text)
    if name == "owner-off":
        cover = record["slides"][0]
        case("journal cover selected automatically with a long title", cover["form"] == "titleWithPage1"
             and any(shape.shape_type == 13 and shape.left.inches > 6.67 for shape in edition.slides[0].shapes))
        case("journal cover preserves its plan fields", (cover["viewerTask"], cover["readingOrder"], cover["evidence"]) ==
             ("Identify the fictional paper", "Left then right", "Fictional title page"))
    if name == "codes-supplement-only-off":
        case("a supplementary-only code list stays in spoken coverage", "Put spoken code-list coverage in the speaker notes." in workflow["template"])

arranged = Presentation(TMP / "arrangements.pptx")
by_id = {slide.name: slide for slide in arranged.slides}
rows = by_id["figure-and-rows"]
head_row, table_rows = sorted((sp for sp in rows.shapes if sp.shape_type == 13 and sp.width.inches > 11), key=lambda sp: sp.top)
case("a wide table under a figure gets the full width, with its header flush on its rows",
     abs(head_row.top + head_row.height - table_rows.top) < 9144 and head_row.width.inches > 11.8)
holder = next(sp for sp in rows.shapes if sp.is_placeholder and sp.name == "Headline")
case("the headline is a real title placeholder that takes its look and place from the slide layout",
     holder.placeholder_format.type == 1 and not holder._element.xpath(".//a:rPr/@sz | .//p:spPr/a:xfrm")
     and holder.top == next(sp for sp in rows.slide_layout.placeholders if sp.name == "Headline").top)
case("no empty placeholder is left on a slide",
     all(sp.text.strip() for slide in arranged.slides for sp in slide.placeholders if sp.has_text_frame))
case("a paragraph with mixed runs carries its properties once, at its start",
     all(len(p.xpath("./a:pPr")) <= 1 and (not p.xpath("./a:pPr") or p[0].tag.endswith("}pPr"))
         for slide in arranged.slides for p in slide._element.xpath(".//a:p")))
korean = next(sp for sp in by_id["korean-steps"].shapes if sp.has_text_frame and "ABC" in sp.text)
case("lines that mix Korean and Latin break only where they were written",
     [p.text.replace("\xa0", " ") for p in korean.text_frame.paragraphs] == ["ABC 단계 판정", "XyZ 6종 검출"], korean.text)
case("marks on a blue exhibit are drawn in ink",
     "1A2B3C" in str([sp._element.xpath(".//p:spPr/a:ln//a:srgbClr/@val") for sp in by_id["blue-exhibit"].shapes if sp.shape_type != 13]))

seed = TMP / "seed.pptx"
roles_path = Path(str(seed) + ".roles.json")
rec = json.loads(roles_path.read_text())
image_decl = rec["slides"][0]["exhibits"][0]
fake_ocr = TMP / "ocr-fixture"
fake_ocr.write_text("#!/bin/sh\ncat >/dev/null\nprintf 'Raster test words\\n'\n")
fake_ocr.chmod(0o700)
with_ocr = dict(os.environ, DECK_TESSERACT=str(fake_ocr))
without_ocr = dict(os.environ, DECK_TESSERACT=str(TMP / "missing-ocr"))


def flagged(report, gate):
    return any(flag["gate"] == gate for flag in report["flags"])


def rewrite_package(source, dest, record=None, omit=False):
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(dest, "w") as after:
        for member in before.namelist():
            if member == cd.ROLES_PART and omit:
                continue
            data = before.read(member)
            if member == cd.ROLES_PART and record is not None:
                top = ET.Element("researchDeckRoles")
                top.text = json.dumps(record)
                data = ET.tostring(top)
            after.writestr(member, data)


for change in ("crop", "proportions"):
    p, slide, dest = deck(f"raw-{change}.pptx")
    pic = slide.shapes.add_picture(str(TMP / "fixture.png"), Inches(1), Inches(2), Inches(4.5), Inches(3))
    if change == "crop":
        pic.crop_left = 0.12
    else:
        pic.width = Inches(5)
    p.save(dest)
    rc, out, result = inspect(dest, env=with_ocr)
    case(f"raw picture {change} fails with no declaration", rc == 1 and any(change in x for x in result["failures"]), out)

for content, diagnostic in ((f"{MAC_USERS}/example/image.png", "local path"),
                            ("scripts/build_fixture.py", "script name"), ("Fixture Label", "internal label"),
                            ("skill rule H1", "internal label")):
    p, slide, dest = deck("description.pptx")
    pic = slide.shapes.add_picture(str(TMP / "fixture.png"), Inches(1), Inches(2), Inches(4.5), Inches(3))
    pic._element.xpath(".//p:cNvPr")[0].set("descr", content)
    p.save(dest)
    codes = TMP / "description-codes.txt"
    codes.write_text("Fixture Label\n")
    rc, out, result = inspect(dest, "--codes", str(codes), env=with_ocr)
    if diagnostic == "script name":
        case("a heuristic script name in a picture description is flagged without failing",
             rc == 2 and not result["failures"] and flagged(result, "script-name"), out)
    else:
        case(f"{diagnostic} in a picture description hard-fails", rc == 1 and diagnostic in out, out)

def replace_first_image(source, dest, image):
    with zipfile.ZipFile(source) as prior, zipfile.ZipFile(dest, "w") as updated:
        media = next(name for name in prior.namelist() if name.startswith("ppt/media/") and name.endswith(".png"))
        for member in prior.namelist():
            updated.writestr(member, image if member == media else prior.read(member))

original_media = TMP / "source-matched.png"
with Image.open(original_media) as img:
    jpeg = io.BytesIO()
    img.save(jpeg, format="JPEG", quality=80)
    jpeg.seek(0)
    reencoded = io.BytesIO()
    with Image.open(jpeg) as changed_image:
        changed_image.save(reencoded, format="PNG")
pptx_reencoded = TMP / "reencoded.pptx"
replace_first_image(TMP / "source-check.pptx", pptx_reencoded, reencoded.getvalue())
rc, out, result = inspect(pptx_reencoded, env=with_ocr)
case("JPEG re-encoding is recorded against the saved image hash without a source PDF",
     rc == 2 and not result["failures"] and any(e["status"] == "re-encoded" for e in result["image_encodings"]), out)
with Image.open(TMP / "source-other.png") as img:
    different_pixels = io.BytesIO()
    img.save(different_pixels, format="PNG")
replace_first_image(TMP / "source-check.pptx", pptx_reencoded, different_pixels.getvalue())
rc, out, result = inspect(pptx_reencoded, env=with_ocr)
case("a changed image visual fails against its saved perceptual hash",
     rc == 1 and "differs from the approved visual" in out, out)


codes = TMP / "exhibit-codes.txt"
codes.write_text("A2\n")
rc, out, result = inspect(TMP / "source-check.pptx", "--sources", str(TMP), "--codes", str(codes), env=with_ocr)
assessments = {item["slide_id"]: item for item in result["source_assessments"]}
case("declared PDF region matches an image rendered at a different scale",
     assessments["source-matched"]["status"] == "matched", out)
case("same-aspect recut before the kit fails against the declared source region",
     rc == 1 and assessments["prekit-recut"]["status"] == "mismatch"
     and assessments["prekit-recut"]["hash_distance"] > 8, out)
rc, out, result = inspect(TMP / "source-check.pptx", env=with_ocr)
case("a declared source without the PDF directory is flagged as unassessed",
     rc == 2 and all(entry["status"] == "unassessed" for entry in result["source_assessments"]), out)


rc, out, report = inspect(seed, env=with_ocr)
case("title, caption, repetition, type size and slot metadata do not gate the file",
     rc == 0 and not report["flags"] and not report["failures"], out)
edition = Presentation(seed)
case("kit writes both spoken paragraphs to the saved slide notes",
     all(line in edition.slides[0].notes_slide.notes_text_frame.text
         for line in ("The evidence is synthetic.", "This note is a separate paragraph.")))
case("per-slide footer suppression keeps both the source line and slide number out",
     all(not cd.is_page_number(sp) and (not sp.has_text_frame or "Forbidden fixture footer" not in sp.text)
         for sp in edition.slides[1].shapes))
case("unsupported caption, status, and furniture APIs are still checked during build",
     built.returncode == 0)
empty = next(s for s in rec["slides"] if s["id"] == "empty-panel")
case("an empty optional panel leaves the whole visual zone",
     "side" not in empty["groups"] and empty["groups"]["main"]["w"] == 11.93)
case("the section tag uses the actual section name",
     any(s.has_text_frame and s.text == "RESULTS" for s in edition.slides[0].shapes)
     and all(not s.has_text_frame or "This question stays out" not in s.text for s in edition.slides[0].shapes))
case("the approved crop is recorded", image_decl["bounds"] == [15, 25, 900, 600] and image_decl["ratio"] == 1.5)
case("the original picture has no reserved caption strip",
     rec["slides"][0]["groups"]["main"]["y"] == rec["slides"][0]["visuals"][1]["box"]["y"])
mock_fixture = edition.slides[1]
case("expected values stay labelled in their table cells with a source in the record",
     any(sp.has_table and sp.table.cell(1, 0).text == "14 (expected)" for sp in mock_fixture.shapes)
     and any(v.get("expected") == [{"value": "14", "source": "Synthetic estimate"}] for v in rec["slides"][1]["visuals"]))
case("shared labels can use the full canvas after drawing comparison halves",
     any(sp.has_text_frame and sp.text == "Shared comparison label" for sp in edition.slides[-1].shapes))

renamed = TMP / "renamed.pptx"
shutil.copyfile(seed, renamed)
rc, out, result = inspect(renamed, env=with_ocr)
case("a renamed deck finds its record by ID", rc == 0 and result["gates"]["role_record"] == "embedded+sidecar", out)
sidecar_folder = TMP / "sidecars"
sidecar_folder.mkdir()
shutil.copyfile(roles_path, sidecar_folder / "alternate.json")
orphan = TMP / "isolated" / "renamed.pptx"
orphan.parent.mkdir()
shutil.copyfile(seed, orphan)
rc, out, result = inspect(orphan, "--roles", str(sidecar_folder), env=with_ocr)
case("record lookup searches an explicit folder by ID",
     rc == 0 and result["gates"]["role_record"] == "embedded+sidecar", out)
rc, out, result = inspect(orphan, env=with_ocr)
case("missing sidecar makes crop assessment incomplete",
     rc == 2 and not result["passed"] and "Sidecar not found" in out, out)

stripped = TMP / "stripped.pptx"
rewrite_package(seed, stripped, omit=True)
rc, out, result = inspect(stripped, "--roles", str(roles_path), env=with_ocr)
case("a kit deck without its embedded part can use the supplied sidecar",
     rc == 0 and result["gates"]["role_record"] == "sidecar", out)
rc, out, result = inspect(stripped, env=with_ocr)
case("a re-saved kit deck missing its crop record cannot pass",
     rc == 2 and "original crop record is missing" in out, out)
changed_bounds = TMP / "bounds.roles.json"
wrong = json.loads(roles_path.read_text())
wrong["slides"][0]["exhibits"][0]["bounds"] = [0, 0, 900, 450]
changed_bounds.write_text(json.dumps(wrong))
rc, out, result = inspect(stripped, "--roles", str(changed_bounds), env=with_ocr)
case("a re-saved deck still checks bounds from the sidecar",
     rc == 1 and "declared crop bounds" in out, out)
with zipfile.ZipFile(seed) as package:
    part = package.read(cd.ROLES_PART).decode()
case("the embedded role part excludes private references and project text",
     all(word not in part for word in ['"talkPoint":', '"sourceText":', '"viewerTask":', '"readingOrder":', '"evidence":',
                                      '"reason":', '"asset":', "fixture.png", "Recorded count 54", "The evidence is synthetic."])
     and all(word in part for word in ["textSha256", "sidecarSha256", "sha256", "bounds", "shape"]))
for change in ("crop", "proportions"):
    edited = Presentation(stripped)
    first = edited.slides[0]
    first._element.cSld.attrib.pop("name")
    picture = next(shape for shape in first.shapes if shape.shape_type == 13)
    if change == "crop":
        picture.crop_left = 0.12
    else:
        picture.width = int(picture.width * 0.85)
    dest = TMP / f"resaved-{change}.pptx"
    edited.save(dest)
    rc, out, result = inspect(dest, "--roles", str(roles_path), env=with_ocr)
    case(f"a re-save with changed {change} still fails and recovers its slide ID",
         rc == 1 and result["per_slide"][0]["id"] == "evidence" and any(change in x for x in result["failures"]), out)

rc, out, result = inspect(seed, env=without_ocr)
case("images without available OCR are recorded for disclosure review",
     any(e["slide_id"] == "evidence" for item in result["disclosure_exceptions"] for e in item["exhibits"]), out)
(TMP / "ocr-label.txt").write_text("Raster test words\n")
rc, out, result = inspect(seed, "--codes", str(TMP / "ocr-label.txt"), env=with_ocr)
case("OCR checks the actual image for project labels", rc == 1 and "internal label" in out, out)

rc, out, result = inspect(TMP / "layout-cases.pptx", env=with_ocr)
layout_cases = Presentation(TMP / "layout-cases.pptx")
case("a native mock chart keeps its visible mock label",
     any(sp.has_text_frame and "Planned exhibit" in sp.text for sp in layout_cases.slides[0].shapes), out)
case("the appendix divider prints its label once",
     sum(sp.has_text_frame and sp.text == "Appendix" for sp in layout_cases.slides[-1].shapes) == 1, out)
canvas_record = json.loads((TMP / "layout-cases.pptx.roles.json").read_text())["slides"]
canvas_text = {item["text"]: item for slide in canvas_record if slide["id"] == "canvas-content" for item in slide["text"]}
case("box, panel, lane and arrow text remain editable visual content",
     all(canvas_text[text]["role"] == "visual-content" and not canvas_text[text]["optional"]
         for text in ("What changed?", "Recorded count 54", "Inside panel", "Review lane", "Lane segment", "Send to review")), out)
case("inspection-only is distinguished from a render pass", result["gates"]["render"] == "skipped" and not result["passed"], out)

if soffice:
    pagination = Presentation(TMP / "native-paper.pptx")
    field = next(sp for sp in pagination.slides[1].shapes if cd.is_page_number(sp))
    field._element.xpath(".//a:fld/a:t")[0].text = "<number>"
    edited_number = TMP / "dynamic-slide-number.pptx"
    pagination.save(edited_number)
    rc, out, result = inspect(edited_number, render=True, env=with_ocr)
    case("a stale dynamic page number does not count as lost render text", result["gates"]["render"] == "ran"
         and not any("missing from the render" in failure for failure in result["failures"]), out)

if soffice:
    rc, out, result = inspect(TMP / "arrangements.pptx", render=True, env=with_ocr)
    case("a deck built with the kit passes its own look measurements",
         result["gates"]["look"] == "ran" and not result["failures"], out)
    case("a picture whose text size is unknown is named", "was not measured" in out, out)
    bare = TMP / "no-sidecar" / "copy.pptx"
    bare.parent.mkdir()
    shutil.copyfile(TMP / "arrangements.pptx", bare)
    rc, out, result = inspect(bare, render=True, env=with_ocr)
    case("the look check gives the same answer without the private sidecar", not result["failures"], out)
    drifted = Presentation(TMP / "arrangements.pptx")
    slides = {slide.name: slide for slide in drifted.slides}
    headline = next(sp for sp in slides["earlier"].placeholders if sp.name == "Headline")
    headline.text_frame.paragraphs[0].runs[0].font.size = Pt(25)
    headline.left, headline.top, headline.width, headline.height = Inches(0.7), Inches(0.8), Inches(9), Inches(0.5)
    next(sp for sp in slides["tall-figure"].placeholders if sp.name == "Headline").text_frame.paragraphs[0].runs[0].font.size = Pt(18)
    text(slides["phases"], "Stray remark", 1, 5.5, 4, 0.5).text_frame.paragraphs[0].runs[0].font.size = Pt(15)
    stray = slides["phases"].shapes[-1].text_frame.paragraphs[0].runs[0]
    stray.font.color.rgb = RGBColor(0x18, 0x6B, 0x84)
    figure = max((sp for sp in slides["figure-and-rows"].shapes if sp.shape_type == 13), key=lambda sp: sp.height)
    figure.width, figure.height = int(figure.width * 0.3), int(figure.height * 0.3)
    drifted_file = TMP / "drifted.pptx"
    drifted.save(drifted_file)
    shutil.copyfile(TMP / "arrangements.pptx.roles.json", TMP / "drifted.pptx.roles.json")
    rc, out, result = inspect(drifted_file, render=True, env=with_ocr)
    found = " | ".join(result["failures"])
    case("the look check catches a changed headline, a stray size, a stray colour and a shrunken exhibit",
         rc == 1 and all(part in found for part in ("headline is 25 pt", "headline is 18 pt", "different height", "text in 15 pt", "colour 186B84", "it could be larger")), found)
    rc, out, result = inspect(drifted_file, "--look", "report", render=True, env=with_ocr)
    case("look findings can be reported without blocking", not result["failures"] and result["look_notes"], out)
    p, s, f = deck("other-origin.pptx")
    text(s, "A deck from elsewhere")
    p.save(f)
    rc, out, result = inspect(f, render=True)
    case("a deck that was not made with the kit gets notes on its look, not failures",
         rc == 0 and any("not a deck colour" in note for note in result["look_notes"]), out)

contract = TMP / "outline.json"
native = "Only in dry conditions"
spoken = "The evidence is synthetic."
semantic = "The reader finds the value by reading the label in the exhibit."
def item(iid, delivery, text, **extra):
    return dict(id=iid, delivery=delivery, text=text, source="Fixture", **extra)

def outline_slide(sid, items, exhibits=None):
    return dict(id=sid, section="Results", headline="Inspect the evidence", viewer_task="Point to it",
                items=items, exhibits=exhibits or [])

def write_outline(*slides):
    contract.write_text(json.dumps(dict(slides=slides)))

write_outline(outline_slide("evidence", [
    item("statement", "visible", native),
    item("speech", "spoken", spoken),
    item("repeated-qualifier", "removed", native, removal=dict(reason="Already visible in the qualifier", repeats="statement")),
    item("old-claim", "removed", "A superseded estimate of 83", removal=dict(reason="Owner requested omission",
                                                                              owner_instruction="Change list, item 2")),
]))
rc, out, result = inspect(seed, "--outline", str(contract), env=with_ocr)
case("content check reads visible text and the actual speaker notes and records both kinds of removals",
     rc == 0 and sorted(i["status"] for i in result["content_items"]) == ["notes", "removed", "removed", "slide-text"], out)

edited = Presentation(seed)
edited.slides[0].notes_slide.notes_text_frame.clear()
edited.slides[1].notes_slide.notes_text_frame.text = spoken
notes_moved = TMP / "notes-moved.pptx"
edited.save(notes_moved)
rc, out, result = inspect(notes_moved, "--roles", str(roles_path), "--outline", str(contract), env=with_ocr)
case("metadata and notes on another slide cannot satisfy a spoken item",
     rc == 1 and "missing from this slide's speaker notes" in out, out)

write_outline(outline_slide("evidence", [item("optional", "spoken", "The optional detail is still required in this file.")]))
rc, out, result = inspect(seed, "--outline", str(contract), env=with_ocr)
case("spoken details still need notes even when they may go unsaid in the talk", rc == 1 and "optional" in out, out)

write_outline(outline_slide("evidence", [item("wrong-slide", "visible", "14 (expected)")]))
rc, out, result = inspect(seed, "--outline", str(contract), env=with_ocr)
case("visible content on a different slide cannot pass the contract", rc == 2 and "wrong-slide" in out, out)

write_outline(outline_slide("evidence", [item("fake-anchor", "spoken", "See the paper")]))
rc, out, result = inspect(seed, "--outline", str(contract), env=with_ocr)
case("a pointer cannot stand in for an item", rc == 1 and "pointer alone" in out, out)

write_outline(outline_slide("evidence", [item("removed-without-reason", "removed", native)]))
rc, out, result = inspect(seed, "--outline", str(contract), env=with_ocr)
case("removal without a permitted reason is rejected", rc == 2 and "removal" in out, out)

write_outline(outline_slide("evidence", [item("fake-copy", "removed", native,
                                            removal=dict(reason="Duplicated", repeats="elsewhere"))]))
rc, out, result = inspect(seed, "--outline", str(contract), env=with_ocr)
case("a removed duplicate must name a visible item on the same slide", rc == 2 and "same slide" in out, out)

write_outline(outline_slide("evidence", [item("removed-but-left", "removed", native,
                                            removal=dict(reason="Owner request", owner_instruction="Change 3"))]))
rc, out, result = inspect(seed, "--outline", str(contract), env=with_ocr)
case("a claim of removal cannot hide text still in the saved slide", rc == 1 and "still present" in out, out)

write_outline(outline_slide("evidence", [item("active", "visible", "Item missing from this slide"),
                                        item("duplicate", "removed", native, removal=dict(reason="Repeated", repeats="active"))]))
rc, out, result = inspect(seed, "--outline", str(contract), env=with_ocr)
case("a recorded duplicate does not pass if its visible counterpart is missing",
     rc == 1 and "duplicate was not confirmed" in out, out)

write_outline(outline_slide("evidence", [item("drawing", "visible", semantic)]))
evidence = TMP / "visual-evidence.json"
evidence.write_text(json.dumps({
    "deck_sha256": sha256(seed.read_bytes()).hexdigest(),
    "outline_sha256": sha256(contract.read_bytes()).hexdigest(),
    "visible": {"evidence": {"drawing": "54 can be read in the visible callout beside the exhibit."}}
}))
if soffice:
    rc, out, result = inspect(seed, "--look", "report", "--outline", str(contract), env=with_ocr, render=True)
    case("a nonliteral visible item needs a render observation", rc == 2 and "unverified-visual" == result["content_items"][0]["status"], out)
    rc, out, result = inspect(seed, "--look", "report", "--outline", str(contract), "--evidence", str(evidence), env=with_ocr, render=True)
    case("a reviewed visual can carry an item through a full render check",
         rc == 0 and result["passed"] and result["content_items"][0]["status"] == "reviewed-visual", out)
    rc, out, result = inspect(seed, "--outline", str(contract), "--evidence", str(evidence), env=with_ocr)
    case("a visual observation cannot claim a render was inspected in inspection-only mode",
         rc == 2 and result["content_items"][0]["status"] == "unverified-visual", out)
contract.write_text(contract.read_text() + "\n")
rc, out, result = inspect(seed, "--outline", str(contract), "--evidence", str(evidence), env=with_ocr)
case("visual evidence expires after the outline changes", rc == 2 and "must match the reviewed deck and outline" in out, out)

write_outline(outline_slide("absent", [item("heading", "visible", "Heading")]))
rc, out, result = inspect(seed, "--outline", str(contract), env=with_ocr)
case("the check catches a lost slide even when other slides remain", rc == 1 and "slide IDs are missing" in out, out)

source_crop = dict(id="figure", kind="paper_crop", source="Fixture PDF", crop=dict(document="crop-reference.pdf", page=1, bounds=[0, 0, 210, 140]))
raw, slide, raw_path = deck("outline-crop.pptx")
slide._element.cSld.set("name", "original")
slide.shapes.add_picture(str(TMP / "source-matched.png"), Inches(1), Inches(1), width=Inches(6))
text(slide, "A genuine crop", y=6)
raw.save(raw_path)
write_outline(outline_slide("original", [item("label", "visible", "A genuine crop")], [source_crop]))
rc, out, result = inspect(raw_path, "--outline", str(contract), "--sources", str(TMP), env=with_ocr)
case("the outlined crop is verified directly on a deck with no kit sidecar",
     rc == 0 and result["source_assessments"][0]["status"] == "matched", out)
raw_pic = next(sp for sp in slide.shapes if sp.shape_type == 13)
raw_pic._element.getparent().remove(raw_pic._element)
raw.save(raw_path)
rc, out, result = inspect(raw_path, "--outline", str(contract), "--sources", str(TMP), env=with_ocr)
case("omitting the outlined crop is caught even if the actual text stayed", rc == 1 and "No picture" in out, out)

revise = subprocess.check_output([str(DECK_SH), "revise", str(notes_moved), str(seed), str(TMP / "revisions")], text=True)
working = Path(revise.splitlines()[0].removeprefix("Working copy: "))
case("revision works on an untouched copy of the latest owner deck and inventories its changes",
     working.read_bytes() == notes_moved.read_bytes()
     and "ppt/notesSlides/notesSlide1.xml" in json.loads((working.parent / "revision.json").read_text())["changed"])

def form_run(*args):
    return subprocess.run([str(DECK_SH), *map(str, args)], capture_output=True, text=True, env=with_ocr)

module = TMP / "forms.js"
module.write_text("""module.exports = { candidates: ['horizontal', 'vertical'].map((id) => ({
  id, draw(deck, { id: slideId }) { deck.section({ id: slideId, label: id }); },
})) };\n""")
if soffice:
    demo = form_run("forms", TMP / "previews", module)
    pngs = list((TMP / "previews").glob("run.*/renders/*.png"))
    case("form renderer emits two anonymous PNGs from one LibreOffice render",
         demo.returncode == 0 and sorted(p.name for p in pngs) == ["candidate-1.png", "candidate-2.png"], demo.stderr)
    for png in sorted(pngs):
        with Image.open(png) as rendered_png:
            case(f"{png.name} is a full-size slide PNG", rendered_png.width > 1000 and rendered_png.height > 700)
    module.write_text("module.exports = { candidates: [] };\n")
    demo = form_run("forms", TMP / "previews", module)
    case("form renderer rejects an empty batch",
         demo.returncode != 0 and "one to three" in demo.stderr, demo.stderr)

forms = TMP / "form_choices.json"
form_record = {"slides": [{"id": "original", "rounds": [[
    dict(id="a", png="candidate-1.png", module="forms.js", critic="I see a branch."),
    dict(id="b", png="candidate-2.png", module="forms.js", critic="I see the comparison."),
]], "chosen": "b", "reason": "The reader recognized the comparison."}]}
forms.write_text(json.dumps(form_record))
checked = form_run("validate", "forms", forms, "--outline", contract)
case("the forms record validates against the outline's slide IDs", checked.returncode == 0, checked.stderr)
form_record["slides"][0]["chosen"] = "unseen"
forms.write_text(json.dumps(form_record))
checked = form_run("validate", "forms", forms, "--outline", contract)
case("a chosen form must be one the blind reader reviewed", checked.returncode == 2 and "reviewed candidate" in checked.stderr)

form_record["slides"][0]["chosen"] = "b"
single = json.loads(json.dumps(form_record))
single["slides"][0]["rounds"] = [[single["slides"][0]["rounds"][0][1]]]
forms.write_text(json.dumps(single))
checked = form_run("validate", "forms", forms, "--outline", contract)
case("a first round with one candidate needs a kept-form instruction",
     checked.returncode == 2 and "kept_form" in checked.stderr, checked.stderr)
single["slides"][0]["kept_form"] = "Owner named only one edit on this slide"
forms.write_text(json.dumps(single))
checked = form_run("validate", "forms", forms, "--outline", contract)
case("a kept form validates with one candidate", checked.returncode == 0, checked.stderr)
revised = json.loads(json.dumps(form_record))
revised["slides"][0]["rounds"].append([dict(id="b2", png="candidate-1.png", module="forms.js", critic="I see the comparison and the labels.")])
revised["slides"][0]["chosen"] = "b2"
forms.write_text(json.dumps(revised))
checked = form_run("validate", "forms", forms, "--outline", contract)
case("a later round may revise only the chosen candidate", checked.returncode == 0, checked.stderr)
forms.write_text(json.dumps(form_record))
overview = outline_slide("original", [item("overview", "visible", "A process overview")])
overview["overview"] = True
write_outline(overview)
checked = form_run("validate", "forms", forms, "--outline", contract)
case("the form record requires a generated asset and receipt for an outlined overview",
     checked.returncode == 2 and "generated asset and receipt" in checked.stderr)
form_record["slides"][0]["overview"] = dict(asset="overview.png", receipt="generation.log")
forms.write_text(json.dumps(form_record))
checked = form_run("validate", "forms", forms, "--outline", contract)
case("the generated asset and receipt complete the overview form record", checked.returncode == 0, checked.stderr)

from deck_content import has_text
case("a visible number cannot be inferred from a different sign, percentage or decimal",
     has_text(["Count: 33"], "33") and not has_text(["−33", "33%", "0.33", "133", "33.2"], "33"))

adapter = TMP / "paperbanana-fixture"
adapter.write_text("""#!/bin/sh
[ "$#" = 7 ] && [ "$1" = generate ] && [ "$2" = --input ] && [ "$4" = --caption ] && [ "$6" = --output ] || exit 7
cp "$(dirname "$0")/fixture.png" "$7"
""")
adapter.chmod(0o700)
result = subprocess.run([str(HERE / "paperbanana_run.sh"), str(contract), "Study process", str(TMP / "overview")],
                        capture_output=True, text=True, env=dict(os.environ, PAPERBANANA_BIN=str(adapter)))
case("PaperBanana wrapper passes only the brief, caption and output and retains a receipt",
     result.returncode == 0 and len(list((TMP / "overview").glob("run.*/overview.png"))) == 1
     and len(list((TMP / "overview").glob("run.*/generation.log"))) == 1, result.stderr)
# The lint only matches listed literal identifiers and only searches public source.
from lint_identifiers import scan
root = TMP / "lint"
(root / "references").mkdir(parents=True)
rules = root / "references" / "rules.md"
identifiers = root / "identifiers.txt"
identifiers.write_text("Internal.Demo+4\n")
rules.write_text("Observational outcomes and InternalXDemo+4 remain valid.\n")
case("the lint treats patterns literally and permits unrelated terms", not scan(root, identifiers))
rules.write_text("Private reference (internal.demo+4).\n")
case("the lint flags a listed project identifier", scan(root, identifiers) == [(Path("references/rules.md"), 1, 1)])

rules.write_text(f"Private references {MAC_USERS}/example and {MAC_VOLUME}/example.\n")
case("the lint catches private path patterns without a listed identifier", scan(root, identifiers) == [(Path("references/rules.md"), 1, None)])

shutil.rmtree(TMP, ignore_errors=True)
print(f"{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
