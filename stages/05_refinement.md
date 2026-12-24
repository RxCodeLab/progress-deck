# 05 · Refinement

**Inputs** — The owner's feedback file and the owner's verbatim words for this deck. `outline.json`, `form_choices.json`, `deck.pptx` and its named builder, source assets, visual review evidence and check receipt. For a revision, include the owner's latest saved baseline and the agreed change list. Read [render review](../references/review.md), [the content contract](../references/slide_plan.md) and [handover](../references/handover.md).

**Output** — `final.pptx`. Keep each version, check receipt and slide render in its own run directory. Record findings and their dispositions in that run's review log.

Check content preservation against the approved outline. Review the projected renders and the sequence, including captions, headline competition, exhibit legibility and whether the audience can make the intended reading directly. Give a structural problem a form-level fix: send the slide back to the [form stage](03_form.md) for new candidates and a blind read. Never fix a slide by deleting its boxes, icons or lines and leaving the text where it was; loose text spread over the slide is worse than the pattern it replaced. Apply the agreed changes, run the checker on the saved revision, and review the changed slides again. If the fix would change the contract or requested scope, propose it to the owner. Stop when a round finds nothing serious.

Before the render review, read [house style](../references/design.md). If the project guidance names a design checklist, read that too. Start with the checker's look findings, then judge what it cannot measure: what stands out first on each slide, whether the accent marks one thing, whether the contact sheet reads as one deck, and whether dense slides pile up.

**Check** — The final saved PowerPoint has a full `deck.sh check` receipt with the outline, applicable source directory and project label list, with `--look report` for a scoped revision of a deck in an earlier style. Review the actual renders and verify the notes against the same outline. For a scoped revision, compare the requested slides next to the baseline and account for every difference under the owner's exact change list.
