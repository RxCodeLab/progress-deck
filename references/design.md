# House style

`lib/style.json` is the only place that sets type sizes and colours. The kit draws from it and the checker measures the finished slides against it. A form module passes content to the kit. It sets no font, size, colour, headline or tag of its own.

| Item | Value |
|---|---|
| Slide | White, 13.333 × 7.5 in. Left edge 0.70 in, content width 11.93 in. |
| Font | Calibri, with Carlito as a metric-compatible substitute. Korean in Malgun Gothic, which Office ships on Windows and the Mac. |
| Section tag | 12 pt bold teal `1C7293`, capitals, slightly spaced. The section only. |
| Headline | 28 pt bold ink, one fixed place on every content slide. Cover, divider and closing 32 pt. |
| Text beside or under an exhibit | Label 14 or 16 pt bold grey, value 18 or 20 pt bold ink, detail 14 or 16 pt. |
| Columns, steps and tables | 20 pt where the text fits without leaving a word alone on a line, else 16 pt. Tables go down to 14 pt. |
| Small text | 12 pt. Source line and slide number 10.5 pt. |
| Ink and accent | Ink `1A2B3C`, grey `555D66`, one blue accent `2456A6`. Rules and soft fills are pale grey. |

The headline, section tag, source line and slide number are placeholders of the slide layout. A change made once in PowerPoint's slide master view reaches every slide.

## Emphasis

- One accented item on a slide, or one matched set: the thing to look at first. A heading, a selected value and a quotation in blue on one slide leave the reader without a first point.
- A mark on an exhibit is an outline. The kit draws it in ink when the exhibit already uses blue.
- A heading is never smaller than the lines under it.
- Group with alignment, spacing and one rule under a heading. Boxes, tinted bands, coloured cards and warning icons are not part of the style. Icons that carry meaning are welcome inside a drawing. The build stops on a tinted box with words that no line or arrow reaches.
- If a slide looks bare after a box is removed, give its content a better form. Loose text spread over the slide is worse than the box.

## Exhibits

An exhibit's text should be at least 11 pt on the slide. The build stops when it is smaller and the exhibit could still be larger. Some printed figures cannot reach that size even across the whole slide. The kit places them as large as possible, and the checker names them so that the presenter says their numbers aloud or shows a crop of the part under discussion.

## Rhythm

Mark each slide in the outline as `study` (dense evidence the audience reads with the presenter) or `move` (light: an overview, a divider, one picture). Avoid a long run of `study` slides. A light slide still shows real content. A single large number is not a slide.

## Text

Set slide text in meaning units such as a value with its label, a short line per fact or an aligned row. Put prose sentences in the speaker notes. Keep a series' colour consistent across figures, give comparable panels comparable space and align their reading paths.
