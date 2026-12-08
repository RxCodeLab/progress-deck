# progress-deck v2

Build a research progress PowerPoint from a reviewed storyline. Each main content slide has a clinical claim, up to two exhibits and a source block. R produces quantitative exhibits and draws concepts by default. When a PaperBanana host is configured, the overview also gets a PaperBanana candidate, kept only if it passes size and word checks and blind readers in both orders prefer it (`deck.sh concept`). Content and design reviews establish evidence and design fidelity. A fresh first viewer checks the main slides in every round. The review launcher stages the same packet and prompt for any reviewer: Codex, headless Claude, a Claude subagent or a person. The next deck of a project continues the last delivered one: `deck.sh lock` records each slide's sources at handover, `deck.sh update-start` and `update-plan` list which slides carry over unchanged, which to check, which are new and which summary slides to refresh, and `deck.sh update-check` confirms the carried slides are identical. `deck.sh titles` measures the storyline's titles and lists runs of slides in the same exhibit form before review, `deck.sh diff` lists changed slide text between two checks, and `deck.sh build` refuses to overwrite an existing deck unless given `--force`.

Start with [SKILL.md](SKILL.md). The [workflow](references/workflow.md) covers the dated project folder, R exports and library API. The [review briefs](references/review_brief.md) and [render checks](references/render_checks.md) cover verification.

## Set up on macOS or Linux

```bash
git clone https://github.com/rxcodelab/progress-deck.git ~/.claude/skills/progress-deck
bash ~/.claude/skills/progress-deck/scripts/setup.sh
```

Use the checkout as a skill or run the commands directly. Setup installs Node packages under `~/.local/share/progress-deck`, overridable with `PROGRESS_DECK_HOME`. It verifies uv's Python runtime and the required R packages. On macOS it uses the installed LibreOffice app or a renderer you specify with `DECK_SOFFICE`. On Linux x86-64 or aarch64 it can unpack LibreOffice in the runtime directory without sudo. Use `SKIP_LIBREOFFICE=1` to skip LibreOffice setup or `LO_TARBALL` on Linux to supply the archive. If no renderer is available, use `deck.sh check --inspection-only` while rendering is pending.

## Dependencies

`scripts/setup.sh` checks each of these and says what works differently when an optional one is missing.

| Dependency | Used for | Without it |
|---|---|---|
| Node 20.9 or later with pptxgenjs and sharp | Deck assembly and image loading | Required; no fallback. |
| uv with Python 3.12, python-pptx and pypdfium2 | Checks, review staging, update mode | Required. The first run fetches packages from the package index, which agent sandboxes usually block; later runs use the warm cache offline. |
| R with ggplot2 3.5 or later, ragg, gridExtra, gtable and survival | Every quantitative exhibit, table and diagram | Required; exhibits are drawn in R by rule. |
| `realpath` | Path resolution in `deck.sh` | Required (coreutils). |
| LibreOffice (`soffice`, or `DECK_SOFFICE`) | The required render: PDF, slide PNGs, layout report | `--inspection-only` runs the structural checks, but writes no rendered record, so no review can stage. It does not start inside an agent sandbox: run the rendered check from a shell outside it. |
| A shell outside the agent sandbox, with network access | Rendering, headless reviewer launches, reviewer endpoints, first package fetch | Staging works offline; renders and launches wait, and the handover state is Blocked if none is available. |
| Arial or a metric-compatible face (Liberation Sans, Arimo), found through fontconfig or the usual font folders; a Hangul face for Korean decks | Title-width measurement and render fidelity | The width check warns “not measured” and the render decides. |
| An OCR engine: `tesseract` on `PATH`, or any command in `DECK_OCR` that prints the text of the image path appended to it | The label scan of images the skill did not draw (concept images from an image model, third-party figures) | The check lists those images in `images-to-read.txt`; read each against the code and banned-phrase lists and record that the scan was visual. Images drawn by the R helpers need no OCR. |
| git | `git check-ignore` and `git ls-files` checks on restricted folders | Do those checks by hand. |
| A context-free reader: the `claude` CLI run headless, the Codex CLI, or a person | First viewer and likely-questions reader | An in-session subagent carries session context and must be recorded as such. |
| An image-capable reviewer | Every lens that reads rendered slides | A person can review the staged packet. |
| lxml and defusedxml with the `pptx` skill's validator | Optional Office-package validation | Skipped. |
| NumPy and SciPy | `deck.sh concept` (PaperBanana comparison) | Fetched on first use. |
| A PaperBanana host (`PAPERBANANA_DIR`) | Overview candidate and blind comparison | Concept figures stay on the R route. |
| An external design checklist | Adds a house style to the design review | The bundled checklist carries the design pass. |
| A scratch folder outside every project checkout (`DECK_SCRATCH`, else `TMPDIR`) | Review and comparison packets made with `-` | Packets go under `TMPDIR`, else `/tmp`; pass a neutral empty folder instead. |
| Access to DOI and PubMed records | Verifying each citation before it reaches a slide | Verify from the publisher's page by hand; the check lints citation format only. |
| Disk space | Each rendered check folder keeps the deck, PDF and one PNG per slide, about 0.2 MB a slide | Delete failed check folders that no review or handover cites. |

Code lists that leave the deck go to a CSV or spreadsheet; any spreadsheet tool works. The plain-prose pass is a read by the builder and needs no tool.

## Design checklist

The design review uses the bundled checklist in `references/design_checklist.md`, which is complete for a design pass. An optional external design checklist, such as a house style guide, can be added: the launcher reads its path from `DECK_DESIGN_CHECKLIST`, else from the one-line file `$PROGRESS_DECK_HOME/design_checklist_path` (default `PROGRESS_DECK_HOME` is `$HOME/.local/share/progress-deck`), and stages it beside the bundled one. The older names `DESIGN_KB` and `design_kb_path` are still read. Its findings count like any other. Without it nothing changes. A design review series started under v2.3 is refused on resume, because the staged checklist changed; start a new series.

```bash
runtime="${PROGRESS_DECK_HOME:-$HOME/.local/share/progress-deck}"
mkdir -p "$runtime"
printf '%s\n' "$CHECKLIST_FILE" > "$runtime/design_checklist_path"
shasum -a 256 "$CHECKLIST_FILE"
```

Use an absolute path. Pin the external checklist's SHA-256 for the review series and pass it as `--design-sha256` to `deck.sh review design` to verify it before staging. Keep the pointer outside the public repo.

## Run the synthetic example

Use the [recovery walkthrough](examples/recovery/README.md). It shows the storyline, manifest, R source, full slide sequence, check commands and review handover. The example uses two identical-size plotting canvases with different PNG densities to exercise the common physical scale.

`deck.sh check` reads the saved code and banned-phrase files and the storyline's slide plan, enforces measured main-slide limits, section labels, title width (Backup included) and reveal outlines, applies the code and banned-phrase lists to text drawn inside images, alt text and speaker notes as well as native text, counts words drawn in images toward each slide's role guide, fails a main slide with no role, warns on the skill's own working identifiers on slides, and requires a fresh matching render. It writes `check.json`, which reviews stage from, only when every check passes. LibreOffice does not start inside a sandboxed agent, so run the rendered check outside the sandbox. The check uses the warm uv cache offline when it can. Its output folder retains the checked PowerPoint, PDF, slide PNGs, main-slide contact sheets, text-layout diagnostics, wording policy and hashes. Use `--config-dir` when the lists are stored separately from the export. `deck.sh verify` checks that artifact set before staging or handover. See [render checks](references/render_checks.md) for renderer selection and inspection-only mode.

## Licence

MIT (see `LICENSE`). Third-party software is not included in this repository. `setup.sh` downloads it from its official sources, and each package keeps its own licence:

| Software | Licence |
|---|---|
| pptxgenjs | MIT |
| sharp | Apache-2.0 (the libvips binaries it downloads are LGPL-3.0) |
| LibreOffice | MPL-2.0 |
| python-pptx | MIT |
| pypdfium2 | Apache-2.0 or BSD-3-Clause (PDFium: BSD-3-Clause) |
| ggplot2, ragg, gtable | MIT |
| NumPy, SciPy (concept-figure tools) | BSD-3-Clause |
| gridExtra | GPL-2 or later |
| survival | LGPL-2 or later |

`deck.sh check` also runs the validator from Anthropic's `pptx` skill when it finds that skill under `~/.claude/skills/` (or at `PPTX_VALIDATOR`). That validator is proprietary and is not part of this repository.
