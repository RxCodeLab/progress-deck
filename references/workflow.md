# Deck workflow details

## Deck folder

Resolve and record the working deck folder and its restricted counterpart before writing. Follow the user’s paths or the study repo's established conventions in full, including the parent, dated folder name, and git-ignored location. The names below are fallbacks for a repository without a convention. Keep earlier shown decks and their sources in place.

```text
docs/decks/YYYY-MM-DD_progress/
  storyline.md           recorded deck decisions, claim order, slide keys, exhibit IDs and exact source anchors
  storyline_evidence.md  excerpts with file and line for numbers and facts outside the inventory's verified list
  figure_manifest.md     exhibit definitions, provenance and verification
  deck_codes.txt         working codes that fail the check
  deck_banned.txt        process wording that fails the check
  deck_allow.txt         optional slide-specific exact exemptions
  build_figures.R        reproducible export from the study's analysis files
  build_deck.js          ordered slide assembly with the shared library
  paperbanana/           style, design briefs, candidate runs, A/B packets and decisions
  figures/               safe R outputs and approved figure images
  review_briefs/         authorized working briefs and the stored verbatim request
  reviews/               storyline and deck findings by round
  fixlog.md              finding dispositions, qualifier diffs and first-viewer stalls
  likely_questions.md    questions a senior reader would ask, with drafted answers (kept out of the deck)
  render/vN/check.*/     retained PowerPoint, PDF, PNGs, layout report, main contact sheets and policy
  progress_vN.pptx       one file per shown version; the build refuses to overwrite it
  README.md              inputs, paths, commands, fonts and handover status
```

Keep patient-level or restricted material in the resolved git-ignored counterpart. If the repo has no restricted convention, a dated folder under `local/decks/` is one possible default if the repository ignores it. Verify representative output paths with `git check-ignore` and confirm `git ls-files -- <restricted-path>` reports nothing already tracked. Use the authorized restricted location for derived assets, check output and review files when they carry restricted content.

In this two-root example, the dated folders are already resolved. The build script accepts an output filename and the policy is cleared to reside with the storyline. Neither the build nor the check depends on either folder's basename.

```bash
(
  cd "$DECK_DIR"
  "$SKILL_DIR/scripts/deck.sh" build build_deck.js "$RESTRICTED_DIR/candidate.pptx"
)
"$SKILL_DIR/scripts/deck.sh" check --config-dir "$DECK_DIR" --slide-plan "$DECK_DIR/storyline.md" \
  "$RESTRICTED_DIR/candidate.pptx" "$RESTRICTED_DIR/renders"
```

Stage only the approved slide images, storyline, manifest and aggregate source slices needed for the particular review. Stage the neutral audience prompt alone with the images for a first viewer. Keep the original verbatim request in authorized storage and express cleared review requirements in the storyline or lens prompt. Run reviewers where only authorized materials are available, with no original patient-level files or clinical notes in the review package or accessible working tree. Keep the corresponding lens pending if there is no approved route. PaperBanana gets only cleared design text as described in its [guide](paperbanana.md).

## R exhibits

Use a null, memory or scratch graphics device for font measurement before building grid objects. Open the intended output device before plotting and close devices on exit. Run figure scripts in the configured output or scratch folder and check that no default `Rplots.pdf` or `Rplot*.png` appeared in the repository.

- Use versioned analysis artifacts. R reads validated aggregate outputs and draws the quantitative exhibits. Literature and protocol values use verified references with an exact anchor, units and version in the manifest. Set those numbers in R too. Keep numbers in the R figures and tables. Give each output a unique PNG filename, even across folders.
- Export at intended slide size on white with `ragg::agg_png`, typically around 220 dpi. Start with about 12.3 by 5.4 inches beneath the title or half the width per panel. Check type at its actual placed size.
- Use `templates/table_grob.R` and `table_png(df, file, notes = ..., indent = ..., bold = ..., spanners = ..., groups = ..., header = ...)` for exact lookup, with short cells and essential definitions in their rows or headers. `groups` draws a group heading across every column, so a scoped heading (“Found so far · development set”) neither widens nor wraps the first column, and `wrap` leaves those rows alone; `summary_table_png` uses it. `header` draws scope lines in regular grey above the table (“Adults starting drug A, 2019–2024 · no interval computed”), so a qualifier never becomes a bold row that outranks the column headers. Rows are sized from the line pitch measured in the table's font, so cells of three or more lines stay inside their rules. A spanning header wider than the columns it spans widens them evenly by the shortfall, since text clipped inside a PNG never reaches the layout report; with a slot, the size floor then decides whether the wider table still fits. For every main-slide table pass the slide slot, `slot = c(12.3, 5.2)`: the function prints the fitted size and stops below 14 points (`min_pt`). Then split the table across two slides grouped by question, or move rows to Backup; a Backup table may split to keep its body size too. Page long references into Backup. Use `csvTable` only for legacy R-exported Backup tables. Split a table that fails the rendered legibility check.
- Use `templates/design_diagram.R` and `design_diagram(rows, entry = ..., file = ..., notes = ...)` for measured study timelines. Draw one row per distinct window. Window headings wrap to their box, a narrow window's text goes on the side with room for it, and the cohort-entry heading stays on the canvas when day 0 sits near the left edge. Use a participant flow to show exclusions and missingness where applicable. The concept template in `templates/concept_diagram.R` takes node coordinates, labels and directed edges for study maps and evaluation schematics. It runs `check_connectors`, which fails an arrow that does not start and end on its boxes' edges or whose shaft is shorter than 0.12 inch beyond the head. Call it from a study's own diagram code too, after boxes grow to fit their text. Give nodes a `status` column to mark estimate states with the shared badges and a key (`templates/status_badge.R`, sourced first); the overview uses these, never marks of its own.
- Use the 1 − Kaplan–Meier helpers `cum_incidence_png` and `cum_incidence_diff` only when competing events do not preclude the outcome. Pass the analysis population, factor with target first, analysis weights and cluster IDs for matched sets or other clustering. Inspect risk counts and use uncertainty from the fitted analysis. A two-arm call to the difference helper with cluster IDs requires the analysis's joint interval. See the [matched recipe](#matched-risk-differences). When competing events can preclude the outcome, use the analysis’s competing-risk estimator, such as Aalen–Johansen, and its corresponding absolute contrast. The fit, curves, bands and risk counts use the same participants with positive weights; counts are unweighted within that fitted population. See the [Annals guidance and examples](annals_figures.md). The [colour survey](curve_colours.md) describes published practice. Apply the deck's own group assignments.
- Draw comparable panels with a matched canvas, panel margins and tick labels in R. Prefer a single multipanel PNG. For separate panels, export the same pixel canvas and margins and set `sharedWidth` in inches on `figSlide`. This uses one physical width and height independently of embedded DPI. R controls ticks and axes.
- `loadFigs` places every PNG untrimmed by default, so the canvas drawn in R is the canvas on the slide. Trimming once removed light tinted bands with their text and shifted the start lines of panels meant to align. Use `{ trim: true }` only for a figure with plain white margins, usually in Backup. It removes near-white edges only.

## Study-design recipes

| Study type | Methods exhibit | Results exhibit | Backup |
|---|---|---|---|
| Cohort or trial | Eligibility and assigned groups, index, washout or covariate windows when applicable, outcome and follow-up. Show selection, attrition and missingness when they define the population. In every completed trial show numbers allocated and assessed per arm, even with complete follow-up. Mark counts pending if unavailable. | Show the contrast for the analysis's population and follow-up. Use rising cumulative incidence and risk sets only for appropriate event-time outcomes. | Extended definitions, diagnostics and nonessential sensitivity detail. |
| Validation, diagnostic accuracy or reader comparison | Eligible unit and sample, date or decision anchor, reference standard and adjudication, held-out evaluation setup, readers and what each sees, comparator and unit of analysis. For prediction, identify the common evaluation times or cases and prevent overlap with training. | Show paired or per-reader agreement or accuracy with uncertainty that matches the unit and dependence. State the denominator for every metric, including missing or unscorable cases. Keep distinct patient, record and time-window counts visibly separate. | Scoring rules, full cross-tabs, other thresholds, technical pipeline details and secondary diagnostics. |
| Feasibility | Sample, planned workflow and clinical decision, what is eligible for verification, comparison or target threshold, and time window. | Report tested, eligible and completed counts with their own denominators. State exactly what a local or rehearsal result establishes and which target estimate remains open. Include intervals when meaningful. | Run timings, implementation steps, system status, detailed task logs and reconciliation tables. |

## Matched risk differences

Read the analysis's joint 95% bounds for the same risk-difference estimator, population and times. The CSV supplies `time, lower, upper`, with bounds as proportions. The direction is the first factor level minus the second. Verify matched-set IDs and compare the outputs against the analysis table before including the figure.

```r
# joint bounds exported from the matched-set analysis for starts minus comparison
joint <- read.csv("analysis/paired_risk_difference_ci.csv")
arms <- factor(matched$arm, levels = c("Starts", "Comparison"))
tab <- cum_incidence_diff(matched$time, matched$event, arms, times = joint$time,
                          weights = matched$weight, cluster = matched$set_id,
                          joint_ci = joint, ci_newline = FALSE)
table_png(tab, "figures/risk_difference.png", notes = attr(tab, "note"))
```

The helper screens default arm and difference intervals for sparse support. It requires at least five observed events and five people known to be event-free at the requested time per arm contributing to a default interval. It omits nonfinite, degenerate or out-of-range default bounds. A point estimate may still appear with “CI not estimable” and the reason beneath the table. Supply validated bounds from the same analysis using `arm_ci` (`group, time, lower, upper`) and `joint_ci` (`time, lower, upper`). For an explicitly unavailable analysis interval, use two `NA_real_` bounds and a `reason` column. Invalid supplied bounds fail before formatting.

The curve uses the same support and bounds checks for default bands. Keep the point curves and numbers at risk and display the reason where bands are unavailable. To show validated analysis bounds in place of the default bands, draw them directly from the same analysis used for the table.

Use `ci_newline = FALSE` on main slides. Reserve two-line cells for a verified readable Backup layout. If the fitted analysis uses a different risk-difference estimator from the helper, render the analysis estimates and bounds together directly.

## Results and summary

Show the same arms, estimand and time point specified in Methods together in the primary Results exhibit. Give its estimate and uncertainty or explicit unavailable state. Use longitudinal plots and other measures as supporting evidence. Use the closing table to synthesize the comparison.

Before the closing summary, build the Discussion slide as an R table with `table_png(..., align = c(0, 0, 0))`, left-aligned with prose cells of at most two lines. Give one row per part or main question, a “What it means for <the decision Background names>” column and a “What would change that” column. Cite the source of each expectation a row states on the slide's printed source line, from the storyline's Display source. Do not repeat the estimates or statuses of Results and the summary. State open forks as alternatives with what decides them, and give no verdict beyond the evidence. With several decisions, give each its own row group. If decisions are requested, put them on one “Next decisions” slide, or two grouped by question when the rows cannot hold 14 points on one: after the Discussion when a Results or Discussion slide depends on the open choice, a Discussion row naming it included, otherwise in Backup. Give each its documented options and what each changes, or “not yet chosen” when the documents give none. The Discussion and the closing summary may also run to two slides grouped by question; the plain sentence goes on the last summary slide.

Use `summary_table_png(found, file, unmeasured = ...)` to group the rows. Add the missing-estimate sentence only when the table has unmeasured rows. Use [the status rules](status.md#closing-summary) for completed and not-estimable outcomes.

## Build

Install the runtime with `scripts/setup.sh` on Linux. See the repository README for dependencies. Use the [synthetic walkthrough](../examples/recovery/README.md) and its builder as a starting point. Set slide titles and citations from the reviewed storyline and filenames from the manifest. Print each slide plan's Display source as the slide's source line; its Source anchors column holds anchors for reviewers and is never printed. Pass `section` from the slide plan's Section column on every main Background, Methods, Results and Discussion slide, and `sublabel` from its Section sub-label column where there is one (“Discussion · Limitations”). Pass `analysis: { name, colour }` for a consistent 14-point Methods and Results tag. They share the header line above the title, “Results · Walking recovery”: the section label and sub-label in grey, the tag in its colour. Without a tag the line shows the label alone. The title keeps its full width. Keep the tag's meaning distinct from arm colours. With many analyses, colour tags by question group, within the contrast floor in rule 11. On a Backup slide pass `backup: 'question'` for a “Backup · question” header line under its own object name; the check accepts it on Backup slides only. Place any full-width diagram drawn to the concept canvas, R diagrams included, with `conceptSlide`: `figSlide` starts lower (1.3 inches against 1.12) and does not enlarge, so the diagram shrinks. Exhibit IDs follow one pattern, a capital letter, a number and an optional lower-case part letter (`E01`, `E02c`), exported as `makeDeck.EXHIBIT_ID` for a build script's own checks. For a deck in another language, pass `sectionLabels: D.sectionLabels('<storyline folder>/deck_sections.txt')` to `makeDeck`; the check reads the same file from the policy directory.

```js
const makeDeck = require('deck_lib');
const D = makeDeck('progress_v1.pptx', { title: 'Study progress' });
await D.loadFigs(['figures', 'figures/aligned']);   // untrimmed by default
D.conceptSlide({ title, fig: 'overview.png', alt, src });
D.figSlide({
  title: resultTitle, figs: ['a.png', 'b.png'], labels, alts,
  sharedWidth: 5.8, src: resultSource
});
await D.write();
```

| Call | Behaviour |
|---|---|
| `makeDeck(out, { title, author, font, slideNumbers, maxScale, lang, sectionLabels, sourceSize })` | Creates a 16:9 deck. `sectionLabels` maps the section keys and the Backup word to display labels, English by default; `makeDeck.sectionLabels(file)` reads them from `deck_sections.txt`. `sourceSize` sets the source line, 9 points by default. Arial and slide numbers are the defaults. Use `lang: 'ko-KR'` for Korean and a font with the required glyphs. Text runs carry `lang="ko-KR" altLang="en-US"`. For custom `pres` calls pass the same language explicitly. |
| `await D.loadFigs(dirOrDirs, { trim })` | Loads PNGs by unique filename, keeping the whole canvas by default. Pass `{ trim: true }` to remove near-white margins from figures without tinted edges. |
| `D.titleSlide(title, sub, foot)` / `D.sectionSlide(title, { backup: true })` | Plain title and marked section divider. Use the marker for a nonempty Backup in any deck language. |
| `D.figSlide({ title, sub, figs, labels, alts, note, src, analysis, section, sublabel, backup, maxScale, sharedWidth })` | Places PNGs in equal columns. The automatic main-slide limit is two exhibits. Default scale is capped at the drawn size. `sharedWidth` overrides each DPI cap for untrimmed, equal-pixel canvases. Source accepts a string or a list. |
| `D.conceptSlide({ title, sub, fig, alt, note, src, analysis, section, sublabel, backup })` | Centres one concept PNG in the full available area below the title, preserving its aspect ratio and allowing enlargement. Give it descriptive alt text and review internal label size before use. |
| `D.badge(s, status, x, y, { h, fontSize })` / `D.statusKey(s, statuses, x, y)` | A status badge in the fixed style of its estimate state (`makeDeck.STATUS`, the same as `templates/status_badge.R`), and a row of them as a key. Any other word fails. |
| `D.newSlide()` / `D.title(s, t, sub, analysis, section, { sublabel, backup })` / `D.fig(s, name, x, y, w, h, alt, maxScale)` / `D.src(s, text)` / `D.cap(s, text, x, y, w, h)` | `cap` sizes for explicit lines by default. Give it an explicit height when notes wrap. Building blocks for a custom layout. `fig` returns the placed `{ x, y, w, h }`. Dimensions are inches on a 13.333 by 7.5 canvas. Colours are hex without `#`. |
| `D.revealSteps(slide, boxes, { colour, width })` | Progressive reveal for a slide that must stay dense. `boxes` lists, in click order, `{ x, y, w, h }` in inches or `{ of: k, x, y, w, h }` as fractions of the k-th placed figure's canvas. The first view in the slide show is the complete slide. Click k outlines step k and clears step k − 1. `write()` adds the click timing. |
| `D.csvTable(s, rows, { headRows, columns, fontSize, rowH })` | Legacy Backup layout for R-exported rows read with `makeDeck.csvRows(file)`. Check rendered table depth. |
| `makeDeck.csv(file)` / `await D.write()` | Read named CSV values exported by R and write the finished PowerPoint. |

Run `<skill-dir>/scripts/deck.sh build build_deck.js` from the folder its relative paths assume, usually the dated working folder. Rebuild after a source image changes because the image is embedded. The build refuses to overwrite an existing `.pptx`, so a forgotten version bump cannot replace a reviewed deck. Name each shown version's file, or pass `--force` (`deck.sh build --force build_deck.js`) to rebuild an unreviewed draft in place.

### Progressive reveal

When a slide must stay dense, for example a four-step decision path the reader needs to see whole, build it once and add `D.revealSteps` instead of splitting it. Give step boxes as fractions of a placed figure's whole canvas, white margins included, for example `{ of: 0, x: 0, y: 0, w: 0.25, h: 1 }` for the first quarter of the slide's first figure. `figSlide` and `conceptSlide` keep each figure's placed box in inches on `slide.placed`. Absolute boxes in inches also work, for example from the placement `D.fig` returns. Dimming overlays are not used, because static renders always show them. The static render used by `deck.sh check`, the contact sheets and every reviewer shows all step outlines at once. Reviewers therefore judge the complete slide, which is also the first view in the slide show. The check counts the slide once, applies the usual limits and fails if numbered `Reveal step` outlines lack their click timing or if an outline edge cuts through a native text box. The outlines are drawn over the whole slide, so make each step a band that crosses no text. A diagram's node coordinates are not canvas fractions once a heading or foot takes space; have the figure code write the step boxes, for example with `reveal_steps_json(png, boxes, width, height)` in `templates/concept_diagram.R`, and read them in the build. The slide text file marks the slide with its number of steps. Record the click order in the manifest or the speaker notes, not in the storyline's Plain sentence column, which prints as the subtitle.

## Fix rounds and handover

Complete the independent storyline review before building. It follows the deck's cap and handover states. Review up to four rounds, and record **Passed** (zero Important), **Capped** (round four ended with Important findings open) or **Capped with targeted fix** (the coordinator verified concrete fixes to the capped storyline). Items that need the study owner's decision, such as cohort, outcome, comparison or exclusion definitions, go to the owner before building. Building may then start from a capped storyline once the remaining presentation items are listed with a reason each. Carry those items into the deck reviews and the handover. Use the [briefs](review_brief.md) and verify that every staged source anchor resolves inside the authorized packet. Bind the storyline report to its revision. For the deck reports use the SHA-256 of the completed `check.json` as the render identity.

### Stage and launch reviewers

Use `deck.sh review` from the coordinator's directory. Give it an empty packet directory with a neutral name outside every project checkout, and a fresh launch-record path outside the packet. A reader started inside a checkout loads that project's instructions, and a path that names the project gives a first viewer context. The launcher refuses a packet under a folder holding `.git`, `CLAUDE.md`, `CLAUDE.local.md` or `AGENTS.md`. Pass `-` as the packet to let it make one under `$DECK_SCRATCH`, else `$TMPDIR`; it prints the path. A default `mktemp -d` inside the deck folder lands in the repository and is refused. The tool stages approved source files after verifying and copying the ordered rendered PNGs. It writes the prompt beside the launch record and records the SHA-256 of every staged file. Staging is the same for every reviewer. Only the hand-over differs. The first viewer and the questions step must not see project context. Copy everything such a reader needs into the packet; the launcher already copies the slides and staged files.

- **Headless Claude.** Pass `--reviewer claude-headless`, or a settings file with `"runtime": "claude-headless"` and optional `model`. This is the Claude path for the first viewer and the questions step. The launcher writes a command that runs from the packet folder: `cd <packet> && env -u CLAUDECODE -u CLAUDE_CODE_SESSION_ID claude -p --no-session-persistence --permission-mode acceptEdits --allowedTools "Read,Write,Glob" -- "<prompt>"`, with the reply saved at the report path. Clearing the two variables keeps a launch from inside an agent session from linking to it. `--run` executes it. This path has been run for real, from a coordinator's plain shell, on three decks. A probe from an empty folder reported that the only instruction file it loaded was the user-level CLAUDE.md, with no project CLAUDE.md, no memory and no project or study names. The reader replies on stdout. It may write only inside the packet's `out/` folder. The empty `.claude/` folder headless Claude creates in its working folder is ignored while it holds no file; `--run` re-hashes the staged files afterwards and fails if any changed, and `deck.sh review check-packet RECORD` does the same after a manual run. An agent session's safety classifier may refuse the launch. Then the coordinator runs the printed command in a plain terminal, saves stdout at the report path, and runs `check-packet`. The `--bare` flag would also skip the user-level files but needs an API key instead of the logged-in account. Use it only where one is configured. A headless run keeps no session, so it serves fresh lenses only.
- **Claude subagent or any other reviewer.** Pass `--reviewer NAME`, for example `--reviewer claude-subagent`, or a settings file with `"runtime": "NAME"` and optional `model` and `effort`. The launcher prints the packet folder, the prompt file, the number of slide images and a report path beside the launch record. The prompt names the working folder and the image order. Give the reviewer the prompt text verbatim and save its reply verbatim at the report path. The prompt's “open nothing outside it” is an instruction, not a restriction. An in-session subagent also inherits the session's project instructions and memory. Use it for storyline, content and design, where the staged evidence carries the context anyway. Keep one subagent per content or design lens across rounds and continue it with its agent ID, passing `--prior` and `--resume ID` so the record names the continued reviewer. If a subagent served as first viewer or questions reader, record “reader had session context” in the handover. A person can review the same packet.
- **Codex.** Use a settings file with `model`, `effort` and optional `config`, a list of `key=value` overrides. `"runtime"` defaults to `codex`. The launcher also writes the exact command, and `--run` executes it from the packet. Keep the non-Git flag and read-only configuration. The generated command reads the prompt on stdin. Use `< /dev/null` for a command with the complete brief supplied as an argument so it never waits for input. Capture `thread_id` from `thread.started` for reusable reviewers.

Use an approved host and model endpoint. Network access or application startup may require launching outside the agent sandbox in the authorized environment. Pin the series settings once. Pin the full Design KB checklist and its build date or commit once for the series. Checklist lookup is `DESIGN_KB`, else the one-line path in `$PROGRESS_DECK_HOME/design_kb_path`, else bundled feedback only if the selected file is unavailable. See [configuration](../README.md#design-checklist). Pass `--design-version` when known and `--design-sha256` to verify the pinned file before staging. The launcher records the checksum as the version when no revision is supplied. Give each reviewer only the cleared inputs shown below. Keep packet references relative to the copied files and verify the excerpts match their source anchors.

```bash
deck="$SKILL_DIR/scripts/deck.sh"
evidence=(--evidence "$SCOPE_EXCERPT" --evidence "$PROTOCOL_EXCERPT" --evidence "$AGGREGATE_ROWS")
"$deck" review storyline "$STORY_PACKET" "$STORY_RECORD" --reviewer claude-subagent \
  --storyline "$STORYLINE" "${evidence[@]}"
"$deck" review content "$CONTENT_PACKET" "$CONTENT_RECORD" --settings "$SETTINGS" \
  --check-run "$CHECK_RUN" --storyline "$STORYLINE" --manifest "$MANIFEST" \
  --evidence "$AGGREGATE_EXCERPT"
"$deck" review design "$DESIGN_PACKET" "$DESIGN_RECORD" --settings "$SETTINGS" \
  --check-run "$CHECK_RUN" --design-sha256 "$CHECKLIST_HASH" \
  --evidence "$CHECKLIST_EVIDENCE"
"$deck" review first-viewer "$VIEWER_PACKET" "$VIEWER_RECORD" --reviewer claude-headless --run \
  --check-run "$CHECK_RUN" --slide-plan "$STORYLINE" \
  --audience "a clinician seeing this study for the first time"
# Round-3 render: weak claims
documents=(--evidence "$PROTOCOL" --evidence "$ANALYSIS_NOTES")
"$deck" review weak-claims "$WEAK_PACKET" "$WEAK_RECORD" --reviewer claude-subagent \
  --check-run "$ROUND3_CHECK_RUN" --slide-plan "$STORYLINE" "${documents[@]}"
# Candidate final render: likely questions in two stagings
"$deck" review questions "$QUESTIONS_PACKET" "$QUESTIONS_RECORD" --reviewer claude-headless --run \
  --check-run "$CHECK_RUN" --slide-plan "$STORYLINE" \
  --fields "biostatistics; clinical pharmacy; pharmacovigilance"
"$deck" review answers "$ANSWERS_PACKET" "$ANSWERS_RECORD" --reviewer claude-subagent \
  --check-run "$CHECK_RUN" --slide-plan "$STORYLINE" \
  --questions "${QUESTIONS_RECORD%.json}.report.md" "${documents[@]}"
```

Give each file its own `--evidence` flag. A Bash or zsh array, as above, keeps several of them together. The storyline packet has no renders; stage the storyline with its `storyline_evidence.md` and the recorded deck decisions it lists. Content gets the slides, storyline, manifest and cleared aggregate evidence. Design gets the slides, checklist and cleared rule evidence, and from round 1 the launcher adds three files from the check run: `deck-text.md` (each slide's native text, word counts and alt text), `deck-theme.txt` (font, size, weight, colour and contrast of each text role as set in the file) and `render-layout.txt`. Their hashes are in `check.json`, so a check from an earlier skill version is rerun to stage them. The launcher refuses a storyline, content, answers, weak-claims or full Design KB packet without independent `--evidence`, and refuses documents in a first-viewer or questions packet. The launch record lists the SHA-256 of each staged file and the prompt. Verify those hashes before running a saved launch command later. The first-viewer launcher compares the retained deck's main-slide count and last main title with the approved, consecutively numbered `## Slide plan` table before staging. Only the coordinator uses that plan. The first viewer gets only the main-slide images and the neutral audience prompt. The coordinator binds the report to the launch record after it returns.

For a continued lens, pass its `--prior` record and `--resume` with the session or agent ID, plus a new packet, new launch record and current inputs. `--prior` carries the settings, so a resumed reviewer takes no `--settings` or `--reviewer`. The tool uses the updated images and revision. For Codex it keeps the model, reasoning effort and config settings and runs from the neutral folder with the non-Git trust flag.

```bash
# Storyline round 2, same reviewer
"$deck" review storyline "$STORY_PACKET_2" "$STORY_RECORD_2" --prior "$STORY_RECORD" \
  --resume "$STORY_REVIEWER_ID" --storyline "$STORYLINE" "${evidence[@]}"
# Content round 2 on a new render, same reviewer
"$deck" review content "$NEW_PACKET" "$NEW_RECORD" --prior "$CONTENT_RECORD" \
  --resume "$CONTENT_REVIEWER_ID" --check-run "$NEW_CHECK_RUN" \
  --storyline "$STORYLINE" --manifest "$MANIFEST" --evidence "$AGGREGATE_EXCERPT" \
  --prior-scope "$PRIOR_CLAIMS_AND_QUALIFIERS"
```

To change reviewers mid-series, for example from Codex to a Claude subagent, combine `--prior` with `--settings` or `--reviewer` and omit `--resume`. That starts a fresh reviewer that keeps the series' checklist pin and revision history. Stage the earlier round's report as an `--evidence` file so the new reviewer can check what was fixed. A content follow-up with a different check identity requires `--prior-scope`. Include the earlier wording, approved scope and qualifiers. Supply it for changed claims even when starting a fresh content reviewer. Use `--prior` without `--resume` to reuse settings for a fresh first viewer. A changed design checklist requires a new design review series record. Availability of a bundled checklist lets feedback proceed while the full design pass remains open.

### Completion

1. Starting in deck round 1, run a fresh, context-free first viewer on the main slides in every round. Content, design and first viewer can work in parallel on a checked revision. Use fresh audience evidence even when resumed content and design reviewers converge. The in-loop brief is close to an outside scorer's, so its counts can be read beside an independent score. Record its “Would like to see” requests separately. They are requests for more analysis, not stalls. A fresh reader's stuck set changes a lot between rounds, so the total alone does not show progress. The persistent set, the slides stuck in two consecutive rounds, is the first-viewer gate: each persistent slide must change in kind before the next round. Rewording alone does not count. Changes in kind, with an example each:

   | Change | Example |
   |---|---|
   | Table to flow | Eligibility steps listed in a table become a flow with counts at each step |
   | Map to main outcome | An all-outcomes map becomes the main outcome per question, with the rest in its Methods slide |
   | Text to chart | Pass thresholds given as text become a chart of the weekly pass rates against the threshold |
   | Cut, full wording to Backup | A long definition table is cut to the words the claim needs and the full wording moves to Backup |
   | Split | One slide with two claims becomes two slides, one claim each |
   | Gloss on the exhibit | An unexplained code gets its plain meaning on the element that uses it |
   | Move to Backup | A supporting lookup leaves the main sequence with one “details in Backup” line |

   A persistent slide counts as fixed only when the next fresh reader passes it.
2. Use the [fix log](fix_log.md) to compare each changed slide’s claims and qualifiers against the previous render and approved storyline, and fill its qualifier diff. `deck.sh diff PREVIOUS_CHECK NEW_CHECK` prints the changed native text per slide. A builder limited to structural checks uses `deck.sh diff --text`, which also takes check folders without `check.json` or two slide text files. Compare raster labels from the R source or the manifest's definitions. Keep every scope qualifier when merging, simplifying, cutting words or shortening a title. Place it in an exhibit label, group header, axis title or flow row, and record the location. A qualifier added in a fix goes to the exhibit header line first, then a labelled row or the subtitle, then Backup with a named link; never as an extra clause in the title or body, and never in a note. Each added clause costs a first viewer reading time, and clauses added as text raise the next round's stuck count. Give changes in the denominator their own compact flow exhibit. After the initial first-viewer round, if a later round would only restore qualifiers, restructure the slide so its exhibits carry them. Rebuild, rerun checks and inspect every changed slide.
3. Continue with the same fix worker and use the pinned resume recipe for reusable content and design reviewers. A round is one identified, checked render submitted for review. Retries on that identity stay in the same round. A failed render or unavailable launch alone does not advance the round count. A round ends when its required reviews return and the coordinator records the gate outcomes. Stop independent reviews after four rounds.

Content and design must each reach zero Important on the same checked revision. Use the fresh first-viewer report from that round to verify fixes and account for each slide the viewer got stuck on. Record each stall as fixed or list it as open in the handover with a reason. A persistent stall that asks for a quantity the project never tabulated closes as **Open · evidence unavailable** once the exhibit states the gap and its reason; the request moves to “Would like to see”. Apply the same stall reporting to an early or capped handover using the latest available report. The handover gives the last fresh reader's counts (stuck, cannot tell, retell gaps) and the persistent set beside the gate outcome.

On the round-3 render, run the [weak-claims](review_brief.md#weak-claims) pass with a fresh reviewer and the project documents as evidence, so that round 4's content, design and first-viewer reviews see its fixes. It always runs before a round that has a fresh first viewer, never after the last one. If content and design pass before round 3, run it on the passing render and review its fixes in one more checked round. Weak claims are not severity-gated. Close each as fixed, softened or open in the fix log and handover. Route any softening of a scientific claim to the study owner.

On the candidate final render, run the [likely-questions](review_brief.md#likely-questions) pass in two stagings: questions from the slides alone by a context-free reader, then answers with a status and anchor from the project documents. Keep `likely_questions.md` beside the deck, not in it, and use it to prepare for the meeting. For a question the deck can pre-empt, add a line to an existing exhibit or to the speaker script and re-run the rendered check. Never add a new, unreviewed slide at this stage.

Use exactly one handover state.

| State | What to record |
|---|---|
| **Passed** | In any round through round four, record the checked render, zero Important in content and design, and the fresh first-viewer report on that identity with its counts and persistent set. No persistent slide stays open without a recorded reason; Open · evidence unavailable counts as a reason. Record each stall as fixed or open with a reason. Complete all required checks and use the pinned Design KB checklist for the design pass. This state takes precedence at the cap. |
| **Capped** | Round four ended without a pass and no post-cap fix was verified. Record the latest checked render identity, round history and every open finding or gate. |
| **Capped with targeted fix** | Round four ended without a pass and the coordinator verified concrete fixes on a new checked render. Run a short fresh first-viewer pass on the changed main slides only (`deck.sh review first-viewer … --slides 3,7,9`), so the fix gets a score rather than a by-eye check; that pass skips the retell. Record both identities, the fixes, qualifiers kept, that pass's stuck and cannot-tell counts, open items and which reports bind to the previous render. End independent review. |
| **Blocked** | A required review or render could not run and the deck has neither passed nor completed round four. Record the reason, what would unblock it, the latest candidate and its check or review status. |

If design feedback used the bundled checks, say “design reviewed against the bundled checks only, not a pass”. A Design KB review names its checklist file, build date and SHA-256 instead. Verify the delivered check folder with `deck.sh verify` before linking to it. If delivery requires a copy, copy the complete check folder to the approved destination and verify those bytes. Keep the retained PowerPoint and PDF in the dated deck folder or its restricted counterpart. Record the build inputs and commands, renderer and fonts, manual checks and open items in the dated README. Under “Skill issues”, record any skill rule that was unclear, conflicting or worked around, so the next skill version receives feedback in one shape. Keep working logs separate.
