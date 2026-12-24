# Figures for Annals of Internal Medicine

Annals sets no fonts, sizes, colours, panel layout or panel letters, and it restyles accepted figures. Check the journal's current author instructions before submission.

## Numbers and legends

- Give confidence intervals, not standard errors.
- Give between-group differences with 95% CIs, not within-group changes, and absolute numbers where feasible.
- Give percentages one decimal when the sample is 200 or more and none below 200.
- Write mean (SD), not mean ± SD.
- Give P values three decimals from 0.001 to 0.20 and two above 0.20. Write P<0.001 below that. Use "trend" only for a real trend test.
- Report the amount of missing data.
- Start each legend with a short title written as a phrase. Define the figure's abbreviations and symbols there.
- Number figures with Arabic numerals in the order the text first mentions them.

## Files and limits

- Submit TIFF, GIF, JPG, PDF, PostScript or EPS. Draw figures as PDF (vector) or TIFF for submission. Slides keep PNG.
- Supply a short description of each uploaded figure.
- Original research usually has four to six tables and figures together. The rest goes in the supplement, which has its own numbering.
- The journal makes the visual abstract itself.

## Flow and design diagrams

| Design | Guideline | Figure |
|---|---|---|
| Randomised trial | CONSORT 2025, item 22 | Participant flow by group: randomised, received the intervention, analysed, losses and exclusions with reasons |
| Target trial emulation | TARGET, item 8 | Numbers assessed, eligible and assigned to each strategy, preferably as a diagram |
| Other observational study | STROBE, item 13(c) | Consider a flow diagram |
| Routinely collected data | RECORD, items 13.1 and 6.3 | Selection in text or a flow diagram, including data-quality filters and any linkage |
| Database study design | None | Design diagram: time around cohort entry (day 0), one box per window |

Draw the participant flow in R and place it with the Methods of the analysis it defines. Show the numbers allocated and assessed in each arm of a completed trial. Label unavailable counts as pending. For windows around an index date use the kit's grouped `designDiagram({ layout: 'boundaries' })`.

## Time-to-event figures

- Use the estimator specified for the study.
- Use `cum_incidence_png()` and `cum_incidence_diff(..., ci_newline = FALSE)` from `templates/cum_incidence.R` only without competing events. Use the same fitted population and weights for both, and put risk differences in an R table at meaningful fixed times.
- If competing events can preclude the outcome, use the study's competing-risk estimator, such as Aalen–Johansen, and the corresponding absolute contrast.
- For clustered or matched two-arm comparisons, supply the analysis's joint bounds as `joint_ci`.
- From a CohortMethod study population, `time` is `survivalTime` (days; divide by 365.25 for years), `event` is `outcomeCount > 0`, `group` is `treatment` with 1 first, and `cluster` is `stratumId`. With variable-ratio matching, give the treated weight 1 and each comparator in a stratum n treated / n comparator.
- Put a number-at-risk table under the curve.

## Other graphs

- Forest plots: a log axis for ratios with a line at 1, a linear axis for differences with a line at 0. Show the numbers per group in the columns: events and persons for a binary outcome, n with a mean or median for a continuous one.
- No pie charts, no 3-D and no bars that hide variability. Say whether an interval is an SD, a range or a CI.
- Curves are vermilion `#D55E00` for the target arm and blue `#0072B2` for the comparator. Both have at least 3:1 contrast on white and stay apart for red-green colour-blind viewers. For black print lines pass `colours = c("black", "black"), linetypes = c("solid", "dashed")`.
- Expand abbreviations in the paper legend. In a talk, say the expansion or label the mark directly.
