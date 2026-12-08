# Slide roles, text density and pacing

A deck is told, not listed: it has strong and light moments and changes pace. Give every slide in the Slide plan a role before drawing it, in the Role column, and let the role set how much text the slide carries.

| Role | What it does | Typical slides |
|---|---|---|
| signpost | Opens the deck or a section with the question it answers | The study question, a section opener, the cover and dividers |
| emphasis | Lands the key finding or a turning point | The main estimate stated large, the gap at the end of Background |
| explanation | Makes a concept, design or method understood | Background concepts, the overview, design diagrams, results figures, the Discussion |
| reference | Holds exact values or detail to look up | Results tables, methods detail, the closing summary, Backup |

## Word guides

The Role cell alone decides the hard 60-word ceiling: signpost, emphasis and explanation slides keep it, and only reference slides have none. The exhibit form (the manifest's Type) only picks the warning guide within a role, and no Type lifts a ceiling. The section does not: a concept drawn in Methods is a concept slide, and a table in Background is a table. Every slide before the Backup divider needs a role; a blank or unknown Role, or a plan with no Role column, fails `deck.sh check`, and `deck.sh titles` warns on it.

Count every word a reader sees in the slide body: native text and the text drawn inside images (read from the R helpers' drawn-text records, or by OCR for any other image), leaving out the title, the header line, the source line and the slide number. A string with no letter, such as an axis tick or a bare number cell, is a value, not words. A status word such as “Design open” counts as one word. `deck.sh check` warns when a main slide's body runs past 1.5 times its guide, or past 1.2 times on a concept slide, the type readers most often find too wordy.

| Role | Exhibit form | Slide type | Body words, about | Form of the text | Basis |
|---|---|---|---|---|---|
| Signpost or emphasis | any | signpost, emphasis | 15, clearly sparser than the slides around it | One sentence, or one number with its interval | Maintainers' count: question, objective and divider slides held a median of 14 words against 50 for their neighbours |
| Explanation | concept, a table other than the fixed-form ones, text, or no exhibit | concept | 25 | A sentence headline and one visual. No bullet list under a topic title, no pasted document | Experiment: assertion–evidence slides averaging 21.2 words gave better comprehension than common-practice slides averaging 41.5 (Garner & Alley 2013) |
| Explanation | overview (a manifest Type that says “overview”) | overview | 50 | Short node labels and status badges; the key in one line | Guidance only: the overview must show every main block's outcomes (rule 5), so it is a labelled map, not a concept slide |
| Explanation | diagram, timeline | diagram | 50 | Labels of 2–3 words on the diagram parts | Experiment and meta-analysis: on-figure labels beat both no text and duplicated sentences (Mayer & Johnson 2008, experiment; Ginns 2006, meta-analysis). Maintainers' count: median 50 |
| Explanation | chart, image | figure | 30 | A headline with the result and direct labels on the marks | Maintainers' count: median 30 |
| Explanation | fixed-form table (a Type naming a question, discussion, decision or summary table) | fixed-form table: the Background question table, the Discussion, Next decisions | 15 a body row (group headings left out), at least 35 | Phrases or two-line prose cells | Guidance only; maintainers' count: Discussion slides, median 34, mostly of two rows |
| Reference | table, including a summary table | reference table: Results tables, the closing summary | No guide: dense is fine | A claim headline, only the rows the claim needs, 2–3 significant digits | Maintainers' count: median 127; table guidance (UK Government Analysis Function 2022) and expert opinion (Boers 2018) |
| Reference | any other | reference detail: methods detail, a text summary | 100 | Prefer Backup when it does not change the claim | Maintainers' count: median 97 |

The 60-word ceiling on all visible words, title included, fails every signpost, emphasis and explanation slide past it, and any slide before Backup with no role, whatever its exhibit form. A table that explains counts all its words against the concept guide and the ceiling. A table that needs more words, such as a long Next-decisions table or a Methods detail table, is reference material: set its Role to reference, or cut or split it. Reference slides get their type's guide and no ceiling. Backup slides have neither.

The form comes from the manifest's Type, read without regard to case or plurals. `overview` wins, then `concept` (so “R concept diagram” and “R concept table” are concepts), then the fixed-form table words (`question table`, `discussion table`, `decision table`, `summary table`, so “R next decisions table” and “R research questions table” count); otherwise the first explicit form word decides: `timeline`; `table`, `matrix`, `lookup`; `chart`, `plot`, `graph`, `bar`, `curve`, `histogram`, `forest`, `scatter`, `heatmap`, `waterfall`, `Sankey`, `alluvial`; `diagram`, `flow`, `schematic`, `map`, `DAG`, `tree`; `text`; `image`, `screenshot`, `photo`. Only when none appears does a content word decide: `design` (a diagram), or `incidence`, `survival`, `Kaplan–Meier`, `figure` (a chart); so “R cumulative incidence table” is a table. A Type with none of them fails the check, which names these words. An Exhibit IDs cell that is empty or holds only “—”, “-”, “none” or “n/a” means no exhibit; any other cell without an exhibit ID fails. The body rows of a fixed-form table come from its drawn-text record (`table_png` writes them, leaving out group headings); one with no record gets 35.

The “maintainers' count” is an unpublished count by the skill's maintainers of 507 slides from 20 public research talks (epidemiology and data-network community calls, conference talks and lectures), counting extractable text with the title left out. It is observational: it shows what speakers do, not what audiences understand. Where an experiment or meta-analysis exists, the table names it; the rest is guidance or expert opinion.

## Pacing

- Treat a slide with 100 or more body words as dense. Three or more dense main slides in a row are a pacing finding: put a light slide between them or move one to Backup. In 16 of the 20 counted talks the longest dense run was two slides or fewer (maintainers' count; no experiment sets the run length).
- Each section opens on a signpost or a claim and closes on its takeaway. Short openers that preview a section help retention (meta-analysis of advance organizers, Luiten et al. 1980); keep them short for an expert audience.
- Change a slide's form when its role changes, and keep the layout the same within a run of one role. Changing form without a change in meaning breaks the informative-change principle (Kosslyn et al. 2012, who found 72.1% of the slideshows they analysed broke it).
- Three or more consecutive main slides in the same exhibit form, such as full-width tables, are a rhythm finding at the storyline stage and in design review. Give each slide the form its content needs (a timeline for a sequence of events, a chart where the pattern matters more than exact values, a diagram for a process or structure, a two-column split for a side-by-side) and keep a table where exact lookup is the point. The fixed-form tables in their own sections (a question table in Background; a discussion, decision or summary table in Discussion) have forms the skill sets, so they neither join nor extend a run; the same Type elsewhere is a plain table; the two slides of a split table are acceptable. Variety never comes from decoration, colour or icons, and never breaks the 14-point floor.
- `deck.sh titles` reads the roles and warns on three reference slides in a row and on exhibit-form runs; `deck.sh check` warns on three measured dense slides in a row.

## Talk length

Record the talk length in the storyline (`**Talk length** · 20 minutes`; a range such as 20–25 minutes uses its upper end, and “1 hour” reads as 60). Without it, `deck.sh check` warns. The main-slide budget defaults to about one main slide per minute, counting Background, Methods, Results and Discussion slides. That default is presenting guidance (Harvard Catalyst Writing and Communication Center; Bourne 2007; Naegle 2021), not evidence. Over budget, move supporting detail to Backup before splitting a slide further, or merge two slides that serve one question. A recorded deck decision can set another budget, or none, with a `**Main-slide budget**` line. `DECK_SLIDES_PER_MINUTE` changes the default for one run.

## Decks read without a speaker

The evidence against slide text comes from talks where a speaker talks over the slide; for a deck read alone it weakens (Ginns 2005; Adesope & Nesbit 2012). Keep the main slides to their guides, and let Backup and reference slides carry what a reader alone needs.

## Sources

- Garner JK, Alley MP. How the design of presentation slides affects audience comprehension: a case for the assertion–evidence approach. Int J Eng Educ 2013;29(6):1564–1579. Experiment.
- Mayer RE, Johnson CI. Revising the redundancy principle in multimedia learning. J Educ Psychol 2008;100(2):380–386. doi:10.1037/0022-0663.100.2.380. Experiment.
- Ginns P. Integrating information: a meta-analysis of the spatial contiguity and temporal contiguity effects. Learn Instr 2006;16(6):511–525. doi:10.1016/j.learninstruc.2006.10.001. Meta-analysis.
- Ginns P. Meta-analysis of the modality effect. Learn Instr 2005;15(4):313–331. doi:10.1016/j.learninstruc.2005.07.001. Meta-analysis.
- Adesope OO, Nesbit JC. Verbal redundancy in multimedia learning environments: a meta-analysis. J Educ Psychol 2012;104(1):250–263. doi:10.1037/a0026147. Meta-analysis.
- Luiten J, Ames W, Ackerson G. A meta-analysis of the effects of advance organizers on learning and retention. Am Educ Res J 1980;17(2):211–218. doi:10.3102/00028312017002211. Meta-analysis.
- Kosslyn SM, Kievit RA, Russell AG, Shephard JM. PowerPoint presentation flaws and failures: a psychological analysis. Front Psychol 2012;3:230. doi:10.3389/fpsyg.2012.00230. Principles from perception research, with a content analysis of slideshows.
- Boers M. Graphics and statistics for cardiology: designing effective tables for presentation and publication. Heart 2018;104(3):192–200. doi:10.1136/heartjnl-2017-311581. Expert opinion.
- Government Analysis Function (UK). Data visualisation: tables. 2022. https://analysisfunction.civilservice.gov.uk/policy-store/data-visualisation-tables/. Guidance.
- Bourne PE. Ten simple rules for making good oral presentations. PLoS Comput Biol 2007;3(4):e77. doi:10.1371/journal.pcbi.0030077. Expert opinion.
- Naegle KM. Ten simple rules for effective presentation slides. PLoS Comput Biol 2021;17(12):e1009554. doi:10.1371/journal.pcbi.1009554. Expert opinion.
- Harvard Catalyst Writing and Communication Center. Slides. https://catalyst.harvard.edu/writing-communication-center/visualize-science/slides. Guidance.
