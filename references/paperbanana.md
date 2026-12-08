# Concept figures

Start with the same [input brief](paperbanana_input.md) for either rendering route. List exact labels, the source and destination of each connection, and the reading order. Use the [style file](paperbanana_style.md) with the deck's colour assignments.

R is the default route. Draw the nodes and edges with `templates/concept_diagram.R` or a study-specific diagram in R, run the word-and-arrow check and record the route in the manifest. A verified R drawing satisfies the concept requirement.

## PaperBanana candidate

When a PaperBanana install is configured, make a PaperBanana candidate (B) from the same brief as the R drawing (A):

- **The project overview, always.** The text-size gate (step 5) settles a wide, label-heavy overview before any reader sees it; below the gate B fails and no readers are run.
- **At most one other concept slide**, where a reader got stuck on grouping or reading order, and only when its image slot is no wider than about 16:9 or its boxes carry short labels.
- **Never** for a flow in a 21:9 slot whose boxes hold multi-line exact labels. Measured participant flows, charts and tables always stay in R.

Keep B only if it passes every check below and wins the blind comparison.

In blind comparisons at a matched aspect ratio, with readers balanced across the two orders, readers chose B when it added structure the R drawing lacked. Examples were a separate status tag, a bold lead line per box, a coloured path for the main route and icons. Readers chose R when B only redrew the same boxes with the same words, because B's different font and off-white panel then broke consistency with the neighbouring R slides.

Wide flows with long labels stay in R for a measured reason. PaperBanana makes all boxes the same height and condenses the longest box's text to fit. Writing a minimum size into the brief raised that text but did not stop the equal heights. Wide overviews are not the problem in themselves: wide overviews with short labels won their comparisons.

1. **Brief.** Use the R exhibit's exact words, including footers and small notes. Add the [brief lines](paperbanana_input.md#size-and-canvas) on box heights, text size, a pure white `#FFFFFF` background and the deck font. Record the brief's SHA-256 in the manifest.
2. **Aspect ratio.** Request the supported ratio nearest the image slot: 1:1, 2:3, 3:2, 3:4, 4:3, 9:16, 16:9 or 21:9. `deck.sh concept ratio --slot 12.3x5.2` names it. A 16:9 image in a 2.6:1 slot is shrunk until its text is about half the R size.
3. **Run.** `scripts/paperbanana_run.sh BRIEF CAPTION OUTPUT_PARENT RATIO` runs one candidate with three critic iterations. Check the returned image with `deck.sh concept ratio --slot WxH --image FINAL.png --requested RATIO`. It passes an image within 3% of the requested ratio or of the slot's own ratio, and prints how wide the image sits in the slot; the R version, drawn at the slot's exact ratio, passes too. A run can ignore 21:9 and return 16:9. If it fails both, rerun.
4. **Words and arrows.** Open the final image and the earlier `diagram_iter_N.png` files. Check every word, arrowhead, endpoint and branch condition against the brief, including omitted and added elements. Add back any text the image omits, such as a footer or small note, or the candidate fails. Crop a part marker that the slide header already shows. Pick the cleanest passing iteration, even an earlier one. If none passes, simplify the brief once and retry. If it still fails, keep A and record why.
5. **Text size.** `deck.sh concept textsize --a A.png --b B.png --slot WxH` estimates each image's text size at slide size as the 10th percentile of its text lines, and prints the smallest line too. The single smallest line is often a stray mark read as text, so it does not decide. B passes the gate when its 10th-percentile size is at least 70% of A's and at least 11 points. Between the gate and 90% of A's size the readers decide as usual, with the size gap noted in the record; from 90% on, size is no caveat. Evidence so far: an overview whose candidate measured 71% of the R size at the 10th percentile won with both readers. Two other overviews were stopped by an earlier, stricter size rule and never reached readers. The 11-point minimum is a floor set by judgement. Pass `--a-pt` only with the size most of A's labels use in the R code (what the 10th percentile would read), not A's smallest text such as a foot line. Glyphs are found by contrast with their ground, so white text on a coloured box and light-coloured text count; the tool prints how many filled regions it searched. The estimate comes from glyph heights, so look again near the gate, and always check text on coloured fills, gradients and icons at slide size. Below the gate B fails, and no readers are needed.
6. **Canvas.** After the word check, `deck.sh concept whiten B.png B_white.png` sets near-white pixels (all channels 240 or above) to white, so no grey panel shows on the slide. It lists any light fill it removed. Keep such fills darker in the brief, or confirm their outlines still group the content.
7. **Render both.** Build B as a copy of the deck under its own file name, with only that image swapped and the same title and notes. Run `deck.sh check --require-render` on both decks; B must pass.
8. **Blind readers.** `deck.sh concept ab-packet - --a A_SLIDE.png --b B_SLIDE.png --before PREVIOUS.png --after NEXT.png` stages two packets from the two rendered slides, with the neighbouring slides for context and the design checklist. Each packet is its own folder under `$DECK_SCRATCH` (else `$TMPDIR`). The records, prompts, replies and the key stay in the comparison folder, which is never a parent of a packet. Reader 1 sees R as X and reader 2 sees PaperBanana as X; a random order once put the same version first in four packets in a row. The packets name neither method. Run the printed headless commands in a plain terminal, then `deck.sh review check-packet` on each reader record.
9. **Decision.** `deck.sh concept ab-decide AB_JSON` applies the rule. B replaces A only when at least one reader in each order prefers B and no reader prefers A; with two readers, both must prefer B. A tie does not count toward B. Smaller text between the gate and 90% of A's is weighed by the readers, not by the rule. B must also have no misread that the brief contradicts, so check each of B's reported misreads against the brief. Otherwise keep A. A reply whose last JSON line gives a `prefer` value other than X, Y or tie stops the decision with the report's name; ask that reader again. Record both renders, ratios, text sizes, reader replies and the decision in the manifest.

A changed label makes the candidate stale. When a review softens a claim or renames a node, the R drawing follows the brief, but the PaperBanana image still carries the old words. Regenerate B from the new brief and repeat steps 2 to 9, or keep A.

## PaperBanana setup

Set `PAPERBANANA_DIR` to the root of a PaperBanana host-delegated setup. The compatible local integration exposes a `paperbanana-host` entry in `.mcp.json` and a PaperBanana host skill with a worker definition. Follow that installation's setup to enable the server and image backend (`PB_BACKEND`, default `codex`). Confirm that the MCP catalog lists `pb_start`, `pb_submit`, `pb_render` and `pb_status`. If any is missing, use R. In a new environment, first run the [two-node preflight](paperbanana_preflight.md) and proceed only if the host returns a render and its run directory.

```bash
# Set SKILL_DIR and PAPERBANANA_DIR, and use an absolute scratch folder outside any project checkout.
"$SKILL_DIR/scripts/deck.sh" concept ratio --slot 12.3x5.2          # prints the ratio to request
"$SKILL_DIR/scripts/paperbanana_run.sh" "$SKILL_DIR/references/paperbanana_preflight.md" \
  "Collect and review" "$SCRATCH_DIR/concept" 16:9
```

The script clears the parent agent session's variables and writes `host.log` in a new run folder. Send only approved generic design text. Keep unpublished numbers, nonpublic study text, data, notes and patient examples out of briefs, captions and reference images. Record the host version or commit, the selected asset and its review in the manifest, and repeat the word-and-arrow check in the finished slide render.
