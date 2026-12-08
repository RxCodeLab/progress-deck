# Fix log template

Bind each row to the prior checked run, the approved storyline version, and the new checked run. Use stable exhibit IDs even if physical slide numbers change.

| Round | Finding and exhibit ID | Previous claim and approved scope | Revised claim and placement | Qualifier diff | Verification and disposition |
|---|---|---|---|---|---|
| <Round or targeted post-cap fix> | <Finding and stable exhibit ID> | <Claim as shown before, unit, sample scope, denominator, arms, anchor, time, eligibility and evidence status> | <Claim and destination slide or exhibit element> | <Each qualifier of the previous build (unit, window, sample, denominator, term definitions): kept at its label, header, axis title or flow row; moved, and where; or lost, then restored before the round closes> | <Checked sources, new render, verifier, fixed or open with reason> |

Fill the qualifier diff for every changed slide in every fix round, including changes made to cut words, shorten a title or answer a first-viewer stall. Compare the new build's text and exhibit labels with the previous build, not only with the finding. `deck.sh diff PREVIOUS_CHECK NEW_CHECK` lists the changed native text per slide; `deck.sh diff --text` does the same for structural checks without `check.json`, or for two slide text files. Raster labels come from the R source or the manifest's definitions. Simplified wording, word budgets and shorter titles never drop a qualifier. If a qualifier no longer fits, or a weak-claims fix adds one, place it in the exhibit header line first, then a labelled row or the subtitle, then Backup with a named link; never as an extra clause in the title or body, and never in a note.

When slides merge, carry every distinct scope qualifier forward. If the combined exhibit cannot keep the qualifiers readable where they apply, split it. After the initial first-viewer round, restructure a slide whose next fix would only restore qualifiers. If evidence changes the scientific scope, record the approved storyline change and source. Re-verify against the staged evidence every number a previous or stopped builder added before keeping it. For a targeted fix after the round cap, record the concrete item, previous reviews, new render, coordinator verification and the stuck and cannot-tell counts of the short fresh first-viewer pass on the changed slides.

## First-viewer stalls

| Round | Slide or exhibit ID | Stuck reason | Also stuck last round | Change in kind | Disposition |
|---|---|---|---|---|---|
| <Round> | <Slide and exhibit ID> | <Reason category from the first-viewer report> | <Yes or no> | <For a persistent slide: restructured, split, glossed on the exhibit or moved to Backup> | <Fixed when the next fresh reader passes it; Open · evidence unavailable; or open with reason> |

A fresh reader's stuck set changes a lot from round to round, so the total alone does not show progress. The persistent set, the slides stuck in two consecutive rounds, is the gate. Each persistent slide changes in kind before the next round. Rewording alone does not count. Passed requires that no persistent slide stays open without a recorded reason. A persistent stall that asks for a quantity the project never tabulated closes as **Open · evidence unavailable** once the exhibit states the gap and its reason; the request moves to “Would like to see”, and the stall does not block Passed. Keep “Would like to see” requests in a separate list. They ask for more analysis, are not stalls, and close as done, set aside with a reason, or open with the missing source. List remaining open findings, the persistent set and the reason for each open stall in the handover.

## Weak claims

| Slide | Kind | Claim as shown | Disposition | Decided by |
|---|---|---|---|---|
| <Slide> | <Reference point, reason, stops short, credited to one part, or wider than measured> | <Wording> | <Fixed, softened or open, with the new wording or reason> | <Builder for an added reference point or reason; study owner for softening a scientific claim> |
