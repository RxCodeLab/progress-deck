# Layouts

Each picture is a finished slide made by the call under it, from invented content ([source](../examples/v4/build.js)). Decide first what the slide has to say and how it is easiest to see. Use one of these layouts when it fits that, and never trim or stretch the content to fill one. The layout decides sizes, places and spacing. When a talk needs an arrangement that is not here, build it from the same parts (`facts`, `textColumns`, `steps`, `table`, `figure`, `canvas`).

## Cover of a journal seminar

![Cover with the paper's first page](layouts/cover.png)

`deck.cover({ title, citation, presenter, date, page1 })`

## One exhibit

![One exhibit across the slide](layouts/exhibit.png)

`deck.layouts.fullExhibit({ visual: (s, zone) => s.figure({ ...crop, zone, marks }) })`. The strongest form for a paper's figure or table.

## Exhibits with the facts read off them

![A figure with its table rows and one fact](layouts/exhibits.png)

`deck.layouts.exhibits({ exhibits: [figure, { pieces: [tableHeader, tableRows] }], facts: [{ label, value, detail, accent }] })`

The kit compares the possible arrangements and keeps the one in which the least readable exhibit is most readable. Wide, flat table rows get the full width. A tall figure stands beside its facts. Use `pieces` for a table header and the rows under discussion, which are then set flush at one scale. If the build stops because an exhibit is too small, use two slides.

## Steps

![Three steps in a row](layouts/steps.png)

`s.steps([{ heading, lines }])` inside `conceptDiagram`, or above `columns` as its `visual`.

## Earlier work against this study

![Earlier work and this study, one dimension a row](layouts/earlier_work.png)

`deck.layouts.earlierWork({ rows: [{ label, before, here }] })`

## Columns: phases, or strengths and limitations

![Two columns under one line](layouts/columns.png)

`deck.layouts.columns({ columns: [{ heading, sub, items }] })` for lists, or `pairs: [{ label, value }]` for results by phase. Rows line up across the columns. An optional `visual` sits above them.

## Closing

![Closing slide](layouts/closing.png)

`deck.closing({ line })` ends the main talk. A discussion-questions slide is not part of the talk.

## Drawings

- `conceptDiagram`: nodes, connections and the labels needed to follow them. Attach a qualifier to its own node.
- `workedExample`: one input, the step that changes it and the output. Label invented values.
- `comparison`: two views of one dimension on a common basis.
- `exhibitWithSidePanel`: for a drawing with one necessary term beside it. For a paper exhibit use `exhibits`.
