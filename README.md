# progress-deck

Build a research PowerPoint around a paper-ordered storyline, a slide content contract and tested visual forms. Start with [SKILL.md](SKILL.md). The [kit guide](lib/README.md) covers editing, previewing and checking slides.

## Setup

```bash
bash scripts/setup.sh
```

The kit uses Node and PptxGenJS. LibreOffice renders slides. uv supplies the Python packages for the checker. Set `PROGRESS_DECK_HOME` to choose the runtime location. Set `CHECK_R_TEMPLATES=1` for the optional R template setup check. Configure the local `paperbanana_sub` launcher as described in [overview figure](references/overview_figure.md).

## Try it

The [synthetic examples](examples/README.md) exercise kit and checker features.

```bash
scripts/deck.sh build --run-parent examples/v4/out examples/v4/build.js
# Set RUN to the directory printed with the PowerPoint paths.
scripts/deck.sh check "$RUN/progress.pptx" --outline examples/v4/progress.outline.json
scripts/deck.sh check "$RUN/seminar.pptx" --outline examples/v4/seminar.outline.json
scripts/deck.sh test-check
scripts/deck.sh test-templates
scripts/deck.sh lint /path/to/local-identifiers.txt
```

Keep study inputs, deck output, owner feedback and review logs in the private project workspace. The source lint checks a supplied list of private identifiers and absolute local paths.
