# Deck kit

Use `require('deck_kit_next')` through `scripts/deck.sh build`.

```js
const { newDeck } = require('deck_kit_next');
async function build() {
  const deck = newDeck({
    out: 'deck.pptx',
    plan: { kind: 'progress', unfinished: true },
  });
  deck.layouts.conceptDiagram({
    id: 'workflow',
    section: 'Methods',
    title: 'Two-stage check',
    viewerTask: 'Trace the path to the check',
    evidence: 'Approved design, Methods',
    readingOrder: 'Input, then check',
    notes: 'The second stage checks each output from the first stage.',
    visual(slide, zone) {
      const canvas = slide.canvas(zone);
      canvas.box({ x: 0.05, y: 0.4, w: 0.32, h: 0.18, text: 'Input' });
      canvas.arrow({ x1: 0.37, y1: 0.49, x2: 0.63, y2: 0.49 });
      canvas.box({ x: 0.63, y: 0.4, w: 0.32, h: 0.18, text: 'Check' });
    },
  });
  console.log(await deck.save());
}
build().catch(error => { console.error(error); process.exitCode = 1; });
```

## Plan and layouts

Pass the shared slide fields `id`, `section`, `title`, `viewerTask`, `evidence`, `readingOrder` to the layout. Keep the ID with the slide when reordering. Use `notes` for spoken outline items, as a string or an array of paragraphs. Use `source` for attribution when needed and `footer: false` on the deck or slide to suppress footer furniture. Give each slide a stable ID. A content title can be one or two lines. The section tag uses the section name.

| Kit call | Slots |
|---|---|
| `deck.cover(o)` | For `plan.kind: 'journal'`, provide `title`, `citation`, `page1: { path, source: { page: 1 }, textPt }` and optional presenter and date. The call selects `deck.layouts.titleWithPage1(o)`. For progress, provide the title and any optional metadata. |
| `deck.layouts.fullExhibit(o)` | `visual(slide, zone)` and optional `slots`. |
| `deck.layouts.exhibitWithSidePanel(o)` | A `visual` and optional `panel: { text, role, reason }`. |
| `deck.layouts.conceptDiagram(o)` | A `visual` and optional `slots`. |
| `deck.layouts.workedExample(o)` | A `visual` and optional `slots`. |
| `deck.layouts.comparison(o)` | `left` and `right` visual callbacks, optional `shared(slide, body)` drawing callback and optional `slots`. |
| `deck.layouts.exhibits(o)` | `exhibits`: one to three pictures, each `{ path, textPt, exhibit, marks }` or `{ pieces: [header, rows] }`, and optional `facts: [{ label, value, detail, accent }]`. The kit picks the arrangement from the pictures' shapes. |
| `deck.layouts.earlierWork(o)` | `rows: [{ label, before, here }]`, with optional headings `before` and `here`. |
| `deck.layouts.columns(o)` | `columns: [{ heading, sub, items }]` or `pairs: [{ label, value, accent }]`, with an optional `visual` of `visualHeight` inches above. |
| `deck.closing(o)` | Optional `title` and reference `line`. |

[Layouts](../references/layouts.md) shows a finished slide for each. The headline, section tag, source line and slide number are placeholders of the slide layout, so their look is changed once in the slide master view. Type sizes and colours come from [style.json](style.json). A canvas label or box rejects any other value.

Use `style: 'label'` for a bold grey visual label. A slot takes `{name, text, role, reason, parent, box}`. Give a qualifier `role: 'qualifier'` and the local group name in `parent`. Register that group's actual bounds with `slide.group(name, box)`. Use the box returned by a canvas node or the recorded layout region. Check the qualifier against those bounds in the slide render. The side panel opens only for supplied text. The exhibit gets the body height with no caption strip below it.

`deck.planPrompts()` and `deck.reviewChecklist()` return the applicable triggered parts. Pass `part` to a layout or use `deck.when(part, draw)` when building a conditional piece. The generated overview is available for every study. Other plan facts are `unfinished`, `hasCodeLists`, `ownerDecision`, `downstreamUse`, `cohort`, `newAnalysis` and `codeListsSupplementaryOnly`. Use the keys `generatedOverview`, `workStates`, `codeLists`, `ownerDecision`, `downstreamUse` and `cohortTemplates`.

## Visuals and extension

- Use `slide.figure({ path, zone, exhibit, textPt, sourceText, marks, callouts })` for an exhibit image. Supply the approved original crop as PNG or JPEG and identify it in `exhibit: { source, bounds }`. `bounds` is the crop rectangle `[x, y, w, h]` in the source's stated units, or the full asset in pixels by default. For an original PDF crop, declare `exhibit: { source: { document: 'paper.pdf', page: 2, units: 'PDF points' }, bounds: [x, y, w, h] }`. Use 1-based pages and the crop's top-left origin in PDF points. Run the checker with `--sources DIR` pointing to the authorized private PDF directory. It renders the declared region and compares its proportions and perceptual hash with the placed image. A declared original crop without its source is an incomplete check. Set `original: false` for a newly drawn teaching visual or synthetic cover image. The kit records the asset digest, the slide's picture crop and the aspect ratio. Keep marks separate and supply a reason for each optional label. An original exhibit grows until its text reaches body size. Use `scaleUp: true` to fill the zone with a picture drawn for the deck. Marks are blue, or ink on an exhibit that already uses blue.
- `textPt` is the size of the exhibit's smallest ordinary text at the image's native print dimensions. `deck.sh crop SOURCE.pdf PAGE X Y W H OUT.png` cuts a crop, measures it and saves the options in `OUT.png.json`. The build stops when the text would be under 11 pt on the slide and the picture could still be larger. Record `smallTextReason` for a deliberate exception. The checker reads saved image pixels for disclosure. Use `slide.overview()` for the selected PaperBanana asset. It places the full image by default.
- Use `slide.facts()`, `slide.textColumns()` and `slide.steps()` for text beside or under an exhibit, and `slide.table()` and `slide.chart()` for native visuals. A table is as wide as its content unless `stretch: true`. The record includes table cells, chart labels and a digest of chart series values. `mock: true` visibly labels a figure, table or chart. Use the approved Appendix plan for supplementary material.
- For a bespoke layout use `deck.slide()`, `slide.body()`, `slide.split()`, `slide.canvas()` and `slide.slot()`. Low-level `slide.text(runs, box, style, declaration)` accepts the slot role, name, reason and parent in the final argument.
- `slide.canvas()` offers `box`, `label`, `line`, `arrow` and other drawing primitives on a normalized coordinate grid. Record text in boxes, nodes, lanes and an arrow’s own `label` as visual content, and supply a specific `reason` for free-floating canvas labels and leader labels outside drawn shapes. `slide.designDiagram()` is available for a new cohort analysis. For `slide.mockFigure()`, supply the curve's axes and ticks and the label for any risk rows, or the forest's column labels, ticks and explicit reference index. Flow mocks take the proposed stages. `labels` or `labelsFile` localizes kit labels, including seminar, mock, expected values and timeline labels. Supply localized wording for the authored visual.

## Preview forms

Create a module that exports `options` for `newDeck` and a `candidates` array of two or three entries. Each entry has an `id` and `draw(deck, { id, notes })` that adds one slide using the supplied ID. Reuse the selected callback in assembly with the stable outline ID and its spoken notes. For example, this module compares two ways to arrange the same labels:

```js
module.exports = {
  candidates: [
    { id: 'along', draw(deck, { id, notes }) {
      const slide = deck.slide({ id, title: 'Two reviews', notes });
      const canvas = slide.canvas();
      canvas.label({ x: 0.1, y: 0.4, text: 'Initial review' });
      canvas.label({ x: 0.55, y: 0.4, text: 'Follow-up review' });
    } },
    { id: 'down', draw(deck, { id, notes }) {
      const slide = deck.slide({ id, title: 'Two reviews', notes });
      const canvas = slide.canvas();
      canvas.label({ x: 0.1, y: 0.3, text: 'Initial review' });
      canvas.label({ x: 0.1, y: 0.6, text: 'Follow-up review' });
    } },
  ],
};
```

Run `scripts/deck.sh forms OUTPUT_PARENT MODULE.js`. Send only the numbered PNGs in the `renders` folder to the critic. They match the module's candidate order. The candidate PPTX and sidecar stay with the form worker.

## Export and check

Use `deck.sh build --run-parent DIR build.js`. The builder receives a fresh run directory as its first argument. A direct kit save also allocates a fresh run. Follow [handover](../references/handover.md) for owner edits.

The kit saves a private `.pptx.roles.json` crop and build record alongside the PPTX. The checker matches that record after a rename. If an editor removes the embedded link, give `--roles FILE` explicitly. For a raw deck with named slide IDs, `--outline` can verify its original crop directly against the source PDF.

Run `deck.sh check DECK --outline FILE --sources DIR`. Supply `--codes FILE` for the study's internal labels and `--evidence FILE` for any visual observations required by the [content contract](../references/slide_plan.md). The command saves the PDF, slide PNGs, contact sheets and `check.json`. The look check compares the render with `style.json`: headline and tag, text sizes and colours, exhibit text size and headline position. These block a deck made with the kit. For any other deck they are notes. `--look block` or `--look report` overrides that. It also lists the slides with the most open space. Check exits 1 on failure and 2 for an incomplete check. Inspect unscanned images manually. Tesseract can be configured with `DECK_TESSERACT` and `DECK_OCR_LANG`.
