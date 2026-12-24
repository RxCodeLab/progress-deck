# Slide content contract

The [outline schema](../stages/outline.schema.json) fixes what belongs on each stable slide ID. Use `visible` for what the viewer needs and `spoken` for complete wording that will be in that slide's speaker notes. An item marked `removed` keeps its original content, a reason, and the owner's instruction locator or the ID of a visible duplicate on the same slide. `pace` marks a slide as `study` or `move` for the rhythm described in [house style](design.md#rhythm). Stage 2 accounts for all affected baseline items before form work begins.

`deck.sh check DECK --outline OUTLINE` checks the actual slide and notes. Use the kit's slide IDs, or preserve the named slide's `p:cSld/@name` when revising a deck directly. For visible items the checker requires the item text on the slide and in the render, or a specific review observation for content carried by a visual, a crop or equivalent wording. Notes must contain the spoken text itself. A script, build record, hidden note cue or reference to another slide does not supply the item. Automatic text matching checks presence. The render review judges meaning, context and legibility.

For the visible items that require visual judgment, inspect the render and keep an evidence JSON next to the deck. Each statement names what is visible and where. Use the exact SHA-256 of the deck and outline, so changed files require fresh evidence. Supply the file with `--evidence FILE`. For example:

```json
{
  "deck_sha256": "<SHA-256 of the PPTX>",
  "outline_sha256": "<SHA-256 of the outline JSON>",
  "visible": {
    "record-review": {
      "path": "The two arrows leaving the review node show separate paths for accepted and returned records."
    }
  }
}
```

Store review notes and receipts privately. Check the render at viewing size, including items matched as text.
