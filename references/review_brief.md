# Review briefs

Keep the verbatim user request in authorized storage. Give reviewers only the listed materials and keep patient-level files and note text out of the review environment. Use packet-relative references. The launcher uses the same checks shown below and records the SHA-256 of each staged file. It stages the same packet and prompt for any reviewer: Codex, headless Claude, a Claude subagent or another approved model or person. See [stage and launch reviewers](workflow.md#stage-and-launch-reviewers).

## Storyline

> <Verbatim request for the stored brief.>

Supply the storyline with its recorded deck decisions, input dispositions and analysis inventory, plus authorized scope and source excerpts the reviewer can check independently, `storyline_evidence.md` when there is one, and the output of `deck.sh titles`. Use `--storyline` and one `--evidence` flag per file.

<!-- prompt:storyline -->
Check the storyline, input dispositions and analysis inventory against the authorized scope and source evidence. Read the Recorded deck decisions table first: where a recorded user decision overrides a skill rule, check the slides against the decision and do not flag the deviation from the rule. Flag a missing named input unless it was explicitly set aside with a reason. For each inventory record verify its main Methods and Results slides, its visible place in a named parent's block, its fold into a Methods slide plus a summary row (an analysis with no result yet), or its Backup destination with a one-line reason, which may be the final “Analyses not shown” slide; no record leaves the deck. Check that the overview shows every outcome covered by the main blocks, including grouped or unavailable outcomes. Verify that all Methods precede all Results and both use the same analysis order. Check that each row's Section is its paper section, with the overview in Background and the closing summary in Discussion, and that each claim title fits one line: flag width only where the staged title-width report shows a failure, not by counting characters. For two questions, check Methods A → Methods B → Results A → Results B. Check each main comparison for arms, estimand, time point, estimate and uncertainty or an explicit unavailable state. Check population-defining flow in Methods, including allocated and assessed per trial arm or a pending label for unavailable counts. Verify that summary rows identify their own comparisons where needed. Flag diagrams that restate their title without showing a relationship, choice or sequence.

Check that Background states, for each main question, the gap and why the answer would change care or practice, in one table with a row per question when there are several. Check that each Results title states the observed result, such as counts or direction, its comparison base and, for an estimate, its precision: the interval, or “imprecise” when the interval includes no difference. A measure without an interval gives its count and base, with “no sampling interval” in the exhibit header for an exact or analytic value (a simulation's expected value) and “no interval computed” for whole-run agreement, a census count or a sampled estimate whose interval was not computed; do not ask for a new interval analysis. A long title keeps the estimate, interval and contrast and moves population, scale, a required label such as “rehearsal” or the dataset name, or a second panel's numbers to the first header line, never to a note. Several parallel estimates may be titled by direction and count (“higher at all 4 visits”) with every value in the header line. A verdict appears only where the evidence supports it. Where a direction or share reported as observed awaits adjudication, or what a record means is unconfirmed, the exhibit should state the open alternatives and what decides them, not a verdict, and the title, summary and Discussion should describe the record rather than a reading of it. Flag a Results slide that would hold only pending cells: it folds into its Methods slide and a summary row. A labelled rehearsal or an earlier design's result for the same outcome keeps its Results slide beside the pending target column. Check for a Discussion slide before the closing summary with one row per part or question, saying what the result means for the decision Background names and what would change that, and one row group per decision when there are several. The Discussion and the closing summary must not repeat the same cells: estimates stay in Results and the summary. Each expectation in a Discussion row cites its source in that slide's Display source, the printed source line, not only in its Source anchors. Flag a planned table that cannot hold 14 points in its slot, about five rows of prose or cells past two lines, so it splits before building.

Review “Terms the reader must know” on each slide. Every data source (what, where, years), diagnosis or drug code, working name and abbreviation needs a plain gloss on the exhibit where it first appears, including a working name inside a cited document title. Flag working terms, undefined field terms, claim-critical definitions planned away from their exhibit elements and slide-number pointers inside an exhibit; exhibits link by a named estimate or a frame label defined once. Outside the Order column, the storyline refers to slides by their keys, never by number. Flag a Display source that carries file or row anchors. Reject process material in the main sequence: status boards, run status, version history, implementation detail and decision requests presented as Results. Planned analyses must be tagged as planned. Decision requests belong on one “Next decisions” slide, or two grouped by question when the size floor requires it: in the main Discussion when a Results or Discussion slide depends on the open choice, a Discussion row naming it included, otherwise in Backup. An option the documents do not give reads “not yet chosen”; flag invented options. A Design-open Results slide stays in Results when it states what the open choice does to the estimate. A request for the audience to choose belongs on Next decisions.

Check that every slide's applicable unit, time window, sample scope and denominator were settled from the sources before the plain-language pass. Verify that the proposed wording keeps those qualifiers in exhibit labels, group headers, axis titles or flow rows. Check for one denominator definition per main exhibit and a separate compact flow exhibit for a change of denominator. When Results use more than one sampling frame, check for one Methods exhibit listing every frame with its unit and n, and for a cited query or design text behind any “same sample” claim. Check numbers and facts outside the inventory's verified list against `storyline_evidence.md`.
<!-- /prompt:storyline -->

## Content

> <Verbatim request for the stored brief.>

Supply verified slide images, storyline, manifest and independently checkable, authorized aggregate or reference evidence. Use `--check-run`, `--storyline`, `--manifest` and one `--evidence` flag per file. Use `--prior-scope` for changed claims. A follow-up launched with `--prior` against a different render identity requires that file. Include the prior wording and relevant scope qualifiers. The coordinator records the rendered wording-policy check.

<!-- prompt:content -->
Check outcomes, comparison, reference standard, units, denominators, windows, intervals, estimate status, evidence scope and citations. Trace numbers through the manifest to the staged independent evidence. Confirm that the primary Results exhibit matches the Methods contrast, estimand and time point and shows its estimate and uncertainty or explicit unavailable state. Confirm signs, labels and arrow semantics. Read each claim-critical definition at the exhibit element it defines. Check that each data source, code, working name and abbreviation is glossed in plain words where it first appears, source credits included. Flag overclaims and underclaims. A Results title states the observed result, its comparison base and, for an estimate, its precision. Flag a title whose counts or direction imply more than the interval supports, and a verdict the evidence does not support, including one added to make a title easier to read. Flag a Discussion cell that repeats an estimate or status cell of the closing summary, and a Discussion expectation with no citation on the slide's source line. Count the items a title enumerates (“three checks”, “two routes”) and flag a title whose count differs from the items drawn.

Compare each changed slide with the prior wording and scope qualifiers in the prior-scope file and with the approved storyline. Flag every qualifier lost in the change: unit, window, sample, denominator or term definition. A qualifier that does not fit belongs in the exhibit header, not in a note.
<!-- /prompt:content -->

## Design

> <Verbatim request for the stored brief.>

Supply verified slide images with `--check-run`. The launcher also stages the check run's `deck-text.md`, `deck-theme.txt` and `render-layout.txt` from round 1. The launcher selects `DESIGN_KB`, else the one-line path in `$PROGRESS_DECK_HOME/design_kb_path`. If the selected checklist is unavailable, it stages the [bundled checks](design_checklist.md) for feedback only. A Design KB review needs authorized supporting evidence for the checklist rules via at least one `--evidence` file. Bundled feedback uses the rendered slides as its evidence and cannot pass the design gate. The launcher adds one line naming the staged checklist. For a Design KB file it gives the build date and SHA-256 and says the review can pass. Only for the bundled fallback does it ask for “design reviewed against the bundled checks only, not a pass”.

<!-- prompt:design -->
Use the staged checklist on the verified slides. For Design KB, apply sections **0**, **A**, **B** and applicable **C** and follow the checklist's evidence requirements. Cite each applicable rule ID and its required supporting reference. Look for legibility, hierarchy, density and readable definitions next to the elements they explain. Flag issues with slide numbers and supporting evidence. Read font sizes, colours and contrast from deck-theme.txt and native words and alt text from deck-text.md when they are staged, rather than estimating them from pixels. A table split across slides to keep 14-point text is not a density finding: the size floor wins over varying the frame, though a table that could become a chart or a flow without losing content may be named. Estimate states are marked only with the shared status badges and a key. The section order Background, Methods, Results, Discussion follows the paper and is fixed. Do not report the order of sections, or Methods before Results, as a finding. Review the design within that order.
<!-- /prompt:design -->

## First viewer

Use a fresh reader in every deck round from round 1, independent of content and design. The brief is close to the one an outside before/after scorer uses: main-slide images only, with no storyline, sources or earlier reviews. Stage the scorer's audience wording when the two counts should compare directly. Keep some part of the outside scorer's brief, such as its persona or structure questions, out of the in-loop brief, so the deck is not tuned to the instrument that judges it. The reader must also be free of project context. Run it as [headless Claude or Codex](workflow.md#stage-and-launch-reviewers) from the packet folder; a real headless run loaded only the user-level instructions. The packet must sit outside any project checkout, or the reader loads that project's instructions; the launcher refuses such a folder. An in-session subagent sees the project's instructions and memory, so record “reader had session context” in the handover if one was used. The coordinator supplies the numbered approved storyline via `--slide-plan` to verify the last main-slide title and the count before attaching only the verified main-slide images in order. Fill in the audience in this prompt.

<!-- prompt:first-viewer -->
You are seeing these slides for the first time as <audience>. Use only these images. For every slide write one row: the slide number; the claim the slide makes, in one sentence of your own words, or “cannot tell”; stuck, yes or no; and if yes, why: an unexplained code, name or abbreviation; too much text to read in the time a slide is shown; meaning pieced together from scattered sentences; a figure without its point stated; numbers without a denominator or population; text too small to read on a projector; or other.

Wanting to see more analysis is not being stuck. List such wishes separately under “Would like to see”, with the slide number.

Then retell the study in at most six sentences: the question, why it matters, how it was studied, what was found and what it means. Name the parts you could not retell from the slides.

Start the report with the number of stuck slides, the number of “cannot tell” slides and the parts missing from the retell. Count each stuck slide as Important.
<!-- /prompt:first-viewer -->

For the short pass after a post-cap fix, `--slides` stages only the changed main slides and the launcher replaces the retell with a note that these are only the changed slides; record the stuck and cannot-tell counts. Keep the user request, sources, storyline, findings and earlier reviews outside this packet. The coordinator binds the unaided report to the render identity without supplying extra context. In the fix log, the coordinator records each stuck slide as fixed or open with a reason. “Would like to see” items are kept separately as requests for more analysis and are not stalls.

## Weak claims

Run once, with a fresh reviewer on the round-3 render, so that round 4 reviews its fixes. If content and design pass before round 3, run it on the passing render and review its fixes in one more checked round. Stage the slides with `--check-run`, plus the project documents that can supply reference points and reasons as `--evidence`. Weak claims are not severity-gated. Each closes in the fix log and handover as fixed, softened or open. Softening a scientific claim changes what the study says, so the study owner decides it. The builder applies only the owner's decision.

<!-- prompt:weak-claims -->
Read the slides and list every weak claim, one line each with its slide, the kind, the claim as shown and what would make it hold. Look for five kinds:

1. A claim that needs a reference point to mean anything: an accuracy figure with no human-agreement benchmark, a rate with no comparison base, a change with no baseline.
2. A design choice shown without its reason: why this data source, population, dictionary, model, threshold or setting.
3. A claim that stops short of what matters: an intermediate measure presented as the benefit, such as processing time presented as workload saved.
4. An effect credited to one component when several things changed at once.
5. A conclusion worded more broadly than what was measured: a wider population, setting, outcome or time than the evidence covers.

For each, say whether the staged documents supply what is missing, naming the file and section, and propose one action: add the reference point or reason, soften the wording, or record it as open. Say where an added reference point or qualifier goes: the exhibit header line first, then a labelled row or the subtitle, then Backup with a named link; never an extra clause in the title or body text. Give no severity.
<!-- /prompt:weak-claims -->

## Likely questions

Run in two stagings before handover, each with a fresh reader. Save the result as `likely_questions.md` beside the deck, not in it.

1. **Questions.** Stage the main slides only, with `--check-run`, `--slide-plan` and two or three senior-reviewer `--fields` (not `--audience`) that match the study, for example “biostatistics; pharmacy practice; pharmacovigilance”. No documents enter this packet. Use the same context-free reader as the first viewer.
2. **Answers.** Stage the saved questions with `--questions`, the slides with `--check-run` and the project documents as `--evidence`.

<!-- prompt:questions -->
You will meet the presenter about these slides. Read them as a senior reviewer from each of these fields in turn: <fields>. Use only the slide images.

For each field, write the questions that reviewer would ask, one per line with its slide number, most probing first, about five to eight per field. Include questions about the comparison base, the data sources, why each design choice was made, what a number would need to mean something, and what the results so far do not show.
<!-- /prompt:questions -->

<!-- prompt:answers -->
The staged file questions.md lists questions senior reviewers asked from these slides alone. Do not change, merge or drop the questions. Draft a short answer to each from the staged documents and give it one status:

- **Confirmed**: the documents answer it. Name the file and section.
- **Presenter to confirm**: the documents suggest an answer that the presenter must check. Name the anchor and what needs checking.
- **Not answered**: the documents do not answer it. Say what would answer it.

End with two lists. **Top 10**: the questions most likely to be asked, in order. **Can pre-empt**: questions that one added line on an existing exhibit or in the speaker script would answer, with the slide and the line. Never propose a new slide. A line added to a slide needs the rendered check re-run.
<!-- /prompt:answers -->

## Return format

<!-- prompt:report -->
Return Important and Nit counts first, with the supplied revision. For each finding give its severity, slide or storyline row, visible issue, source anchor or rule with supporting reference, and suggested fix. For a design review include the checklist file, build date and SHA-256. List any unchecked anchors or rules as Pending with the missing evidence. A missing check leaves the gate open. Group repeated findings and list every affected slide.
<!-- /prompt:report -->
