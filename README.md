# progress-deck v2

Build a research progress PowerPoint from a reviewed storyline. Each main content slide has a clinical claim, up to two exhibits and a source block. R produces quantitative exhibits and draws concepts by default. When a PaperBanana host is configured, the overview also gets a PaperBanana candidate, kept only if it passes size and word checks and blind readers in both orders prefer it (`deck.sh concept`). Content and Design KB reviews establish evidence and design fidelity. A fresh first viewer checks the main slides in every round. The review launcher stages the same packet and prompt for any reviewer: Codex, headless Claude, a Claude subagent or a person. `deck.sh titles` measures the storyline's titles before review, `deck.sh diff` lists changed slide text between two checks, and `deck.sh build` refuses to overwrite an existing deck unless given `--force`.

Start with [SKILL.md](SKILL.md). The [workflow](references/workflow.md) covers the dated project folder, R exports and library API. The [review briefs](references/review_brief.md) and [render checks](references/render_checks.md) cover verification.

## Set up on macOS or Linux

```bash
git clone https://github.com/rxcodelab/progress-deck.git ~/.claude/skills/progress-deck
bash ~/.claude/skills/progress-deck/scripts/setup.sh
```

Use the checkout as a skill or run the commands directly. Setup installs Node packages under `~/.local/share/progress-deck`, overridable with `PROGRESS_DECK_HOME`. It verifies uv's Python runtime and the required R packages. On macOS it uses the installed LibreOffice app or a renderer you specify with `DECK_SOFFICE`. On Linux x86-64 or aarch64 it can unpack LibreOffice in the runtime directory without sudo. Use `SKIP_LIBREOFFICE=1` to skip LibreOffice setup or `LO_TARBALL` on Linux to supply the archive. If no renderer is available, use `deck.sh check --inspection-only` while rendering is pending.

## Design checklist

The launcher checks `DESIGN_KB` first, then the one-line path in `$PROGRESS_DECK_HOME/design_kb_path` when that variable is unset. The default `PROGRESS_DECK_HOME` is `$HOME/.local/share/progress-deck`. If the selected file is unavailable, the bundled checks provide feedback only. They do not satisfy the design pass.

```bash
runtime="${PROGRESS_DECK_HOME:-$HOME/.local/share/progress-deck}"
mkdir -p "$runtime"
printf '%s\n' "$CHECKLIST_FILE" > "$runtime/design_kb_path"
shasum -a 256 "$CHECKLIST_FILE"
```

Use an absolute checklist path. Pin its SHA-256 for the review series and pass it as `--design-sha256` to `deck.sh review design` to verify the selected checklist before staging. Keep the pointer outside the public repo.

## Run the synthetic example

Use the [recovery walkthrough](examples/recovery/README.md). It shows the storyline, manifest, R source, full slide sequence, check commands and review handover. The example uses two identical-size plotting canvases with different PNG densities to exercise the common physical scale.

`deck.sh check` reads the saved code and banned-phrase files and the storyline's slide plan, enforces measured main-slide limits, section labels, title width and reveal outlines, and requires a fresh matching render. It writes `check.json`, which reviews stage from, only when every check passes. LibreOffice does not start inside a sandboxed agent, so run the rendered check outside the sandbox. The check uses the warm uv cache offline when it can. Its output folder retains the checked PowerPoint, PDF, slide PNGs, main-slide contact sheets, text-layout diagnostics, wording policy and hashes. Use `--config-dir` when the lists are stored separately from the export. `deck.sh verify` checks that artifact set before staging or handover. See [render checks](references/render_checks.md) for renderer selection and inspection-only mode.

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
