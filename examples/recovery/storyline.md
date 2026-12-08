# Synthetic study storyline

## Inputs

- [Brison et al. BMJ 2016;355:i5650](https://doi.org/10.1136/bmj.i5650) · Abstract, Results and Conclusions · The trial compared usual care with and without supervised physiotherapy using a broader functional recovery measure. Retained as published context in E01.
- [Synthetic protocol](protocol.md) · v1, allocation and endpoint · Retained in the overview and Methods, E02 and E03.
- [Synthetic counts](counts.csv) · Weeks 0–4, both arms · Used for participant flow in E03, Results in E08 and E04, Discussion in E10, the closing summary in E06 and the denominators table in BK01.

## Analysis inventory

| Analysis and study question | Current source and status | Disposition and reason | Methods key | Results keys | Summary row or Backup key |
|---|---|---|---|---|---|
| What is the week-4 risk difference for walking ten minutes without ankle pain, usual care plus supervised exercises minus usual care alone? | Synthetic protocol v1 and counts. Inconclusive. | Main walking recovery block | E03 | E08, E04 | Discussion row in E10. Summary row in E06. Visit denominators in BK01. |
| Return to usual walking | Synthetic protocol v1. Design open. The threshold and follow-up time are unsettled. | Grouped with walking recovery. The endpoint complements the primary walking test in the same care groups. | Common assignment and population in E03. Outcome and follow-up choices in E09. | E09, no estimate until the design is settled. | Discussion row in E10. Design-open row in E06. |

## Recorded deck decisions

| Decision and source | Skill rule it overrides | Where it applies |
|---|---|---|
| Show the week-four comparison as a table with both arms' counts (fictional study team, protocol v1 review) | none | E08 |

- **Talk length** · 10 minutes

Audience · Clinicians reviewing a fictional pilot. The storyline self-check confirmed the input dispositions, primary analysis block and grouped secondary question, the Discussion rows and closing synthesis.

Why it matters · Supervised exercise visits cost clinic time; a walking benefit would justify offering them after a sprain, and no benefit would keep usual care alone.

## Slide plan

| Order | Key | Section | Section sub-label | Slide claim and title | Exhibit IDs | Source anchors | Display source | Scope qualifiers | Terms the reader must know | Analysis tag | Tag colour | Plain sentence | Role |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | cover | Cover |  | Walking recovery after an ankle sprain |  |  |  | Fictional pilot → subtitle |  |  |  |  | signpost |
| 2 | E01 | Background |  | An earlier trial measured broader functional recovery, not walking | E01 | Brison RJ et al. BMJ 2016;355:i5650 | Brison RJ et al. BMJ 2016;355:i5650 | Earlier trial and fictional pilot → evidence rows | Earlier comparison → supervised physiotherapy added to usual care |  |  | A walking benefit would justify offering supervised exercise visits after a sprain. | explanation |
| 3 | E02 | Background |  | The pilot focuses on walking after an ankle sprain | E02 | `protocol.md#primary-question`; `protocol.md#open-secondary-design`; `overview_brief.md` | Synthetic pilot protocol | Adults with ankle sprain and the time point for the primary outcome → nodes | Both care groups lead to two outcomes → a week-four pain-free walk and return to usual walking, with its threshold open |  |  |  | explanation |
| 4 | E03 | Methods |  | The primary comparison uses the same walking test in both arms | E03 | `protocol.md#allocation-and-endpoint`; `counts.csv`, enrollment and week four | Synthetic pilot protocol and counts | Randomized adults, 24 allocated and assessed per arm, enrollment to week four → allocation and assessment nodes | Passing → walk ten minutes without ankle pain at week four. Difference → added exercises minus usual care alone. | Walking recovery | 5D437A |  | explanation |
| 5 | E08 | Results |  | Week 4: 16/24 vs 10/24 passed; the +25-point difference is imprecise | E08 | `counts.csv`, week four | Synthetic pilot, week-four counts | Passes among 24 randomized participants per arm, week four, difference in percentage points → cells and headers | Difference → week-four pass rate with usual care plus exercises minus usual care alone | Walking recovery | 5D437A |  | reference |
| 6 | E04 | Results |  | Passes rose each week in both arms, to 16 and 10 of 24 by week 4 | E04, E05 | `counts.csv`, weeks 0–4 | Synthetic pilot, weekly counts | Each visit from enrollment to week four, passes among 24 assigned participants per arm → axes and arm headers | Weekly point → passed the test at that visit, out of everyone assigned to the group | Walking recovery | 5D437A |  | explanation |
| 7 | E09 | Results |  | The usual-walking threshold is still open | E09 | `protocol.md#open-secondary-design` | Synthetic pilot protocol | Same randomized arms, no follow-up window or denominator chosen → comparison and result cells | Self-report is proposed. The threshold and follow-up time are undecided. | Walking recovery | 5D437A |  | explanation |
| 8 | E10 | Discussion |  | What the results so far mean for offering exercise visits | E10 | `counts.csv`, week four; `protocol.md#open-secondary-design` | Synthetic pilot counts and protocol | Each question's evidence scope → question cell; no estimate repeated from Results or the summary | What it means → for the Background decision on offering supervised exercise visits. What would change that → the evidence that would move the decision. |  |  |  | explanation |
| 9 | E06 | Discussion | Summary | The estimated benefit is imprecise | E06 | `counts.csv`, week four; `protocol.md#open-secondary-design` | Synthetic pilot counts and protocol | Randomized adults, week-four risk difference in percentage points and an open secondary outcome → comparison, outcome and result cells | Primary outcome → walking ten minutes without ankle pain at week four. Open choices → threshold and follow-up time for self-reported usual walking |  |  | A follow-up assessment will measure return to usual walking once its threshold and timing are chosen. | reference |
| 10 | backup | Backup divider |  | Backup |  |  |  |  |  |  |  |  | signpost |
| 11 | BK01 | Backup | Who was counted at each visit | Follow-up denominators by scheduled visit | E07 | `counts.csv`, all visits; `protocol.md#scheduled-visits` | Synthetic pilot, scheduled visits | Assigned participants in each arm at each visit → column headers | Denominator → assigned participants per group at each visit |  |  |  | reference |
