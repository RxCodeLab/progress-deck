# Estimate states and evidence scope

Use one fixed Status value per estimate row. Add a short qualifier after a middle dot when it identifies evidence scope, for example “Finding · development set” or “Finding · date match only”. Ask whether the intended result exists, then decide what it supports.

| Status | Use when |
|---|---|
| Design open | A decision about the population, comparator, outcome, reference standard or analysis definition still blocks specification of the target estimate. |
| Planned | The analysis and comparison are defined and execution has not started. |
| Pending | Work has started and the intended estimate is still unavailable. |
| Not estimable | The attempt is complete and the available data or method could not produce a valid estimate. |
| Preliminary | A rehearsal, unvalidated or unadjudicated estimate exists and cannot yet answer the stated question. Give the reason in the evidence scope. |
| Inconclusive | A validated estimate exists for the stated scope but cannot resolve the question at the stated precision or decision threshold. |
| Finding | A validated estimate answers the stated question for its named population and window. |

A method rehearsal on other data that stands in for an unavailable target estimate, such as public data, a single clinic or an earlier protocol, is Preliminary with a short label naming it: “Preliminary · registry rehearsal”, “Preliminary · single-clinic rehearsal”. It answers its own dataset's question, not the stated one. A superseded design's estimate that was read but not released is “Preliminary · earlier protocol, not released”. Rehearsal rows sit in their own group in the closing summary, and each rehearsal exhibit's header names the rehearsal before its numbers.

When the endpoint is proposed but the eligible population or setting is not yet chosen (no clinics or follow-up week chosen), the estimate is Design open, not Planned.

Planned and Pending turn on the study's own work, not shared groundwork. When a shared feasibility query has run but no step specific to the study has, the study's estimate is Planned, and the feasibility counts get their own row, for example “Eligible adults in the source, 2019–2024 · 1,240 · Finding · feasibility count” beside “Treatment effect on readmission · Not started · Planned”.

Identify the row's estimand and evidence scope before applying the table top to bottom. For a completed and checked analysis of a simulation question, use “Finding · simulation” if the estimate answers that question or “Inconclusive · simulation” if its precision cannot resolve it. Record the scenario and give any separate clinical estimand its own status. Use Preliminary for a simulation serving as a rehearsal or otherwise awaiting validation for the stated use. Keep a separate Evidence scope column or label for the population, window and evidence source. Give historical or supporting feasibility evidence its own scope and status alongside its claim. Keep software execution metrics in Backup.

For Design open, show the clinical question, the design choice and how it changes the intended interpretation. Use “Estimate pending” in an empty Pending estimate cell and “Not started” in an empty Planned one. On the Methods slide of a planned or pending analysis, or its Results slide when it has one, show the planned comparison and the evidence still required. On a Not estimable slide state what prevented a valid calculation. Carry the same statuses into the manifest, summary and review checks. Where a figure marks states, as the overview does, it uses these words with one fixed badge style each (`templates/status_badge.R`, and `D.badge` and `D.statusKey` in the deck library) and a key, never marks of its own such as “done” or “to do”. Put the key on the first slide that shows a badge, normally the overview; a later slide with badges may repeat it in one line. Badges may appear on any content slide, Backup included, in the same position as on main slides.

## Closing summary

The closing summary follows the Discussion slide, which says what each result means for the decision Background names. The summary records each estimate and its status, and the Discussion repeats none of its cells. A Discussion row may cite a number the summary does not show, with its source on the slide's source line. Status boards, run status and decision requests are not estimate rows. Decision requests go on one “Next decisions” slide, or two grouped by question when the size floor requires it: in the main Discussion when a Results or Discussion slide depends on the open choice, otherwise in Backup. An option the documents do not give is “not yet chosen”.

Use “Found so far” for measured results. Show “No measured results yet” when there are none. Add “Not yet measured” and one plain sentence only when a target estimate is unavailable. Include Design open, Planned, Pending and completed Not estimable attempts in that group as relevant. For Not estimable, state what blocked a valid estimate. Name new evidence or work only when there is a supported plan. If all intended estimates exist, show only “Found so far” and omit the missing-estimate sentence. Keep status and evidence scope visible in each row.

When rows use different outcomes, populations or units, arms, contrasts or times, give each row its own comparison. Use short columns such as Outcome, Compared, Result and Status, or place rows in separately headed groups with a valid common comparison within each group. Keep one synthesis row per main question, or one per question and distinct measured outcome when a question has several, and include an open secondary result when it affects interpretation or a pending decision. A planned analysis folded into its Methods slide appears here as its own row. Keep the summary's table text at 14 points or more at slide size. When it would fall below, split it across two summary slides grouped by question, both in Discussion, with the plain sentence on the last, or move rows to Backup. Move expanded lookups and supporting detail to Backup.
