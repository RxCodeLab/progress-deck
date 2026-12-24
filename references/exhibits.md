# Exhibits

## Existing paper material

Show the paper's own results as original proportional crops. Never redraw, retype or relabel them, and offer no form that does. Cut the crop with `scripts/deck.sh crop SOURCE.pdf PAGE X Y W H OUT.png`, which also measures the text size the kit needs. Preserve headers, units, uncertainty and the legend. Show a main paper table whole where the talk introduces it. A later slide may show its header with only the rows under discussion. Place editable emphasis as separate overlays. Record the source PDF, its 1-based page and crop as top-left x, y, width and height in PDF points. Give the checker the authorized source directory through `--sources` and compare the render with the source.

Put no licence wording on a slide. In a talk about one paper, its exhibits need no citation. Add a bare label such as “Table 2” when the crop has lost it. Give material from any other source a short source label. If circulation raises a permissions question, take it to the owner instead of adding text to the slide. In progress decks, put supporting study material in the Appendix according to its role in the paper and the owner's instructions.

## New visuals

Keep paper numbers for exhibits the paper will print. Use the field's accepted R tools for new quantitative paper exhibits when applicable. Choose from the study's analysis or the relevant template in `templates/`. Use the [Annals reference](annals_figures.md) when that journal is relevant. Build deck-only text, decision and status tables as editable PowerPoint elements, and deck-only graphs as native PowerPoint charts with data in the embedded workbook. Use project-approved drawings as references for intuitive form and keep accepted exhibits in a scoped revision.

For cohort windows around one entry date, use the kit’s grouped `designDiagram({ layout: 'boundaries' })` with aligned window edges, text and bracketed ranges inside each window, a narrow day-zero anchor and one colour per kind. Draw event paths and method workflows in a form that follows the actual sequence. In repeated lanes use colour and geometry consistently for the compared quantity, and show where measurement begins and ends.

Label mock and illustrative data visibly. Use worked examples from the analysis being presented. Show planned paper result shells with meaningful rows, columns and units. Give a source for expected values. Preserve study definitions and describe the provenance of derived values where it changes interpretation.
