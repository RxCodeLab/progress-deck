# Figure manifest template

Copy into `figure_manifest.md`. Give each placed exhibit one unique exhibit ID and one assembled asset in Exhibits. Exhibit and panel IDs follow one pattern in every template and script: a capital letter, a number and an optional lower-case part letter (`E01`, `E02c`, `P01`). The Slide key column holds the storyline key of the slide that shows the exhibit, so inserting a slide changes nothing here. Use that ID in the storyline, build and review records. A composite can have several source panels. Give each separate provenance row a unique panel ID linked to the exhibit. Panels placed as separate slide objects each get their own exhibit ID.

## Exhibits

| ID | Slide key | Claim | Type | Output and exact source | Population and comparison | Denominator and unit | Time window and anchor | Status | Evidence scope | Asset | Alt text | On-exhibit definitions |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| <E01> | <Key of the slide that shows it> | <Storyline claim> | <R chart, R table, R diagram or Concept. A concept, however drawn, says “concept” (R concept diagram); the project overview says “overview” (Concept overview); the fixed-form tables say question, discussion, decision or summary table; a results graph is an R chart. The check fails a Type with no known form word (slide roles)> | <Artifact and row/series, full literature citation and table/page, or protocol version and section> | <Eligibility, unit and arms or readers> | <n/N and analysis unit> | <Dates or offset from a named event> | <Estimate state where applicable> | <Actual dataset and population, with any preliminary qualifier and interval> | <PNG path> | <Plain description> | <Definition wording and exact mark, branch, row or header where it appears> |

Use the [estimate states](status.md) when a row carries an estimate or supports its planned comparison. Use Design open when the exhibit describes an unsettled analysis, with the blocking choice and consequence in Evidence scope. Use an empty status for orientation diagrams that carry neither an estimate nor an analysis decision. For historical snapshots, local benchmarks, rehearsals and target results, record scope and status separately. Document the uncertainty method and point to the exact plot or table row.

Give project-derived results an R output anchor and analysis input revision. For numbers from literature or a protocol, give the full citation or exact versioned section, with the units, and the DOI or PMID the citation was verified against. A third-party image placed as is records its licence; without one that allows reproduction, redraw the numbers in R with the citation or leave the image out. Set those figures in R. Map every panel to its source and group necessary citations into one visible source block.

For concepts record the node-and-edge brief and its SHA-256, R fallback or host revision, selected asset and visual word-and-arrow check. For a PaperBanana comparison also record the requested and returned aspect ratios, both smallest text sizes, both renders, the reader replies and the decision. A changed label in the R brief makes the PaperBanana image stale: regenerate it from the new brief, or keep R. Use “not applicable” for absent denominators or windows. For compared panels record shared limits, ticks, reference values, canvas and planned placed size.

Record proposed values with their source and the on-exhibit “proposed” label. For a missing choice use “not yet chosen”. Record the approved qualifier set for each claim, including the population and denominator, comparison, time and eligibility conditions, and evidence status. Preserve these through revisions. Notes can credit sources and carry secondary caveats. Definitions needed to read the claim belong on the relevant exhibit element. Read them back from the actual render and verify alt text. Text drawn inside a PNG (exhibit subheads, gloss boxes, feet, node labels) is invisible to the check. List each exhibit's drawn text fields in On-exhibit definitions and confirm each appears in the render, so a field the figure code ignored does not pass unseen.

Full code lists (drug, diagnosis, procedure) leave the deck for a companion spreadsheet named on the source line; a slide shows only the codes behind a finding, such as a class code that mixes single-agent and combination products.

A manifest written by a script keeps a hand-written tail: end the generated part at a marked line, such as `<!-- generated above; hand-written below -->`, and have the generator carry everything after it over unchanged.

## Panel provenance

Use this optional table for multi-panel exhibits or table rows with different sources or scopes. Omit the section when it is unused. Keep panel IDs distinct from exhibit IDs. Resolve the assembled file through the parent Exhibit ID in Exhibits.

| Exhibit ID | Panel ID | Panel or row in assembled asset | Exact source | Population, denominator, comparison and time | Status and scope |
|---|---|---|---|---|---|
| <E01> | <P01> | <Position or exact row label> | <Anchor and version> | <Panel-specific definition> | <Applicable estimate state and scope> |
