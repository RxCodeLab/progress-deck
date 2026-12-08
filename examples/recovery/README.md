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

The build refuses to overwrite an existing `example_progress.pptx`; rerun it with `deck.sh build --force` to rebuild in place. The optional build argument selects the input directory. The builder reads the `Slide plan` and `Exhibits` tables using the skill template headers. It requires one assembled asset per unique exhibit ID and distinct panel IDs in the optional `Panel provenance` table. Its asset directories and the different-DPI fixture are example-specific. It prints each row's Display source as the slide's source line; the Source anchors column keeps the anchors for reviewers. The Section sub-label column adds “Discussion · Summary” on slide 9 and “Backup · Who was counted at each visit” on slide 11. The overview marks its two outcomes with the shared status badges and a key, and R diagrams are placed with `conceptSlide`. A Backup row can omit its exhibit ID to build a text-only title and source. Use `D.newSlide()` and `D.title()` for other working-note layouts.

4. Run `deck.sh verify` on the fresh `render/check.*/` directory printed by the checker. It retains the checked PowerPoint, PDF, images, main-slide contact sheet and identity. Confirm the [brief](overview_brief.md) on slide 3, participant flow on slide 4, equal axes on slide 6, the Discussion rows on slide 8 and row-specific outcomes and comparisons on slide 9. Slide 10 is the divider and slide 11 is Backup. Stage each lens from that same check identity using the [review launcher](../../references/workflow.md#stage-and-launch-reviewers). Pass the approved storyline to first-viewer staging via `--slide-plan`. Consult the [worked review and handover record](review_record.md) for what to verify.
