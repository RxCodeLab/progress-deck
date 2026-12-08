"""Continue a delivered deck instead of rebuilding it.

  lock         at handover, record per slide key the hash of every source its storyline row and manifest exhibits
               anchor, the recorded deck decisions about it and hashes of the delivered slide (no slide text), in
               sources.lock.json in the delivered folder
  update-start copy the delivered folder to a new dated folder (without its lock, delivered deck, check runs and
               review or handover records) and print the update plan; the delivered folder is never written
  update-plan  re-hash those sources in the new folder and print, per key: carried, check, missing, refreshed, new or
               removed, plus inventory analyses the delivered deck did not have and where new slides sit
  update-check recompute the plan and confirm the storyline's Update plan is current, every carried slide is
               identical to the delivered slide of the same key, and new slides sit at the back of their blocks;
               print the delivered text of each changed or refreshed slide beside the new text, matched by key
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from inspect_deck import chart_text, plan_rows, sha256, shapes

LOCK = "sources.lock.json"
SECTIONS = ("Background", "Methods", "Results", "Discussion", "Backup")
DIAGRAMS = ("Concept", "Concept overview", "R diagram")
DISPOSITIONS = ("carried", "changed", "refreshed", "new", "removed")
# Which dispositions each current plan status allows in the storyline's Update plan.
ALLOWED = {"carried": ("carried", "changed"), "check": ("carried", "changed"), "missing": ("changed",),
           "refreshed": ("refreshed",), "new": ("new",)}
DEFAULT = {"carried": "carried", "refreshed": "refreshed", "new": "new", "removed": "removed",
           "check": "<carried or changed>", "missing": "<changed or removed>"}
# Words in a decision's "Where it applies" cell: every slide, or filler around keys and section names.
EVERY = {"all", "every", "deck", "whole", "entire", "everywhere"}
FILLER = {"slide", "slides", "and", "the", "main", "of", "in", "on", "a", "each", "its"}
# A file named in prose without backticks: a path ending in a data, code or document extension, any case.
EXTENSIONS = ("csv|tsv|txt|md|qmd|rmd|json|ya?ml|rds|rda|rdata|r|py|sql|ipynb|xlsx?|parquet|feather|arrow|duckdb|db|"
              "sqlite|sas7bdat|xpt|dta|sav|pdf|html?|docx?|pptx|png|jpe?g|svg|tiff?|log|gz|zip")
PROSE = re.compile(r"(?<![\w/.~-])((?:~|/)?(?:[\w.~-]+/)*[\w-][\w.-]*\.(?:" + EXTENSIONS + r"))(?:#([\w-]+))?"
                   r"(?![\w-]|\.\w)", re.I)
BACKTICKED = re.compile(r"`([^`\n]+)`")
LEFT_BEHIND = ("README.md", "likely_questions.md", "fix_log.md", "fixlog.md", "review*", "paperbanana*", "render",
               "check.*", "*.drawn-text.json", LOCK)


def tables(path, heading):
    """Every table under a '## heading', each as a list of row dicts."""
    if not path.is_file():
        return []
    found = re.search(rf"^## {re.escape(heading)}[ \t]*\n(.*?)(?=^#{{1,6}}[ \t]|\Z)",
                      path.read_text(encoding="utf-8"), re.M | re.S)
    blocks, rows = [], []
    for line in (found[1].splitlines() if found else []) + [""]:
        line = line.strip()
        if line.startswith("|") and line.endswith("|"):
            rows.append([cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", line[1:-1])])
        elif rows:
            blocks.append(rows)
            rows = []
    for block in blocks:
        for index, row in enumerate(block[2:], 1):
            if len(row) != len(block[0]):
                raise SystemExit(f"{path.name}, table under “{heading}”, row {index}: {len(row)} cells; the header has "
                                 f"{len(block[0])}. A literal | inside a cell splits it: write it as \\|.")
    return [[dict(zip(b[0], row)) for row in b[2:]] for b in blocks if len(b) >= 3]


def table(path, heading, needs=()):
    """Rows of the first table under a '## heading' whose header has every column in needs, or []."""
    if heading == "Slide plan":
        rows = plan_rows(path)
        return [dict(zip(rows[0], row)) for row in rows[2:] if len(row) == len(rows[0])] if len(rows) >= 3 else []
    return next((rows for rows in tables(path, heading) if rows and all(n in rows[0] for n in needs)), [])


def key_of(row):
    """A row's stable key: the Key column, else (plans before v2.3) its first exhibit ID, the slug v2.3 gives a cover
    or divider, or its order."""
    exhibits = [part.strip() for part in row.get("Exhibit IDs", "").split(",") if part.strip()]
    if row.get("Key"):
        return row["Key"]
    if exhibits:
        return exhibits[0]
    section = row.get("Section", "")
    slugs = {"Cover": "cover", "Backup divider": "backup"}
    if section in slugs:
        return slugs[section]
    if section == "Section divider":
        return slug(row.get("Slide claim and title", "")) or f"order {row.get('Order', '?')}"
    return f"order {row.get('Order', '?')}"


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", (text or "").casefold()).strip("-")


def anchors(text):
    """File anchors in a cell as 'path' or 'path#section': every backticked token, and file names in plain prose."""
    found = []
    for match in BACKTICKED.finditer(text):
        path, _, section = match[1].strip().partition("#")
        # Backticks name files; a backticked token with no "/" and no "." (a column, a function) is not one.
        if path.strip() and ("/" in path or "." in path) and not re.search(r"[()=]", path):
            found.append(path.strip() + (f"#{slug(section)}" if slug(section) else ""))
    for match in PROSE.finditer(BACKTICKED.sub(" ", text)):
        found.append(match[1] + (f"#{slug(match[2])}" if match[2] else ""))
    return list(dict.fromkeys(found))


def search_bases(folder):
    """The deck folder and its parents up to the repository root; without a repository, four levels up."""
    parents = [folder, *folder.parents]
    for i, parent in enumerate(parents):
        if (parent / ".git").exists():
            return parents[:i + 1]
    return parents[:5]


def resolve(token, folder):
    """The file an anchor names: an absolute or ~ path as given, else relative to the folder or a parent."""
    path = Path(token).expanduser()
    if path.is_absolute():
        return path if path.is_file() else None
    return next((base / token for base in search_bases(folder) if (base / token).is_file()), None)


def place(path, folder):
    """Where an anchor resolved: inside the deck folder, elsewhere in the repository, or an absolute path."""
    path = path.resolve()
    root = search_bases(folder)[-1].resolve()
    if path.is_relative_to(folder.resolve()):
        return "deck:" + str(path.relative_to(folder.resolve()))
    if (root / ".git").exists() and path.is_relative_to(root):
        return "repo:" + str(path.relative_to(root))
    return "abs:" + str(path)


def headings(lines):
    """(line, level, text) for every ATX or setext heading outside fenced code blocks."""
    found, fence = [], None
    # YAML front matter (--- ... --- at the top) holds no headings.
    front = next((i for i, line in enumerate(lines[1:], 1) if line.strip() in ("---", "...")), 0) \
        if lines and lines[0].strip() == "---" else -1
    for i, line in enumerate(lines):
        if i <= front:
            continue
        marker = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)
        if marker:
            if fence is None:
                fence = (marker[1][0], len(marker[1]))
                continue
            # A fence closes only on the same character, at least as long, with nothing after it.
            if marker[1][0] == fence[0] and len(marker[1]) >= fence[1] and not marker[2].strip():
                fence = None
            continue
        if fence:
            continue
        atx = re.match(r" {0,3}(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if atx:
            found.append((i, len(atx[1]), atx[2]))
        elif (i and re.match(r" {0,3}(=+|-+)\s*$", line) and lines[i - 1].strip()
              and not re.match(r" {0,3}(#|[-*+]\s|>|\|)", lines[i - 1])
              and not (found and found[-1][0] == i - 1)):
            found.append((i - 1, 1 if "=" in line else 2, lines[i - 1].strip()))
    return found


def anchor_hash(path, section):
    """SHA-256 of the file, or of one Markdown section of it (its heading up to the next heading as high)."""
    if not section or path.suffix.lower() not in (".md", ".qmd", ".rmd"):
        return sha256(path), None
    lines = path.read_text(encoding="utf-8").splitlines()
    marks = headings(lines)
    for n, (start, level, text) in enumerate(marks):
        if slug(text) == section:
            end = next((line for line, other, _ in marks[n + 1:] if other <= level), len(lines))
            return hashlib.sha256("\n".join(lines[start:end]).strip().encode()).hexdigest(), None
    return None, f"no heading #{section} in {path.name}"


def manifest_sources(manifest):
    """Exhibit ID → (type, source cell) from the figure manifest's Exhibits table."""
    if not manifest.is_file():
        return {}
    return {row["ID"]: (row.get("Type", ""), row.get("Output and exact source", ""))
            for row in table(manifest, "Exhibits") if row.get("ID")}


def exhibit_ids(row):
    return [part.strip() for part in row.get("Exhibit IDs", "").split(",") if part.strip()]


def slide_anchors(row, exhibits):
    """Every file anchor of a plan row, from its Source anchors cell and its exhibits' manifest sources."""
    cell = row.get("Source anchors", row.get("Source block", ""))
    found = anchors(cell)
    for exhibit in exhibit_ids(row):
        found += anchors(exhibits.get(exhibit, ("", ""))[1])
    return list(dict.fromkeys(found)), cell


def refreshed(row, exhibits):
    """Slides that summarise the deck: a Background diagram (the overview), every Discussion slide, Next decisions."""
    diagram = any(exhibits.get(i, ("",))[0] in DIAGRAMS for i in exhibit_ids(row))
    words = (row.get("Slide claim and title", "") + " " + row.get("Section sub-label", "")).casefold()
    return ((row.get("Section") == "Background" and diagram) or row.get("Section") == "Discussion"
            or "next decisions" in words)


def decisions(storyline, plan):
    """Per key, hashes of the recorded deck decisions that apply to it; hashes of rows whose targets do not resolve;
    and a warning per unresolved word. A section name covers its slides, and "all" the whole deck."""
    keys = [key_of(row) for row in plan]
    sections = {section.casefold(): [key_of(row) for row in plan if row.get("Section") == section]
                for section in SECTIONS}
    per_key, unresolved, warnings = {}, [], []
    for row in table(storyline, "Recorded deck decisions") if storyline.is_file() else []:
        digest = hashlib.sha256(" | ".join(row.values()).encode()).hexdigest()
        cell = row.get("Where it applies", "")
        targets, unknown = set(), []
        for token in re.findall(r"[\w-]+", cell):
            word = token.casefold()
            if token in keys:
                targets.add(token)
            elif word in sections or word.rstrip("s") in sections:
                targets.update(sections.get(word, sections.get(word.rstrip("s"), [])))
            elif word in EVERY:
                targets.update(keys)
            elif word not in FILLER:
                unknown.append(token)
        if unknown or not targets:
            unresolved.append(digest)
            warnings.append(f"decision {cell!r}: not a slide key or section: {', '.join(unknown) or 'no target'}")
        for key in targets:
            per_key.setdefault(key, []).append(digest)
    return {key: sorted(values) for key, values in per_key.items()}, sorted(unresolved), warnings


def fingerprint(slide):
    """Hashes of a slide: its native text, table cells, chart data and shape geometry (slide number left out), and
    each placed image. The lock keeps only these hashes, never the text."""
    parts, images = [], []
    for shape in shapes(slide.shapes):
        if shape.name == "Slide number":
            continue
        parts.append(f"{shape.name} @ {shape.left},{shape.top},{shape.width},{shape.height}")
        if shape.has_text_frame and shape.text_frame.text.strip():
            parts.append(" ".join(shape.text_frame.text.split()))
        if getattr(shape, "has_table", False) and shape.has_table:
            parts.extend(" | ".join(cell.text.strip() for cell in row.cells) for row in shape.table.rows)
        if getattr(shape, "has_chart", False) and shape.has_chart:
            parts.extend(f"{label}: {value}" for label, value in chart_text(shape.chart))
            for plot in shape.chart.plots:
                parts.extend(f"values: {list(series.values)}" for series in plot.series)
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
            images.append(hashlib.sha256(shape.image.blob).hexdigest())
    return {"slide_sha256": hashlib.sha256("\n".join(parts).encode()).hexdigest(), "images": images}


def readable(slide):
    """A slide's native text, for the key-matched diff printed by update-check (never stored)."""
    lines = []
    for shape in shapes(slide.shapes):
        if shape.name != "Slide number" and shape.has_text_frame and shape.text_frame.text.strip():
            lines.append(" ".join(shape.text_frame.text.split()))
        elif getattr(shape, "has_table", False) and shape.has_table:
            lines.extend(" | ".join(cell.text.strip() for cell in row.cells) for row in shape.table.rows)
    return lines


def check_deck(run):
    """The deck of a check run, after confirming it still hashes as check.json recorded."""
    record = json.loads((run / "check.json").read_text(encoding="utf-8"))
    deck = run / record["deck"]
    if sha256(deck) != record["pptx_sha256"]:
        raise SystemExit(f"{deck} does not match the pptx_sha256 in its check.json")
    return deck, record


def lock(args):
    folder = args.folder.resolve()
    storyline = (args.storyline or folder / "storyline.md").resolve()
    manifest = (args.manifest or folder / "figure_manifest.md").resolve()
    out = folder / LOCK
    if out.exists() and not args.replace:
        old = json.loads(out.read_text(encoding="utf-8"))
        raise SystemExit(f"{out} exists (check run {old['check']['run']}, deck {old['check']['pptx_sha256'][:12]}): a "
                         "delivered folder is locked once. After a verified post-handover fix, rerun with --replace "
                         "and the new delivered check run.")
    run = args.check_run.resolve()
    deck, record = check_deck(run)
    if record.get("images_to_read"):
        # Images no drawn-text record or OCR covered were listed for a visual read; handover needs its result.
        listed = (run / record["images_to_read"]["file"]).read_text(encoding="utf-8").splitlines()[1:]
        scan = folder / "visual_scan.md"
        text = scan.read_text(encoding="utf-8") if scan.is_file() else ""
        named = {(int(m[1]), int(m[2])) for m in re.finditer(r"(?im)^\W*slide\s+(\d+)\W+image\s+(\d+)\b", text)}
        missing = [line for line in listed
                   if (m := re.match(r"slide (\d+), image (\d+)", line)) and (int(m[1]), int(m[2])) not in named]
        if missing:
            raise SystemExit(f"{scan.name} must record the visual read of every image the check listed "
                             f"({len(missing)} missing, first: {missing[0].split(' (')[0]}): the wording lists against "
                             "its text, and the result")
    plan = table(storyline, "Slide plan")
    slides = list(Presentation(deck).slides)
    if len(plan) != len(slides):
        raise SystemExit(f"the checked deck has {len(slides)} slides; the slide plan has {len(plan)}")
    exhibits = manifest_sources(manifest)
    per_key, unresolved_decisions, warnings = decisions(storyline, plan)
    entries, unresolved = {}, []
    for index, (row, slide) in enumerate(zip(plan, slides)):
        key = key_of(row)
        if key in entries:
            raise SystemExit(f"slide key {key} is used twice; every slide needs its own key")
        found, cell = slide_anchors(row, exhibits)
        files, unhashed = [], []
        for anchor in found:
            token, _, section = anchor.partition("#")
            path = resolve(token, storyline.parent)
            digest, problem = anchor_hash(path, section or None) if path else (None, f"{token} not found")
            if problem:
                unhashed.append(anchor)
                unresolved.append(f"{key}: {anchor}: {problem}")
            else:
                files.append({"anchor": anchor, "sha256": digest, "where": place(path, folder)})
        cited = cell.strip() and not found
        if cited:
            unresolved.append(f"{key}: no file named in its Source anchors (a citation or description; read by hand)")
        entries[key] = {"index": index, "order": row.get("Order", ""), "section": row.get("Section", ""),
                        "refresh": refreshed(row, exhibits), "anchors": files, "unhashed": unhashed,
                        "citation_only": bool(cited), "decisions": per_key.get(key, []), **fingerprint(slide)}
    result = {"version": 2, "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "storyline": os.path.relpath(storyline, folder), "storyline_sha256": sha256(storyline),
              "check": {"run": os.path.relpath(run, folder), "check_json_sha256": sha256(run / "check.json"),
                        "pptx_sha256": record["pptx_sha256"]},
              "decisions_unresolved": unresolved_decisions, "slides": entries}
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}: {len(entries)} slide keys, {sum(len(e['anchors']) for e in entries.values())} hashed anchors")
    for line in unresolved:
        print("  not hashed: " + line)
    for line in warnings:
        print("  decision: " + line)
    return 0


def newest_check(previous):
    runs = sorted(previous.glob("**/check.json"), key=lambda path: path.stat().st_mtime)
    return runs[-1] if runs else None


def delivered(previous, args):
    """The lock, verified against the delivered folder; or, for a folder delivered before locks existed, entries
    rebuilt from its storyline with every summary slide refreshed and every other slide to check."""
    path = previous / LOCK
    if path.is_file():
        locked = json.loads(path.read_text(encoding="utf-8"))
        problems = []
        if sha256(previous / locked["storyline"]) != locked["storyline_sha256"]:
            problems.append("the delivered storyline differs from its lock: the folder changed after handover, or "
                            "the lock was copied from another folder")
        run = previous / locked["check"]["run"]
        if (run / "check.json").is_file() and sha256(run / "check.json") != locked["check"]["check_json_sha256"]:
            problems.append(f"the delivered check run {locked['check']['run']} differs from its lock")
        return locked, None, problems, False
    storyline = previous / "storyline.md"
    plan = table(storyline, "Slide plan")
    exhibits = manifest_sources(previous / "figure_manifest.md")
    since = (datetime.fromisoformat(args.since).timestamp() if getattr(args, "since", None)
             else (newest_check(previous).stat().st_mtime if newest_check(previous) else None))
    entries = {}
    for index, row in enumerate(plan):
        found, cell = slide_anchors(row, exhibits)
        entries[key_of(row)] = {"index": index, "order": row.get("Order", ""), "section": row.get("Section", ""),
                                "refresh": refreshed(row, exhibits), "anchors": [{"anchor": a, "sha256": None}
                                                                                for a in found],
                                "unhashed": [], "citation_only": bool(cell.strip() and not found), "decisions": None}
    return {"slides": entries, "decisions_unresolved": None}, since, [], True


def compute(previous, new, args):
    """Plan rows (key, section, status, detail) in new slide order, with everything update-check also needs."""
    locked, since, problems, nolock = delivered(previous, args)
    storyline = new / "storyline.md"
    plan = table(storyline, "Slide plan")
    exhibits = manifest_sources(new / "figure_manifest.md")
    new_rows = {key_of(row): row for row in plan}
    old = locked["slides"]
    per_key, unresolved_decisions, warnings = decisions(storyline, plan)
    inventory = table(storyline, "Analysis inventory")
    question = "Analysis and study question"
    delivered_questions = {" ".join(row.get(question, "").split())
                           for row in table(previous / locked.get("storyline", "storyline.md"), "Analysis inventory")}
    added = []
    for row in inventory:
        named = re.findall(r"[\w-]+", row.get("Methods key", "") + " " + row.get("Results keys", ""))
        if not any(token in old or token in new_rows for token in named):
            # A Backup-only analysis names its Backup slide; summary rows are shared, so they identify nothing.
            named = [token for token in re.findall(r"[\w-]+", row.get("Summary row or Backup key", ""))
                     if old.get(token, {}).get("section") == "Backup" or
                     new_rows.get(token, {}).get("Section") == "Backup"]
        if " ".join(row.get(question, "").split()) in delivered_questions or any(token in old for token in named):
            continue
        added.append((row.get(question, ""), [t for t in dict.fromkeys(named) if t in new_rows]))
    moves, move_problems = recorded_moves(storyline, old, new_rows)

    def digest(key):
        """A short hash of what a row is settled against: its anchored sources as they are now (dates without a
        lock), where they resolve, and the recorded deck decisions about it."""
        if key not in new_rows:
            return "-"
        parts = []
        for anchor in sorted(slide_anchors(new_rows[key], exhibits)[0]):
            token, _, section = anchor.partition("#")
            path = resolve(token, new)
            if not path:
                parts.append(f"{anchor}=missing")
            elif nolock:
                parts.append(f"{anchor}={path.stat().st_mtime_ns}:{path.stat().st_size}")
            else:
                parts.append(f"{anchor}={anchor_hash(path, section or None)[0]}@{place(path, new)}")
        parts += per_key.get(key, []) + ["unresolved"] + unresolved_decisions
        return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:10]

    rows = []
    for key, entry in old.items():
        if key not in new_rows:
            rows.append((key, entry["section"], "removed", "no longer in the new slide plan"))
            continue
        row = new_rows[key]
        if entry["refresh"] or refreshed(row, exhibits):
            rows.append((key, row.get("Section", ""), "refreshed", "summarises the deck: rewrite against every slide"))
            continue
        if added and row.get("Section") == "Background":
            rows.append((key, "Background", "refreshed", "the inventory gained an analysis: Background states each "
                         "main question's gap"))
            continue
        reasons, missing = [], []
        for anchor in entry["anchors"]:
            token, _, section = anchor["anchor"].partition("#")
            path = resolve(token, new)
            if not path:
                missing.append(f"{anchor['anchor']} not found")
            elif nolock:
                if since is not None and path.stat().st_mtime > since:
                    reasons.append(f"{anchor['anchor']} modified after the delivered check")
            else:
                digest_now, problem = anchor_hash(path, section or None)
                if problem:
                    missing.append(problem)
                elif digest_now != anchor["sha256"]:
                    reasons.append(f"{anchor['anchor']} changed")
                elif anchor.get("where") and anchor["where"].split(":")[0] != "deck" and place(path, new) != anchor["where"]:
                    reasons.append(f"{anchor['anchor']} now resolves to {place(path, new)}, not {anchor['where']}")
                elif anchor.get("where", "").startswith("deck:") and not place(path, new).startswith("deck:"):
                    reasons.append(f"{anchor['anchor']} now resolves to {place(path, new)}, not the deck folder")
        reasons += [f"{anchor} not hashed at handover" for anchor in entry["unhashed"]]
        now, _ = slide_anchors(row, exhibits)
        if set(now) != {a["anchor"] for a in entry["anchors"]} | set(entry["unhashed"]):
            reasons.append("its source anchors were edited")
        if entry["decisions"] is not None and per_key.get(key, []) != entry["decisions"]:
            reasons.append("a recorded deck decision about it changed")
        if locked["decisions_unresolved"] is not None and unresolved_decisions != locked["decisions_unresolved"]:
            reasons.append("a recorded deck decision with no resolvable slide target changed")
        if nolock:
            reasons.append("no lock: delivered before v2.4, read it")
        section = row.get("Section", "")
        if missing:
            rows.append((key, section, "missing", "; ".join(missing + reasons)))
        elif reasons:
            rows.append((key, section, "check", "; ".join(reasons)))
        else:
            note = "sources unchanged" if entry["anchors"] else "no file anchors"
            if entry["citation_only"]:
                note += "; its citation was not hashed, confirm by hand"
            rows.append((key, section, "carried", note))
    for key, row in new_rows.items():
        if key not in old:
            rows.append((key, row.get("Section", ""), "new", "not in the delivered deck"))
    position = {key: i for i, key in enumerate(new_rows)}
    rows.sort(key=lambda r: position.get(r[0], len(position) + old.get(r[0], {}).get("index", 0)))
    rows = [(key, section, status, digest(key), detail) for key, section, status, detail in rows]
    placed, notes = placement(old, plan, inventory, moves)
    return {"rows": rows, "plan": plan, "new_rows": new_rows, "locked": locked, "nolock": nolock, "added": added,
            "problems": problems, "warnings": warnings, "placement": move_problems + placed, "notes": notes,
            "moves": moves}


def section_and_number(cell):
    """'Results 8' or 'Backup, slide 13' → ('Results', '8'); the number is optional."""
    words = re.findall(r"[\w-]+", cell)
    section = next((s for s in SECTIONS if any(w.casefold() == s.casefold() for w in words)), None)
    number = next((w for w in words if re.fullmatch(r"\d+[a-z]?", w)), None)
    return section, number


def recorded_moves(storyline, old, new_rows):
    """Keys the Update plan's moves table (Key | From | To | Reason) records as moved, after checking each row against
    the delivered and new plans; and a problem for every unrecorded section change."""
    moves, problems = set(), []
    for row in table(storyline, "Update plan", needs=("Key", "From", "To")):
        key = row.get("Key", "")
        if key not in old or key not in new_rows:
            problems.append(f"move of {key}: it must be in the delivered deck and in the new slide plan")
            continue
        (old_section, old_number), (new_section, new_number) = (section_and_number(row.get("From", "")),
                                                                section_and_number(row.get("To", "")))
        delivered_section = "Backup" if old[key]["section"] == "Backup" else old[key]["section"]
        if old_section != delivered_section or (old_number and old_number != old[key]["order"]):
            problems.append(f"move of {key}: From {row.get('From')!r} is not where it was delivered "
                            f"({old[key]['section']} {old[key]['order']})")
        elif new_section != new_rows[key].get("Section") or (new_number and new_number != new_rows[key].get("Order")):
            problems.append(f"move of {key}: To {row.get('To')!r} is not where the slide plan puts it "
                            f"({new_rows[key].get('Section')} {new_rows[key].get('Order')})")
        elif not row.get("Reason", "").strip():
            problems.append(f"move of {key}: give the reason (a storyline rule, or the user's request)")
        else:
            moves.add(key)
    for key, row in new_rows.items():
        if key in old and key not in moves and row.get("Section") != old[key]["section"]:
            problems.append(f"{key} moved from {old[key]['section']} to {row.get('Section')} without a row in the "
                            "Update plan's moves table")
    return moves, problems


def block_of(row, inventory):
    """A Methods or Results slide's analysis: its Analysis tag, else the inventory row that names its key."""
    if row.get("Analysis tag", "").strip():
        return row["Analysis tag"].strip()
    key = key_of(row)
    for i, item in enumerate(inventory, 1):
        if key in re.findall(r"[\w-]+", item.get("Methods key", "") + " " + item.get("Results keys", "")):
            return f"inventory row {i}"
    return None


def placement(old, plan, inventory, moves=frozenset()):
    """Delivered slides keep their relative order. In Methods and in Results each analysis block stays together, a
    new analysis follows the last delivered block and a new slide of a delivered analysis ends its block. Backup
    keeps the storyline's own order rule, so only the relative order of delivered slides is checked there. Slides with
    a recorded move are left out of both checks."""
    problems, notes = [], []
    plan = [row for row in plan if key_of(row) not in moves]
    kept = [key_of(row) for row in plan if key_of(row) in old]
    if kept != sorted(kept, key=lambda key: old[key]["index"]):
        problems.append("delivered slides changed their relative order without a recorded move: "
                        + ", ".join(k for i, k in enumerate(kept) if k != sorted(kept, key=lambda x: old[x]["index"])[i]))
    for section in ("Methods", "Results"):
        sequence = []
        for row in plan:
            if row.get("Section") != section:
                continue
            block = block_of(row, inventory)
            if block is None:
                notes.append(f"{key_of(row)}: no analysis tag or inventory row, so its block was not checked")
                continue
            sequence.append((key_of(row), block))
        runs = [block for i, (_, block) in enumerate(sequence) if i == 0 or sequence[i - 1][1] != block]
        for block in dict.fromkeys(runs):
            if runs.count(block) > 1:
                problems.append(f"{section}: the {block} slides are split; keep each analysis block together")
        delivered_blocks = {block for key, block in sequence if key in old}
        last = max((i for i, (key, block) in enumerate(sequence) if block in delivered_blocks), default=-1)
        for i, (key, block) in enumerate(sequence):
            if key in old:
                continue
            if block not in delivered_blocks and i < last:
                problems.append(f"{section}: new analysis slide {key} sits before a delivered analysis block; a new "
                                "analysis goes after the last block")
            elif block in delivered_blocks and any(k in old and b == block for k, b in sequence[i + 1:]):
                problems.append(f"{section}: new slide {key} sits before a delivered slide of its own block "
                                f"({block}); add it at the end of the block")
    return problems, notes


def print_plan(result):
    if result["nolock"]:
        print(f"No {LOCK} in the delivered folder: every slide that is not refreshed is check, and anchored files "
              "modified after the delivered check are named. Read every check row.\n")
    for problem in result["problems"]:
        print(f"warning: {problem}")
    for warning in result["warnings"]:
        print(f"decision: {warning}")
    if result["problems"] or result["warnings"]:
        print()
    print("| Order | Key | Section | Plan status | Sources digest | Disposition | Reason |")
    print("|---|---|---|---|---|---|---|")
    for key, section, status, digest, detail in result["rows"]:
        order = result["new_rows"][key].get("Order", "") if key in result["new_rows"] else ""
        print(f"| {order} | {key} | {section} | {status} | {digest} | {DEFAULT[status]} | {detail} |")
    if result["added"]:
        print("\nInventory analyses not in the delivered deck:")
        for question, keys in result["added"]:
            print(f"- {question} ({'slides ' + ', '.join(keys) if keys else 'no slide yet'})")
    print("\nPlacement: " + ("new slides sit at the back of their analysis blocks and delivered slides keep their order."
                             if not result["placement"] else "\n" + "\n".join(f"- {p}" for p in result["placement"])))
    for note in result["notes"]:
        print(f"  note: {note}")


def update_plan(args):
    print_plan(compute(args.previous.resolve(), args.new.resolve(), args))
    return 0


def update_start(args):
    previous, new = args.previous.resolve(), args.new.resolve()
    if new.exists():
        raise SystemExit(f"{new} exists: an update starts in a new dated folder")
    locked = json.loads((previous / LOCK).read_text(encoding="utf-8")) if (previous / LOCK).is_file() else None
    anchored = {Path(a["anchor"].partition("#")[0]).name for e in (locked or {"slides": {}})["slides"].values()
                for a in e["anchors"]}
    left = []

    def ignore(directory, names):
        skipped = set(shutil.ignore_patterns(*LEFT_BEHIND)(directory, names))
        # A .pptx stays behind unless a slide anchors it as a source.
        skipped |= {name for name in names if name.lower().endswith(".pptx") and name not in anchored}
        left.extend(os.path.relpath(Path(directory) / name, previous) for name in sorted(skipped))
        return skipped

    shutil.copytree(previous, new, ignore=ignore)
    print(f"copied {previous.name} to {new}; left behind: {', '.join(left) or 'nothing'}\n")
    print_plan(compute(previous, new, args))
    return 0


def update_check(args):
    previous, new = args.previous.resolve(), args.new.resolve()
    result = compute(previous, new, args)
    locked, failures = result["locked"], list(result["problems"])
    if result["nolock"]:
        if not args.previous_check:
            raise SystemExit(f"no {LOCK} in {previous}: pass --previous-check with the delivered check run")
    delivered_run = (args.previous_check.resolve() if args.previous_check
                     else previous / locked["check"]["run"])
    old_slides = None
    if (delivered_run / "check.json").is_file():
        old_deck, _ = check_deck(delivered_run)
        old_slides = list(Presentation(old_deck).slides)
        if result["nolock"]:
            old_plan = table(previous / "storyline.md", "Slide plan")
            if len(old_plan) != len(old_slides):
                raise SystemExit(f"the delivered deck has {len(old_slides)} slides; its slide plan has {len(old_plan)}")
            for key_row, slide in zip(old_plan, old_slides):
                locked["slides"][key_of(key_row)].update(fingerprint(slide))
    deck, _ = check_deck(args.check_run.resolve())
    slides = list(Presentation(deck).slides)
    plan = result["plan"]
    if len(plan) != len(slides):
        raise SystemExit(f"the checked deck has {len(slides)} slides; the slide plan has {len(plan)}")
    update = {row.get("Key", ""): row for row in table(new / "storyline.md", "Update plan", needs=("Key", "Disposition"))}
    if not update:
        raise SystemExit("the new storyline has no '## Update plan' table with Key, Plan status and Disposition")
    status = {key: (state, digest, detail) for key, _, state, digest, detail in result["rows"]}
    old = locked["slides"]
    diffs, notes = [], []
    for key, (state, digest, detail) in status.items():
        row = update.get(key)
        if row is None:
            failures.append(f"{key}: no row in the Update plan (plan status now {state})")
            continue
        disposition = row.get("Disposition", "").strip().casefold()
        recorded = row.get("Plan status", "").strip().casefold()
        if recorded != state:
            failures.append(f"{key}: the Update plan records {recorded or 'no status'}, but the plan is now {state} "
                            f"({detail}); rerun update-plan and settle the row again")
        elif row.get("Sources digest", "").strip() != digest:
            message = (f"{key}: its sources or decisions changed after the row was settled (digest "
                       f"{row.get('Sources digest', '').strip() or 'missing'}, now {digest}); read them, settle the "
                       "row again and paste the new digest")
            # A carried, checked or missing row was settled against those sources; a new or refreshed slide is
            # being rewritten anyway.
            (failures if state in ("carried", "check", "missing") else notes).append(message)
        if state == "removed":
            if disposition != "removed":
                failures.append(f"{key}: no longer in the slide plan, so its disposition is removed")
            continue
        if disposition not in ALLOWED[state]:
            failures.append(f"{key}: disposition {disposition or 'missing'} is not allowed for plan status {state} "
                            f"(use {' or '.join(ALLOWED[state])})")
    for key in update:
        if key not in status:
            failures.append(f"{key}: in the Update plan but neither in the slide plan nor in the delivered deck")
    for row, slide in zip(plan, slides):
        key = key_of(row)
        disposition = update.get(key, {}).get("Disposition", "").strip().casefold()
        if key not in old:
            continue
        if disposition == "carried":
            now = fingerprint(slide)
            if now["slide_sha256"] != old[key].get("slide_sha256"):
                failures.append(f"{key}: carried, but its native text, table, chart or layout differs from the "
                                "delivered slide")
            if now["images"] != old[key].get("images"):
                failures.append(f"{key}: carried, but its images differ from the delivered slide")
        elif old_slides is not None and disposition in ("changed", "refreshed"):
            before, after = readable(old_slides[old[key]["index"]]), readable(slide)
            lines = [line for line in difflib.unified_diff(before, after, lineterm="", n=0)
                     if not line.startswith(("---", "+++", "@@"))]
            if lines:
                diffs.append(f"## {key} ({disposition})\n" + "\n".join(lines))
    failures += result["placement"]
    for block in diffs:
        print(block + "\n")
    for warning in result["warnings"]:
        print(f"decision: {warning}")
    for note in notes:
        print(f"note: {note}")
    if old_slides is None:
        print(f"delivered check run not found at {delivered_run}: no text diff; pass --previous-check to get one\n")
    carried = sum(row.get("Disposition", "").strip().casefold() == "carried" for row in update.values())
    print("update check failures: none" if not failures else "update check failures:\n  " + "\n  ".join(failures))
    print(f"{carried} carried slides compared with the delivered slide of the same key: native text, tables, chart "
          "data and shape geometry (slide numbers left out) and image SHA-256")
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("lock", help="record the delivered deck's sources and slide hashes at handover")
    one.add_argument("folder", type=Path, help="the delivered dated deck folder")
    one.add_argument("--check-run", type=Path, required=True, help="the delivered deck's check run")
    one.add_argument("--storyline", type=Path)
    one.add_argument("--manifest", type=Path)
    one.add_argument("--replace", action="store_true", help="re-lock after a verified post-handover fix")
    one.set_defaults(run=lock)
    start = commands.add_parser("update-start", help="copy the delivered folder to a new one and print the plan")
    start.add_argument("previous", type=Path)
    start.add_argument("new", type=Path)
    start.add_argument("--since", help="without a lock: the delivered check's date, ISO format")
    start.set_defaults(run=update_start)
    two = commands.add_parser("update-plan", help="classify the delivered deck's slides for an update")
    two.add_argument("previous", type=Path, help="the delivered dated deck folder")
    two.add_argument("--new", type=Path, required=True, help="the new dated folder made by update-start")
    two.add_argument("--since", help="without a lock: the delivered check's date, ISO format")
    two.set_defaults(run=update_plan)
    three = commands.add_parser("update-check", help="confirm the Update plan is current and carried slides match")
    three.add_argument("previous", type=Path)
    three.add_argument("new", type=Path)
    three.add_argument("check_run", type=Path, help="the new deck's check run")
    three.add_argument("--previous-check", type=Path, help="the delivered deck's check run, when the lock's is "
                       "elsewhere or there is no lock")
    three.add_argument("--since", help="without a lock: the delivered check's date, ISO format")
    three.set_defaults(run=update_check)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
