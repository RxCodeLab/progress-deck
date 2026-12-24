# 04 · Assembly

**Inputs** — The owner's feedback file and the owner's verbatim words for this deck. `outline.json`, `form_choices.json`, their named selected modules and exhibits, and the private source PDF directory. For revisions, include the owner's latest saved PPTX and the last delivered copy if available. Read [the content contract](../references/slide_plan.md), [exhibit rules](../references/exhibits.md), [handover](../references/handover.md) and the [kit guide](../lib/README.md).

**Output** — `deck.pptx`. Keep the editable builder, linked assets, kit record and any visual review evidence in the private run directory. For a revision, start from the owner's latest saved file, preserve its edits, and apply only the agreed changes.

Assemble in outline order using the selected forms. Use the original proportional crops for paper exhibits, with separate editable emphasis marks. Put each spoken item in the actual speaker notes of its slide. Use native editable text, tables and PowerPoint charts for deck-only content. Use the selected PaperBanana picture for the overview, and place every other chosen picture as chosen. Assembly never redraws a chosen form: fills and icons inside a drawn picture are part of it. If a chosen form seems to break a house rule, report it to the main session instead of replacing it. Add a source label only where [exhibit rules](../references/exhibits.md) ask for one.

Build `kept_form` slides from their current-kit modules and apply the same house rules as for all other forms. Use older builds for visual reference. Never copy an older slide into the assembly to implement `kept_form`.

**Check** — Run `scripts/deck.sh check deck.pptx --outline outline.json --sources SOURCE_DIR` with any `--codes` and `--evidence` inputs. When a scoped revision starts from a deck in an earlier style, add `--look report`: its look findings are then notes, and slides the owner did not flag keep their look. Open the slide renders and notes. Confirm that the chosen forms and the owner's requested changes survive assembly.
