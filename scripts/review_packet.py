"""Stage an authorized reviewer packet and its prompt for any reviewer.

Codex and headless Claude get a pinned command (`--run` executes it from the packet folder); any other reviewer
gets the packet and prompt to hand over.
"""
import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from inspect_deck import sha256, slide_plan, verify


REFERENCES = Path(__file__).resolve().parents[1] / "references"
COMMANDS = ("codex", "claude-headless")      # runtimes the launcher can start itself
FRESH = ("first-viewer", "questions", "answers", "weak-claims")   # a new reader every time
CONTEXT_FREE = ("first-viewer", "questions")  # readers that must not see project context
REPORTS = ("questions", "answers", "weak-claims")   # lenses with their own report format
REQUEST = ("storyline", "content", "design", "weak-claims", "answers")   # lenses whose brief quotes the user's request
# Clearing the parent agent session's variables keeps a launch from inside a session from linking to it.
SESSION_VARIABLES = ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID")
CLAUDE = ["env", *(part for name in SESSION_VARIABLES for part in ("-u", name)), "claude", "-p", "--no-session-persistence",
          "--permission-mode", "acceptEdits", "--allowedTools", "Read,Write,Glob"]


INSTRUCTION_FILES = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md")
PROJECT_FILES = (".claude/CLAUDE.md", ".claude/rules")   # project-scoped; the home folder's .claude/ is user-level


def neutral_folder(path):
    """Refuse a reviewer folder inside a git work tree or under project instruction files.

    A reader started there loads that project's instructions (CLAUDE.md, AGENTS.md, rules), which defeats a
    context-free reader. Stage under a neutral scratch root instead, such as $DECK_SCRATCH or $TMPDIR.
    """
    path = Path(path).resolve()
    for folder in (path, *path.parents):
        names = (".git", *INSTRUCTION_FILES, *(() if folder == Path.home().resolve() else PROJECT_FILES))
        found = [name for name in names if (folder / name).exists()]
        if found:
            raise SystemExit(f"reviewer folder {path} sits under {folder}, which holds {', '.join(found)}: a reader "
                             "started there loads that project's instructions. Stage it under a neutral scratch root "
                             "($DECK_SCRATCH, or pass - as the packet to let the launcher make one).")
    return path


def scratch_folder(prefix):
    """A new empty folder under $DECK_SCRATCH, else $TMPDIR, else /tmp."""
    import tempfile
    root = Path(os.environ.get("DECK_SCRATCH") or os.environ.get("TMPDIR") or "/tmp").expanduser()
    root.mkdir(parents=True, exist_ok=True)
    neutral_folder(root)
    return Path(tempfile.mkdtemp(prefix=prefix, dir=root))


def brief_text(lens):
    document = (REFERENCES / "review_brief.md").read_text(encoding="utf-8")
    start = f"<!-- prompt:{lens} -->"
    end = f"<!-- /prompt:{lens} -->"
    if start not in document or end not in document:
        raise SystemExit(f"review_brief.md has no {lens} prompt block")
    return document.split(start, 1)[1].split(end, 1)[0].strip()


def parse_settings(settings):
    if not isinstance(settings, dict):
        raise SystemExit("settings JSON must be an object")
    runtime = settings.get("runtime", "codex")
    if not isinstance(runtime, str) or not runtime.strip():
        raise SystemExit("settings runtime must name the reviewer, for example codex or claude-subagent")
    runtime = runtime.strip()
    if runtime != "codex":
        # claude-headless: the launcher writes a `claude -p` command run from the packet folder. Any other runtime:
        # the launcher stages the packet and prompt and the coordinator hands them over.
        if "config" in settings:
            raise SystemExit("config overrides apply only to the Codex launch")
        extra = {key: settings[key] for key in ("model", "effort") if key in settings}
        if not all(isinstance(value, str) and value.strip() for value in extra.values()):
            raise SystemExit("model and effort, when given, must be non-empty strings")
        return {"runtime": runtime, **extra}
    if not all(isinstance(settings.get(key), str) and settings[key].strip() for key in ("model", "effort")):
        raise SystemExit("Codex settings must name the model and reasoning effort")
    overrides = settings.get("config", [])
    if not isinstance(overrides, list) or not all(
        isinstance(value, str) and "=" in value for value in overrides
    ):
        raise SystemExit("config overrides must be a list of key=value strings")
    reserved = {"model", "model_reasoning_effort", "sandbox_mode"}
    if any(value.split("=", 1)[0].strip() in reserved for value in overrides):
        raise SystemExit("set model and effort directly and keep the read-only launch setting")
    return {"runtime": "codex", "model": settings["model"], "effort": settings["effort"], "config": overrides}


def settings_for(args):
    previous = None
    if args.prior:
        previous = json.loads(args.prior.read_text(encoding="utf-8"))
        if previous["lens"] != args.lens:
            raise SystemExit("use the earlier launch record for the same lens")
    if args.settings:
        settings = parse_settings(json.loads(args.settings.read_text(encoding="utf-8")))
    elif args.reviewer:
        settings = parse_settings({"runtime": args.reviewer})
    else:
        # Records written before the runtime key existed were Codex launches.
        settings = {"runtime": "codex", **previous["settings"]}
    if not previous:
        return settings, None, None
    # New settings with --prior start a fresh reviewer in the same series: the checklist pin and revision carry over.
    return settings, previous.get("design_checklist"), previous["revision"]


def build_date(path):
    """First ISO date in the checklist's opening lines, taken as its build date."""
    try:
        head = path.read_text(encoding="utf-8").splitlines()[:30]
    except (OSError, UnicodeError):
        return None
    found = re.search(r"\b(?:19|20)\d{2}-[01]\d-[0-3]\d\b", "\n".join(head))
    return found.group() if found else None


def design_checklist(args, previous):
    """The bundled checklist, always staged and sufficient for a design pass, plus an optional external design
    checklist named by DECK_DESIGN_CHECKLIST or the one-line pointer file design_checklist_path, staged in addition
    when it exists. The older names DESIGN_KB and design_kb_path are still read."""
    bundled = REFERENCES / "design_checklist.md"
    checklist = {"kind": "bundled", "file": bundled.name, "version": f"sha256:{sha256(bundled)}",
                 "sha256": sha256(bundled)}
    configured = os.environ.get("DECK_DESIGN_CHECKLIST") or os.environ.get("DESIGN_KB")
    home = Path(os.environ.get("PROGRESS_DECK_HOME") or Path.home() / ".local/share/progress-deck").expanduser()
    for pointer in (home / "design_checklist_path", home / "design_kb_path"):
        if configured:
            break
        try:
            lines = pointer.read_text(encoding="utf-8").strip().splitlines()
        except (OSError, UnicodeError):
            lines = []
        configured = lines[0].strip() if len(lines) == 1 else None
    path = Path(configured).expanduser().resolve() if configured else None
    try:
        checksum = sha256(path) if path and path.is_file() else None
    except OSError:
        checksum = None
    paths = [(bundled, "design-checklist.md")]
    if checksum:
        if args.design_sha256 and checksum != args.design_sha256.lower():
            raise SystemExit("the external design checklist does not match --design-sha256")
        version = args.design_version
        old_extra = (previous or {}).get("external")
        if not version and old_extra:
            version = old_extra["version"]
        checklist["external"] = {"file": path.name, "version": version or f"sha256:{checksum}", "sha256": checksum,
                                 "build_date": build_date(path)}
        paths.append((path, "design-checklist-external.md"))
    elif args.design_sha256:
        raise SystemExit("--design-sha256 names an external design checklist, but none is configured or readable")
    if previous and (previous.get("sha256") != checklist["sha256"] or
                     (previous.get("external") or {}).get("sha256") != (checklist.get("external") or {}).get("sha256")):
        raise SystemExit("the design checklist changed; restore the pinned checklist for this lens or start a new "
                         "design review series")
    return paths, checklist


def approved_inputs(args, previous_checklist, previous_revision, revision):
    files = []
    checklist = None
    if args.storyline:
        files.append((args.storyline, "storyline.md"))
    if args.manifest:
        files.append((args.manifest, "figure_manifest.md"))
    if args.lens == "design":
        paths, checklist = design_checklist(args, previous_checklist)
        files.extend(paths)
    if args.lens == "storyline":
        # The storyline prompt applies the planning checks P1 to P3 of the bundled checklist.
        files.append((REFERENCES / "design_checklist.md", "design-checklist.md"))
    if args.lens in ("storyline", "design"):
        # Both prompts judge the Role column and density against the role guides.
        files.append((REFERENCES / "slide_roles.md", "slide_roles.md"))
    if args.lens == "answers":
        files.append((args.questions, "questions.md"))
    if args.lens in ("storyline", "content", "answers", "weak-claims") and not args.evidence:
        raise SystemExit(f"{args.lens} review requires independently checkable --evidence")
    if args.lens == "content" and previous_revision and previous_revision != revision and not args.prior_scope:
        raise SystemExit("content review on a changed render requires --prior-scope")
    if args.prior_scope:
        files.append((args.prior_scope, "prior-scope.md"))
    files.extend((path, path.name) for path in args.evidence)
    if args.lens == "design" and args.check_run:
        files.extend(check_support(args.check_run))
    names = [name for _, name in files]
    if len(names) != len(set(names)) or any(name.startswith("slide-") for name in names):
        raise SystemExit("use distinct packet filenames other than the reserved slide-* names")
    resolved = [path.resolve() for path, _ in files]
    if len(resolved) != len(set(resolved)):
        raise SystemExit("each packet input must be a distinct file")
    for path, _ in files:
        if not path.is_file() or not path.stat().st_size:
            raise SystemExit(f"approved packet input is missing or empty: {path}")
    return files, checklist


DESIGN_SUPPORT = (("slide_text", "deck-text.md"), ("theme", "deck-theme.txt"), ("render_layout", "render-layout.txt"))


def check_support(run):
    """The check run's native slide text, text styles and layout report, staged for the design reviewer from round
    1 so its word, alt-text, font-size and colour checks need not stay pending. Hashes recorded in check.json bind
    them to the check identity."""
    record = json.loads((run / "check.json").read_text(encoding="utf-8"))
    files = []
    for key, name in DESIGN_SUPPORT:
        entry = record.get(key)
        if not entry:
            print(f"design packet: the check record has no {name}; rerun the check with this skill version to stage it")
            continue
        if sha256(run / entry["file"]) != entry["sha256"]:
            raise SystemExit(f"{entry['file']} changed since the check: rerun the check")
        files.append((run / entry["file"], name))
    return files


def image_line(images):
    if not images:
        return None
    names = [image["file"] for image in images]
    numbers = [int(name[6:8]) for name in names]
    consecutive = numbers == list(range(numbers[0], numbers[0] + len(numbers)))
    span = names[0] if len(names) == 1 else f"{names[0]} to {names[-1]}" if consecutive else ", ".join(names)
    return f"The slides are the images {span} in this folder. Read them in that order."


def checklist_lines(checklist):
    lines = [f"Checklist: design-checklist.md, the skill's design checklist (sha256 {checklist['sha256']})."]
    extra = checklist.get("external")
    if extra:
        date = extra.get("build_date") or "not stated in the file"
        lines.append(f"Also apply the external design checklist staged as design-checklist-external.md (source file "
                     f"{extra['file']}, build date {date}, version {extra['version']}, sha256 {extra['sha256']}); "
                     "its findings count like any other. Record its file, date and sha256 in the report.")
    return lines


def prompt_for(args, files, identity, checklist, settings, packet, images):
    text = brief_text(args.lens)
    if args.lens == "questions":
        fields = [field.strip() for field in args.fields.split(";") if field.strip()]
        text = text.replace("<fields>", "; ".join(fields))
    handover = settings["runtime"] != "codex"
    folder = (f"Your working folder is {packet}. Open nothing outside it. Change no file in it; if you write a "
              "file, write it only inside its out/ folder. Your reply is the report.") if handover else None
    if args.lens == "first-viewer":
        text = text.replace("<audience>", args.audience)
        if getattr(args, "slides", None):
            # A pass on the slides a post-cap fix changed: a retell from a few slides would only measure the subset.
            parts = text.split("\n\n")
            kept = [part for part in parts if not part.startswith(("Then retell", "Start the report"))]
            if len(parts) - len(kept) != 2:
                raise SystemExit("first-viewer brief changed: update the --slides edit in review_packet.py")
            kept += ["These are only the slides changed since the last review; skip the retell. Start the report "
                     "with the number of stuck slides and the number of “cannot tell” slides. Count each stuck slide "
                     "as Important."]
            if args.context_slides:
                shown = ", ".join(str(number) for number in args.context_slides)
                many = len(args.context_slides) > 1
                kept.append(f"{'Slides' if many else 'Slide'} {shown} {'are' if many else 'is'} included only because "
                            f"{'they introduce' if many else 'it introduces'} terms the changed slides use. Read "
                            f"{'them' if many else 'it'} first for those terms and write no row for "
                            f"{'them' if many else 'it'}.")
            text = "\n\n".join(kept)
        prompt = [text]
        if handover:
            prompt += [folder, image_line(images)]
        return "\n\n".join(prompt) + "\n"
    if args.lens == "questions":
        prompt = [text] + ([folder, image_line(images)] if handover else [])
        return "\n\n".join(prompt) + "\n"
    prompt = [text, "Read only the staged packet files and any attached current slide images."]
    if args.request:
        quoted = "\n".join("> " + line if line.strip() else ">" for line in
                           args.request.read_text(encoding="utf-8").strip().splitlines())
        withheld = (" These are the parts cleared for this review; other parts were withheld from this packet."
                    if args.request_partial else "")
        prompt.insert(0, f"The user's request for this deck, quoted verbatim.{withheld}\n\n{quoted}")
    if handover:
        prompt.append(folder)
        if images:
            prompt.append(image_line(images))
    prompt += ["Packet files: " + ", ".join(name for _, name in files), f"Revision: {identity}"]
    if checklist:
        prompt.extend(checklist_lines(checklist))
    elif args.lens == "storyline":
        prompt.append("design-checklist.md holds the planning checks P1 to P3 that this review applies.")
    if args.lens in ("storyline", "design"):
        prompt.append("slide_roles.md holds the slide roles, each type's word guide and the pacing rules; deck-text.md "
                      "gives each main slide's role, type and guide in its header." if args.lens == "design" else
                      "slide_roles.md holds the slide roles, each type's word guide and the pacing rules.")
    if args.lens not in REPORTS:
        prompt.append(brief_text("report"))
    return "\n\n".join(prompt) + "\n"


def claude_args(settings):
    """Headless Claude from the packet folder: no project instructions, memory or git status of the study repo."""
    command = list(CLAUDE)
    if settings.get("model"):
        command.extend(["--model", settings["model"]])
    return command + ["--"]


def launch_args(settings, packet, resumable_session, images):
    command = ["codex", "exec", "--sandbox", "read-only", "--cd", str(packet)]
    if resumable_session:
        command.append("resume")
    command.extend(["--json", "--ignore-user-config", "--skip-git-repo-check",
                    "--model", settings["model"], "-c",
                    "model_reasoning_effort=" + json.dumps(settings["effort"])])
    for override in settings["config"]:
        command.extend(["-c", override])
    for image in images:
        command.extend(["--image", image["file"]])
    command.append("--")
    if resumable_session:
        command.append(resumable_session)
    return command + ["-"]


def approved_main(plan):
    """Main-slide count and last main title from the approved Slide plan."""
    rows = slide_plan(plan)
    sections = [section for section, _ in rows]
    titles = [title for _, title in rows]
    backup = [index for index, kind in enumerate(sections) if kind in ("Backup divider", "Backup")]
    if not backup:
        return len(titles), titles[-1]
    boundary = backup[0]
    if (boundary == 0 or boundary == len(titles) - 1 or sections[boundary] != "Backup divider"
            or any(kind != "Backup" for kind in sections[boundary + 1:])):
        raise SystemExit("approved Slide plan requires one standalone divider before any Backup slides")
    return boundary, titles[boundary - 1]


def stage(args):
    if str(args.packet) == "-":
        packet = scratch_folder("packet.")
        print(f"packet: {packet}", flush=True)
    else:
        packet = neutral_folder(args.packet)
    record_path = args.record.resolve()
    prompt_path = record_path.with_suffix(".prompt.txt")
    events_path = record_path.with_suffix(".events.jsonl")
    report_path = record_path.with_suffix(".report.md")
    outputs = (record_path, prompt_path, events_path, report_path)
    if any(path.is_relative_to(packet) for path in outputs):
        raise SystemExit("keep the launch record, prompt, events and report outside the reviewer packet")
    if any(path.exists() for path in outputs):
        raise SystemExit("use a new launch record for this round")
    if packet.exists() and any(packet.iterdir()):
        raise SystemExit("use an empty reviewer packet directory")
    brief_text(args.lens)  # fail before staging when the lens prompt is missing
    settings, previous_checklist, previous_revision = settings_for(args)
    runtime = settings["runtime"]
    if args.run and runtime not in COMMANDS:
        raise SystemExit("--run launches Codex or headless Claude only; hand the staged packet and prompt to the named reviewer")
    if args.resume and runtime == "claude-headless":
        raise SystemExit("headless Claude runs keep no session; continue a lens with Codex or a Claude subagent")
    identity_path = args.check_run / "check.json" if args.check_run else args.storyline
    identity = sha256(identity_path) if identity_path.is_file() else None
    if identity is None:
        raise SystemExit(f"missing review revision: {identity_path}")
    files, checklist = approved_inputs(args, previous_checklist, previous_revision, identity)
    images = []
    if args.check_run:
        expected_main = approved_main(args.slide_plan) if args.slide_plan else None
        identity_record, verified_identity = verify(args.check_run.resolve(), packet, expected_main=expected_main)
        if verified_identity != identity:
            raise SystemExit("the check identity changed while staging the packet")
        images = identity_record["images"]
        if args.slides:
            # A short pass on the slides a post-cap fix changed: the other main-slide images leave the packet.
            keep = {f"slide-{number:02d}.png" for number in args.slides + (args.context_slides or [])}
            if not keep <= {image["file"] for image in images}:
                raise SystemExit("--slides names a slide that is not a staged main slide")
            for image in images:
                if image["file"] not in keep:
                    (packet / image["file"]).unlink()
            images = [image for image in images if image["file"] in keep]
    else:
        packet.mkdir(parents=True, exist_ok=True)
    packet_files = list(images)
    for source, name in files:
        digest = sha256(source)
        target = packet / name
        shutil.copyfile(source, target)
        if sha256(target) != digest:
            raise SystemExit(f"packet copy differs from approved input: {name}")
        if checklist and ((name == "design-checklist.md" and digest != checklist["sha256"]) or (
                name == "design-checklist-external.md" and digest != checklist["external"]["sha256"])):
            raise SystemExit("the selected design checklist changed while staging the packet")
        packet_files.append({"file": name, "sha256": digest})
    if not args.check_run and sha256(packet / "storyline.md") != identity:
        raise SystemExit("the storyline changed while staging the packet")
    prompt = prompt_for(args, files, identity, checklist, settings, packet, images)
    codex = runtime == "codex"
    command = (launch_args(settings, packet, args.resume, images) if codex
               else claude_args(settings) if runtime == "claude-headless" else None)
    record_path.parent.mkdir(parents=True, exist_ok=True)
    prompt_path.write_text(prompt, encoding="utf-8")
    record = {"lens": args.lens, "revision": identity, "settings": settings,
              "cwd": str(packet), "argv": command, "prompt": str(prompt_path),
              "packet_files": packet_files, "prompt_sha256": sha256(prompt_path)}
    if codex:
        record["events"] = str(events_path)
    else:
        record["report"] = str(report_path)
        if args.resume:
            record["resume"] = args.resume
    if getattr(args, "slides", None):
        record["slides"] = args.slides
        if args.context_slides:
            record["context_slides"] = args.context_slides
    if args.request:
        record["request"] = {"file": str(args.request), "sha256": sha256(args.request), "partial": args.request_partial}
    elif args.lens in REQUEST:
        record["request"] = {"file": None, "reason": args.no_request.strip()}
        print(f"note: no --request ({record['request']['reason']}); this brief quotes no user request.", flush=True)
    if checklist:
        record["design_checklist"] = checklist
    record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    if not codex:
        (packet / "out").mkdir()   # the only place a handed-over reader may write
    if runtime == "claude-headless":
        print(f"(cd {shlex.quote(str(packet))} && {shlex.join(command)} "
              f"\"$(cat {shlex.quote(str(prompt_path))})\" > {shlex.quote(str(report_path))})", flush=True)
        print("If an agent session refuses this launch, run the command above in a plain terminal; then run "
              f"deck.sh review check-packet {shlex.quote(str(record_path))}", flush=True)
        if args.run:
            with report_path.open("x") as report:
                code = subprocess.run(command + [prompt], cwd=packet, stdout=report).returncode
            check_packet(record_path)
            return code
        return 0
    if not codex:
        continued = f"continue reviewer {args.resume}" if args.resume else "start a fresh reviewer"
        lines = [f"staged {args.lens} packet for {runtime} ({continued})",
                 f"  packet folder: {packet}", f"  prompt: {prompt_path}"]
        if images:
            lines.append(f"  slide images in order: {len(images)}")
        lines.append(f"  save the reviewer's reply verbatim as: {report_path}")
        if args.lens in CONTEXT_FREE:
            lines.append("  note: an in-session subagent sees the session's project instructions and memory, so it is "
                         "not context-free; prefer --reviewer claude-headless or Codex, or record "
                         "'reader had session context' in the handover")
        print("\n".join(lines), flush=True)
        return 0
    print(f"(cd {shlex.quote(str(packet))} && {shlex.join(command)} "
          f"< {shlex.quote(str(prompt_path))} > {shlex.quote(str(events_path))})", flush=True)
    if args.run:
        with prompt_path.open() as prompt, events_path.open("x") as events:
            return subprocess.run(command, cwd=packet, stdin=prompt, stdout=events).returncode
    return 0


def check_packet(record_path):
    """Re-hash the staged inputs after a run: a reader may write only inside out/."""
    record = json.loads(Path(record_path).read_text(encoding="utf-8"))
    packet = Path(record["cwd"])
    changed = [item["file"] for item in record["packet_files"]
               if not (packet / item["file"]).is_file() or sha256(packet / item["file"]) != item["sha256"]]
    staged = {item["file"] for item in record["packet_files"]} | {"out"}
    # Headless Claude creates an empty .claude/ (sometimes with an empty .cc-writes/) in its working folder.
    # It is ignored while it holds no file; a file inside it counts as a change.
    extra = sorted(path.name for path in packet.iterdir() if path.name not in staged
                   and not (path.name == ".claude" and path.is_dir()
                            and not any(item.is_file() or item.is_symlink() for item in path.rglob("*"))))
    if changed or extra:
        raise SystemExit(f"packet changed during the review: changed {changed or 'none'}, new outside out/ {extra or 'none'}")
    print(f"packet unchanged: {len(record['packet_files'])} staged files verified in {packet}")
    return 0


def main():
    if sys.argv[1:2] == ["check-packet"]:
        if len(sys.argv) != 3:
            raise SystemExit("usage: deck.sh review check-packet <launch-record.json>")
        return check_packet(sys.argv[2])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lens", choices=["storyline", "content", "design", "first-viewer", "questions",
                                         "answers", "weak-claims"])
    for name in ("packet", "record"):
        parser.add_argument(name, type=Path)
    settings = parser.add_mutually_exclusive_group()
    settings.add_argument("--settings", type=Path, help="JSON with runtime (default codex), model, effort, config")
    settings.add_argument("--reviewer", help="a non-Codex reviewer without a settings file: claude-headless, "
                          "claude-subagent or another name")
    parser.add_argument("--prior", type=Path, help="earlier launch record of the same lens")
    parser.add_argument("--resume", help="session or agent ID of the reviewer to continue")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--check-run", type=Path)
    parser.add_argument("--storyline", type=Path)
    parser.add_argument("--slide-plan", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--prior-scope", type=Path)
    parser.add_argument("--evidence", type=Path, action="append", default=[])
    parser.add_argument("--audience")
    parser.add_argument("--slides", type=lambda text: sorted({int(part) for part in text.split(",") if part.strip()}),
                        help="first-viewer only: the changed main slides, such as 3,7,9, for a pass after a post-cap fix")
    parser.add_argument("--context-slides", type=lambda text: sorted({int(part) for part in text.split(",") if part.strip()}),
                        help="with --slides: earlier main slides that define the changed slides' terms, staged as context")
    parser.add_argument("--fields", help="questions lens: two or three senior-reviewer fields separated by ;")
    parser.add_argument("--questions", type=Path, help="answers lens: the saved questions report")
    parser.add_argument("--request", type=Path, help="the user's request, verbatim, as cleared for this reviewer; "
                        "quoted at the top of the storyline, content, design, weak-claims and answers briefs")
    parser.add_argument("--no-request", metavar="REASON",
                        help="stage a storyline, content, design, weak-claims or answers brief without the user's "
                        "request; the reason is recorded")
    parser.add_argument("--request-partial", action="store_true",
                        help="the request file holds only the cleared parts; the brief says others were withheld")
    parser.add_argument("--design-version")
    parser.add_argument("--design-sha256")
    args = parser.parse_args()
    if not (args.settings or args.reviewer or args.prior):
        parser.error("provide --settings, --reviewer or --prior")
    if args.resume and (not args.prior or args.lens in FRESH):
        parser.error("resuming requires an earlier launch record and a reusable lens")
    if args.resume and (args.settings or args.reviewer):
        parser.error("a resumed reviewer keeps the settings recorded in --prior; drop --settings and --reviewer, "
                     "or omit --resume to start a fresh reviewer with new settings")
    if (args.lens == "storyline") != (args.check_run is None):
        parser.error("rendered lenses require --check-run; storyline review uses its own revision")
    if (args.lens in ("storyline", "content")) != bool(args.storyline):
        parser.error("provide --storyline only for storyline and content reviews")
    if (args.lens == "content") != bool(args.manifest):
        parser.error("provide --manifest only for content review")
    if args.lens == "questions" and args.audience:
        parser.error("the questions lens takes --fields (two or three reviewer fields), not --audience")
    if (args.lens == "first-viewer") != bool(args.audience and args.audience.strip()):
        parser.error("provide a neutral --audience only for first-viewer review")
    if args.lens in CONTEXT_FREE and not args.slide_plan:
        parser.error(f"{args.lens} staging needs the coordinator's approved --slide-plan")
    if args.slide_plan and args.lens not in FRESH:
        parser.error("provide --slide-plan only for first-viewer, questions, answers or weak-claims staging")
    if args.lens in CONTEXT_FREE and args.evidence:
        parser.error(f"{args.lens} staging takes slide images only; documents go to the answers lens")
    fields = [field for field in (args.fields or "").split(";") if field.strip()]
    if (args.lens == "questions") != bool(fields) or (fields and not 2 <= len(fields) <= 3):
        parser.error("provide two or three --fields, separated by ;, only for the questions lens")
    if (args.lens == "answers") != bool(args.questions):
        parser.error("provide --questions, the saved questions report, only for the answers lens")
    if args.context_slides and not args.slides:
        parser.error("--context-slides adds the slides that define the changed slides' terms to a --slides pass")
    if args.slides and args.context_slides and set(args.slides) & set(args.context_slides):
        parser.error("a slide is either changed (--slides) or context (--context-slides), not both")
    if args.slides and args.lens != "first-viewer":
        parser.error("provide --slides only for a first-viewer pass on changed slides")
    if args.request and args.lens not in REQUEST:
        parser.error("the first viewer and the likely-questions reader never get the user's request")
    if args.lens in REQUEST and not args.request and not (args.no_request or "").strip():
        parser.error(f"the {args.lens} brief quotes the user's request: pass --request FILE (cleared for this "
                     "reviewer), or --no-request REASON")
    if args.request and args.no_request:
        parser.error("give --request or --no-request, not both")
    if args.no_request and args.lens not in REQUEST:
        parser.error("--no-request applies only to lenses that quote the request")
    if args.request_partial and not args.request:
        parser.error("--request-partial describes a --request file")
    if args.request and (not args.request.is_file() or not args.request.read_text(encoding="utf-8").strip()):
        parser.error(f"request file is missing or empty: {args.request}")
    if args.prior_scope and args.lens != "content":
        parser.error("provide --prior-scope only for content review")
    if (args.design_version or args.design_sha256) and args.lens != "design":
        parser.error("provide checklist version and hash only for design review")
    if args.design_sha256 and not re.fullmatch(r"[0-9a-fA-F]{64}", args.design_sha256):
        parser.error("--design-sha256 expects a SHA-256 hex digest")
    return stage(args)


if __name__ == "__main__":
    raise SystemExit(main())
