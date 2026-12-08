# Synthetic recovery-deck walkthrough

This example uses fictional walking-recovery counts. It illustrates the workflow and leaves actual independent sign-off to reviewers in an authorized session.

1. Read [the analysis inventory and storyline](storyline.md). It opens with the clinical question, why the answer would change care and the evidence gap, then gives a project overview, design, results, a Discussion of what the results so far mean for offering exercise visits and the closing summary. Reconcile its named inputs and review the storyline, then save the [codes](deck_codes.txt) and [banned phrases](deck_banned.txt) before building.
2. Cross-check [the exhibit manifest](figure_manifest.md) against the storyline and the synthetic [aggregate source](counts.csv). The [concept brief](overview_brief.md) gives exact words and arrows. The example intentionally uses the R fallback so it runs without PaperBanana. The R exports show the primary week-four contrast with its interval, supporting weekly plots with visible denominators and a status-bearing summary.
3. From a scratch directory, set `SKILL_DIR` to the absolute checkout path and run:

```bash
cp "$SKILL_DIR/examples/recovery/deck_codes.txt" "$SKILL_DIR/examples/recovery/deck_banned.txt" .
Rscript "$SKILL_DIR/templates/example_figures.R"
"$SKILL_DIR/scripts/deck.sh" build "$SKILL_DIR/templates/build_example.js" "$SKILL_DIR/examples/recovery"
"$SKILL_DIR/scripts/deck.sh" check --require-render --config-dir . \
  --slide-plan "$SKILL_DIR/examples/recovery/storyline.md" example_progress.pptx render
Rscript "$SKILL_DIR/examples/recovery/check_matched_ci.R"
```

Each R helper writes the words it drew beside its PNG (`img/*.png.text.json`), and the build writes `example_progress.drawn-text.json` beside the deck, so the check applies the wording lists and the role word guides to the text inside the images without OCR. The storyline records a 10-minute talk (8 main slides, within the one-per-minute budget) and gives each slide a role; the overview's manifest Type says “Concept overview”, which gives it the overview guide, the Background evidence table is typed “R question table”, and the Discussion and summary are typed “R discussion table” and “R summary table”, so they stay out of exhibit-form runs. The Discussion is an explanation slide kept within 60 visible words. The check passes with no warnings. The build refuses to overwrite an existing `example_progress.pptx`; rerun it with `deck.sh build --force` to rebuild in place. The optional build argument selects the input directory. The builder reads the `Slide plan` and `Exhibits` tables using the skill template headers. It requires one assembled asset per unique exhibit ID and distinct panel IDs in the optional `Panel provenance` table. Its asset directories and the different-DPI fixture are example-specific. It prints each row's Display source as the slide's source line; the Source anchors column keeps the anchors for reviewers. The Section sub-label column adds “Discussion · Summary” on slide 9 and “Backup · Who was counted at each visit” on slide 11. The overview marks its two outcomes with the shared status badges and a key, and R diagrams are placed with `conceptSlide`. A Backup row can omit its exhibit ID to build a text-only title and source. Use `D.newSlide()` and `D.title()` for other working-note layouts.

4. Run `deck.sh verify` on the fresh `render/check.*/` directory printed by the checker. It retains the checked PowerPoint, PDF, images, main-slide contact sheet and identity. Confirm the [brief](overview_brief.md) on slide 3, participant flow on slide 4, equal axes on slide 6, the Discussion rows on slide 8 and row-specific outcomes and comparisons on slide 9. Slide 10 is the divider and slide 11 is Backup. Stage each lens from that same check identity using the [review launcher](../../references/workflow.md#stage-and-launch-reviewers). Pass the approved storyline to first-viewer staging via `--slide-plan`. Consult the [worked review and handover record](review_record.md) for what to verify.

## Update scenario

The [update folder](update/) holds what changed after the first deck was delivered: protocol v2 adds a pain score and one sentence to the scheduled-visits section, a pain-score aggregate is added, and the storyline and manifest add one Methods slide (E11) and one Results slide (E12) at the back of their sections, refresh the overview, Discussion and summary, and record the Update plan. Continue from the scratch directory of step 3, after the check:

```bash
mkdir 2026-12-01 && mv example_progress.pptx example_progress.drawn-text.json render img deck_codes.txt deck_banned.txt 2026-12-01/
cp "$SKILL_DIR"/examples/recovery/*.md "$SKILL_DIR"/examples/recovery/counts.csv 2026-12-01/
"$SKILL_DIR/scripts/deck.sh" lock 2026-12-01 --check-run 2026-12-01/render/check.*    # at handover
"$SKILL_DIR/scripts/deck.sh" update-start 2026-12-01 2026-12-09
cp "$SKILL_DIR"/examples/recovery/update/{protocol.md,pain.csv} 2026-12-09/
"$SKILL_DIR/scripts/deck.sh" update-plan 2026-12-01 --new 2026-12-09    # BK01: check
cp "$SKILL_DIR"/examples/recovery/update/{storyline.md,figure_manifest.md} 2026-12-09/
"$SKILL_DIR/scripts/deck.sh" update-plan 2026-12-01 --new 2026-12-09    # E11, E12: new
cd 2026-12-09
Rscript "$SKILL_DIR/templates/example_figures.R" "$PWD"
"$SKILL_DIR/scripts/deck.sh" build "$SKILL_DIR/templates/build_example.js" "$PWD"
"$SKILL_DIR/scripts/deck.sh" check --require-render --config-dir . --slide-plan storyline.md example_progress.pptx render
"$SKILL_DIR/scripts/deck.sh" update-check ../2026-12-01 . render/check.*
```

The plan marks the cover, E03, E08, E04, E09 and the Backup divider carried; E02, E10 and E06 refreshed as summary slides and E01 refreshed because the inventory gained an analysis; E11 and E12 new; and BK01 check, because its scheduled-visits section changed. The Update plan settles BK01 as carried, since the denominators it shows did not change, and E01 as refreshed but unchanged. The update deck's check also passes with no warnings: its three-row Discussion stays an explanation slide within 60 visible words (59), so the new pain result and the summary are the only reference slides at the end and `deck.sh titles` reports no pacing warning; the new pain-score Methods table is a reference slide. `update-check` then confirms the plan is current and the seven carried slides match the delivered slides of the same keys, prints the delivered and new text of the refreshed slides, and the regenerated carried PNGs are byte-identical to the delivered ones.
