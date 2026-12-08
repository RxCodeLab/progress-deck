# Fix log template

Bind each row to the prior checked run, the approved storyline version, and the new checked run. Use stable exhibit IDs even if physical slide numbers change.

| Round | Finding and exhibit ID | Previous claim and approved scope | Revised claim and placement | Qualifier diff | Verification and disposition |
|---|---|---|---|---|---|
| <Round or targeted post-cap fix> | <Finding and stable exhibit ID> | <Claim as shown before, unit, sample scope, denominator, arms, anchor, time, eligibility and evidence status> | <Claim and destination slide or exhibit element> | <Each qualifier of the previous build (unit, window, sample, denominator, term definitions): kept at its label, header, axis title or flow row; moved, and where; or lost, then restored before the round closes> | <Checked sources, new render, verifier, fixed or open with reason> |

Fill the qualifier diff for every changed slide in every fix round, including changes made to cut words, shorten a title or answer a first-viewer stall. Compare the new build's text and exhibit labels with the previous build, not only with the finding. `deck.sh diff PREVIOUS_CHECK NEW_CHECK` lists the changed text per slide, drawn and OCR text included; `deck.sh diff --text` does the same for structural checks without `check.json`, or for two slide text files. An image with no drawn-text record or OCR text is compared by eye. Simplified wording, word budgets and shorter titles never drop a qualifier. If a qualifier no longer fits, or a weak-claims fix adds one, place it in the exhibit header line first, then a labelled row or the subtitle, then Backup with a named link; never as an extra clause in the title or body, and never in a note.

When slides merge, carry every distinct scope qualifier forward. If the combined exhibit cannot keep the qualifiers readable where they apply, split it. After the initial first-viewer round, restructure a slide whose next fix would only restore qualifiers. If evidence changes the scientific scope, record the approved storyline change and source. Re-verify against the staged evidence every number a previous or stopped builder added before keeping it. For a targeted fix after the round cap, record the concrete item, previous reviews, new render, coordinator verification and the stuck and cannot-tell counts of the short fresh first-viewer pass on the changed slides. The coordinator checks each targeted fix against its finding and source on the new render and records fixed or not fixed per finding; a change the builder made beyond the list is listed and checked the same way.

Every finding gets a row, Nits included, closed as fixed or declined with a reason; the handover lists the declined ones. When a fix adds a number or fact the reviewers have not seen, append its excerpt and anchor to `storyline_evidence.md` and stage it with the next content packet.

## First-viewer stalls

Keep one table, or one per round under any heading; `deck.sh diff --fix-log` finds every table whose header has these columns, wherever it sits and whatever the letter case, punctuation or spacing of the column names, reads them in any row order and prints the line of each table it found. Nothing stall-like is skipped: a table with a slide column and a stuck or stall column that is neither a stall table nor the Overturn record fails with its line, and so does a heading about stalls whose section holds no stall table. Keep the persistent set for the handover in the README or as a list, not as such a table. A cell of only dashes reads as empty. Write one row per reader per slide that reader flagged in the round, and a `no` row for a second reader of a short pass who passed a slide the other flagged. A reader who stalled on nothing gets one row with Slide key `none`, Stuck `no` and Change in kind `none` or empty, so every round is on record.

| Round | Reader | Slide key | Stuck | Stuck reason | Change in kind | Disposition |
|---|---|---|---|---|---|---|
| <R3, or “R4 short” for a short pass> | <1 for a round's single reader; 1/2 and 2/2 for the two readers of a short pass> | <Stable slide key> | <yes or no> | <Reason category from the first-viewer report> | <One or more values from the list below, separated by “; ”> | <Fixed when the next fresh reader passes it; Open · evidence unavailable; or open with reason> |

Change in kind takes only these values, in any letter case: `none`, `reworded`, `gloss replacing words`, `cut`, `split`, `moved to Backup`, `moved to another slide`, `merged`, `deleted`, `new form`, `new role`. The Overturn record's option names are read as the same changes (`split by claim`, `detail to Backup`, `exhibit form`, `role`). Describe the wording itself in Disposition. The check fails a row it cannot read: an unknown Change-in-kind value, a Round other than `R<n>` or `R<n> short`, a Stuck cell other than yes or no, a missing key, or a stall table with no rows. It also fails when the checks it compares have no slide keys (`slide-keys.json`, written by `deck.sh check` with the slide plan).

A fresh reader's stuck set changes a lot from round to round, so the total alone does not show progress. Three rules keep a fix loop from rewording the same slide round after round:

The diff checks the latest round in the log, by number, against the two checks it compares: run it before logging the next round's reader. A slide the newest reader passed is not failed for an older stall.

1. **No word growth on a stalled slide.** A slide a fresh reader flagged in the latest round may not gain visible words, drawn text included, unless its Change in kind includes `split`, `moved to Backup` or `moved to another slide`. Added glosses on a stalled slide have caused new stalls. A flagged slide that is gone from the new check needs `split`, a move, `merged` or `deleted`. `deck.sh diff PREVIOUS NEW --fix-log fixlog.md` prints the word change of every flagged slide, by key, and fails on growth without a split or move.
2. **Stuck twice reopens the storyline row.** A slide is stuck in a round when every reader of that round flagged it. It is stuck twice when it is stuck in two consecutive rounds (by round number, a short pass following its full round), or when both readers of one short pass flag it. The check works this out from the rows; nobody types it. Its storyline row is reopened, and before any rewording the Overturn record weighs these options in this order: delete it or merge it with a neighbour; move its detail to Backup; split it by claim; change its exhibit form; change its role. A deleted slide's records go to “Analyses not shown”; no record leaves the deck. Mark the option taken “chosen”, each earlier one “rejected” with the reason after it (“rejected: …” or “rejected — …”), and the later ones “not needed”. Rewording alone is not a fix. The same `deck.sh diff --fix-log` fails a slide stuck twice that has no such record.
3. **Fair short passes.** A short pass on changed slides also stages, as context, the slides that define their terms (from the storyline's Terms column or the slide where each term first appears), and uses two independent readers. Only a slide both readers stall on counts as stuck; one reader's stall triggers rule 1 but not rule 2.

The persistent set, the slides stuck twice, is the gate. Each changes in kind, through the Overturn record, before the next round. Passed allows a persistent slide only when the next fresh reader passed it after the change in kind, or when it closed as **Open · evidence unavailable**: a stall that asks for a quantity the project never tabulated, once the exhibit states the gap and its reason. The request then moves to “Would like to see”. Any other persistent slide still open makes the state Capped, or Capped with targeted fix after its change in kind and a short pass. Keep “Would like to see” requests in a separate list. They ask for more analysis, are not stalls, and close as done, set aside with a reason, or open with the missing source. List remaining open findings, the persistent set and the reason for each open stall in the handover.

## Overturn record

| Slide key | Rounds stuck | Delete or merge | Detail to Backup | Split by claim | Exhibit form | Role | Chosen and why |
|---|---|---|---|---|---|---|---|
| <Key> | <“R2, R3” or “R4 short, both readers”> | <rejected: why> | <rejected: why> | <chosen> | <not needed> | <not needed> | <What changes, and why the earlier options were rejected> |

## Weak claims

Before a weak claim, a missing design reason or a likely question goes to the study owner as open, search the project's records (design notes, decision logs, analysis plans, meeting notes), not only the staged packet. Put a documented reason on the slide in the record's own words; where a record shows a fit but not a reason, write it as consistency (“matches the window used for …”), not motive. Route to the owner only what no record states, one concrete question each.

| Slide | Kind | Claim as shown | Disposition | Decided by |
|---|---|---|---|---|
| <Slide> | <Reference point, reason, stops short, credited to one part, or wider than measured> | <Wording> | <Fixed, softened or open, with the new wording or reason> | <Builder for an added reference point or reason; study owner for softening a scientific claim> |
