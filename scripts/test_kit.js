// Fixture builders exercised by test_check.py through deck.sh.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const kit = require('deck_kit_next');

const dir = process.argv[2];
const png = path.join(dir, 'fixture.png');
const make = (name, plan) => kit.newDeck({ out: path.join(dir, `${name}.pptx`), plan });
const header = id => ({ id, title: 'Inspect the evidence', section: 'Results', question: 'This question stays out',
  viewerTask: 'Trace the relevant relation', readingOrder: 'Trace left to right', evidence: 'Invented fixture', talkPoint: 'The evidence is synthetic.' });
const model = (s, zone) => s.canvas(zone).box({ x: 0.04, y: 0.25, w: 0.5, h: 0.3, text: 'Sample node' });

async function toggles() {
  const studies = {
    planned: { kind: 'progress', unfinished: true, ownerDecision: true, hasCodeLists: true, cohort: true },
    methods: { kind: 'journal', needsOverview: true, paperHasOverview: true },
    qualitative: { kind: 'journal', newAnalysis: true },
  };
  const toggles = [
    ['overview', 'methods', 'paperHasOverview', false, true],
    ['overview-need', 'methods', 'needsOverview', true, false],
    ['status', 'planned', 'unfinished', true, false],
    ['codes', 'planned', 'hasCodeLists', true, false],
    ['codes-supplement-only', 'planned', 'codeListsSupplementaryOnly', false, true],
    ['owner', 'planned', 'kind', 'progress', 'journal'],
    ['downstream', 'methods', 'downstreamUse', true, false],
    ['cohort', 'qualitative', 'cohort', true, false],
    ['cohort-published', 'planned', 'newAnalysis', true, false],
  ];
  const cases = Object.fromEntries(toggles.flatMap(([label, study, fact, on, off]) =>
    [[label + '-on', { ...studies[study], [fact]: on }], [label + '-off', { ...studies[study], [fact]: off }]]));
  cases['overview-need-on'].paperHasOverview = false;
  cases['overview-need-off'].paperHasOverview = false;
  cases['overview-default-off'] = studies.qualitative;
  const simpleTable = s => s.table({ columns: [{ header: 'Input' }], rows: [['Invented data']] });
  for (const [name, facts] of Object.entries(cases)) {
    const deck = make(name, facts);
    deck.cover({ id: 'opening', title: 'A long fictional title identifies the paper while its original opening page is shown on the right',
      citation: 'Fictional reference, 2026\nFictional demo · CC BY 4.0', page1: { path: png, textPt: 6, original: false },
      viewerTask: 'Identify the fictional paper', readingOrder: 'Left then right', evidence: 'Fictional title page' });
    const options = { path: png, sourceText: 'Read the exhibit', textPt: 12 };
    deck.slide(header('overview')).overview(options);
    const work = deck.slide(header('status'));
    if (facts.unfinished) work.figure({ ...options, status: 'Running', statusReason: 'States work in progress' });
    else assert.throws(() => work.figure({ ...options, status: 'Running' }), /requires unfinished work/);
    deck.layouts.fullExhibit({ ...header('codes'), part: 'codeLists', visual: simpleTable });
    deck.layouts.conceptDiagram({ ...header('owner'), part: 'ownerDecision', visual: model });
    deck.layouts.conceptDiagram({ ...header('downstream'), part: 'downstreamUse', visual: model });
    const mock = deck.slide(header('cohort'));
    mock.mockFigure({ kind: 'curve', xlabel: 'Month', ylabel: 'Mean score', xticks: [0, 12], yticks: [0, 5] });
    deck.slide(header('flow')).mockFigure({ kind: 'flow', main: ['An invented sample', 'The final sample'] });
    if (name === 'cohort-off') deck.slide(header('custom')).mockFigure({
      kind: 'curve', xlabel: 'Day of review', ylabel: 'Share complete', xticks: ['0', '2'], yticks: ['0', '1'],
      groups: ['One group'], riskLabel: 'Available for review',
    });
    const design = deck.slide(header('design'));
    const diagram = { anchors: [{ day: 0, name: 'Index' }, { day: 2, name: 'End' }], windows: [
      { kind: 'exposure', from: 0, to: 2, name: 'Observation' },
    ] };
    if (facts.cohort && facts.newAnalysis) design.designDiagram(diagram);
    else assert.equal(design.designDiagram(diagram), null);
    fs.writeFileSync(path.join(dir, name + '.facts.json'), JSON.stringify(facts));
    await deck.save();
  }
}

async function defects() {
  const deck = make('seed', { kind: 'progress', unfinished: true });
  assert.throws(() => deck.slide({ title: 'Missing ID' }), /Slide ID/);
  const probe = make('removed-api', { kind: 'progress' }).slide(header('removed-api'));
  for (const [call, options] of [
    ['figure', { path: png, caption: 'Caption' }], ['table', { columns: [{ header: 'H' }], rows: [], selected: true }],
    ['chart', { categories: ['I'], series: [{ values: [1] }], caption: 'Caption' }],
    ['overview', { path: png, caption: 'Caption' }], ['designDiagram', { inlineCaption: true }],
    ['mockFigure', { kind: 'flow', caption: 'Caption' }], ['note'], ['carve'],
  ]) assert.throws(() => probe[call](options), /removed|not part/);
  for (const role of ['presenter', 'section', 'slide-number', 'status', 'mock-label']) {
    assert.throws(() => probe.slot({ text: 'Body note', role }), /reserved for deck furniture/);
    assert.throws(() => probe.text('Body note', probe.body(), 'body', { role }), /reserved for deck furniture/);
  }
  // the look is set in one place: no other size or colour, and no exhibit that is small while it could be larger
  assert.throws(() => probe.canvas(probe.body()).label({ x: 0, y: 0.1, text: 'Odd size', size: 13 }), /not a deck text size/);
  assert.throws(() => probe.canvas(probe.body()).label({ x: 0, y: 0.1, text: 'Odd colour', color: '186B84' }), /not a deck colour/);
  assert.throws(() => probe.figure({ path: png, textPt: 6 }), /below 11 pt/);
  probe.figure({ path: png, textPt: 6, smallTextReason: 'Shown for its shape only' });
  assert.throws(() => probe.facts([{ label: 'A', accent: true }, { label: 'B', accent: true }]), /accent one item/);
  assert.throws(() => kit.figureSize({ w: 4, h: 3 }, { caption: true }), /removed/);
  assert.equal(kit.figureSize({ w: 4, h: 3 }).h, 3);
  deck.layouts.fullExhibit({
    ...header('evidence'), notes: ['The evidence is synthetic.', 'This note is a separate paragraph.'], source: 'Field Methods Notes, 2026, Figure 1',
    visual(s, zone) {
      s.figure({ path: png, zone, exhibit: { original: false, source: { page: 2 }, bounds: [15, 25, 900, 600] },
        sourceText: ['Field Methods Notes 2026 Figure 1', 'Recorded count 54', 'Sharp evening calls'], textPt: 12 });
      s.group('focus', { x: 1, y: 1.7, w: 3, h: 1 });
      s.slot({ name: 'detached', parent: 'focus', role: 'qualifier', reason: 'Limits the comparison',
        text: 'Only in dry conditions', box: { x: 8, y: 6, w: 3, h: 0.4 } });
      s.slot({ name: 'number', role: 'cue', reason: 'Tests duplicated values', text: 'The total was 54.',
        box: { x: 7, y: 2, w: 3, h: 0.4 } });
      s.slot({ name: 'phrase', role: 'cue', reason: 'Tests duplicated phrases', text: 'Sharp evening calls',
        box: { x: 7, y: 3, w: 3, h: 0.4 } });
      s.slot({ name: 'reasonless', text: 'Extra text', box: { x: 7, y: 4, w: 3, h: 0.4 } });
      s.slot({ name: 'caption-below', text: 'Declared commentary', reason: 'Tests position',
        box: { x: 1, y: 4, w: 3, h: 0.5 } });
      s.slot({ name: 'crossing-label', text: 'An attached label should not span this edge', reason: 'Tests position',
        box: { x: 3, y: 1.9, w: 4.5, h: 0.5 } });
      s.slot({ name: 'styled-heading', text: 'Another declared claim', role: 'subtitle', style: 'title', reason: 'Tests title style',
        box: { x: 3, y: 1.01, w: 5, h: 0.5 } });
      s.canvas(zone).label({ x: 0.03, y: 0.8, text: 'Reading at the end gives 54' });
      s.pptx.addText('A second claim', { x: 6, y: 0.9, w: 4, h: 0.5, fontSize: 26, objectName: 'Second headline' });
      s.pptx.addText('Undeclared caption', { x: 1, y: 4, w: 4, h: 0.5 });
    },
  });
  deck.layouts.fullExhibit({
    ...header('mock'), footer: false, source: 'Forbidden fixture footer', visual(s, zone) {
      s.table({ zone, mock: true, columns: [{ header: 'Column' }], rows: [[{ text: '14', expected: true, source: 'Synthetic estimate' }]] });
    },
  });
  deck.layouts.fullExhibit({
    ...header('raw-table'), visual(s, zone) {
      const { w, x, y } = zone;
      s.pptx.addTable([['Extra cell'], ['Separate raw entry']], { x, y, w, fontSize: 7 });
    },
  });
  deck.layouts.fullExhibit({
    ...header('native'), visual(s, zone) {
      s.table({ zone, columns: [{ header: 'Count' }], rows: [['76']] });
      s.slot({ name: 'native-repeat', role: 'cue', reason: 'Tests native comparison', text: 'There were 76.',
        box: { x: 7, y: 4, w: 3, h: 0.4 } });
    },
  });
  deck.layouts.fullExhibit({
    ...header('chart'), visual(s, zone) {
      s.chart({ zone, categories: ['Sample A', 'Sample B'], series: [{ name: 'Synthetic', values: [17, 19] }], labels: true });
      s.slot({ name: 'chart-repeat', role: 'cue', reason: 'Tests native values', text: 'The total reached 19.',
        box: { x: 7, y: 4, w: 3, h: 0.4 } });
    },
  });
  deck.layouts.conceptDiagram({
    ...header('native-diagram'), visual(s, zone) {
      s.canvas(zone).box({ x: 0.02, y: 0.25, w: 0.38, h: 0.25, text: 'Evening review covers the route' });
    },
    slots: [{ name: 'diagram-repeat', role: 'cue', reason: 'Tests native diagram text', text: 'Evening review covers the route',
      box: { x: 7, y: 4, w: 3, h: 0.4 } }],
  });
  deck.layouts.exhibitWithSidePanel({
    ...header('empty-panel'), visual: model, panel: { reason: 'Empty stays empty' },
  });
  deck.layouts.fullExhibit({
    ...header('raster'), visual(s, zone) { s.figure({ path: png, zone, textPt: 12 }); },
  });
  const comparison = deck.layouts.comparison({
    ...header('shared-canvas'),
    left(s, zone) { s.canvas(zone).box({ x: 0.15, y: 0.31, w: 0.64, h: 0.33 }); },
    right(s, zone) { s.canvas(zone).box({ x: 0.15, y: 0.31, w: 0.64, h: 0.33 }); },
  });
  comparison.canvas(comparison.body()).label({ x: 0.5, y: 0.33, align: 'center', text: 'Shared comparison label' });
  const journal = make('native-paper', { kind: 'journal' });
  journal.cover({ title: 'Fictional paper', citation: 'Fictional paper, 2026', page1: { path: png, textPt: 3 } });
  journal.layouts.fullExhibit({
    ...header('native-paper'), evidence: 'Published paper, Table S3 and Figure 2',
    visual(s, zone) {
      const { left, right } = s.split(0.5, zone);
      s.table({ zone: left, columns: [{ header: 'Column' }], rows: [['Row']] });
      s.chart({ zone: right, categories: ['Sample A', 'Sample B'], series: [{ name: 'Synthetic', values: [1, 2] }] });
    },
  });
  for (const [id, evidence, alt] of [
    ['supplement-alt', 'Annex', 'Table S2'],
    ['supplement-source', 'Paper appendix', 'Paper table'],
    ['supplement-evidence', 'Supplementary, page 5', 'Paper item'],
    ['extended-table', 'Extended Data Table 2', 'Paper table'],
    ['extended-figure', 'Extended Data Figure 2', 'Paper figure'],
    ['supplement-figure', 'Supplementary Figure 3', 'Paper figure'],
  ]) journal.layouts.fullExhibit({
    ...header(id), evidence, visual(s, zone) {
      s.figure({ path: png, zone, textPt: 12, alt,
        exhibit: { original: true, source: { locator: id === 'supplement-source' ? 'eTable 2' : 'Printed article' } },
        sourceText: 'Article panel A2' });
    },
  });
  await journal.save();
  await deck.save();
}

async function sourceProbes() {
  const deck = make('source-check', { kind: 'progress' });
  for (const [id, image] of [['source-matched', 'source-matched.png'], ['prekit-recut', 'source-other.png']]) {
    deck.layouts.fullExhibit({ ...header(id), visual(s, zone) {
      s.figure({ path: path.join(dir, image), zone, textPt: 12,
        exhibit: { source: { document: 'crop-reference.pdf', page: 1, units: 'PDF points' }, bounds: [0, 0, 210, 140] },
        sourceText: 'A2, original artwork' });
    } });
  }
  await deck.save();
}

async function layoutCases() {
  const deck = make('layout-cases', { kind: 'progress' });
  const plot = { categories: ['A', 'B'], series: [{ name: 'Invented', values: [15, 20] }] };
  deck.layouts.fullExhibit({ ...header('chart'), visual(s, zone) { s.chart({ ...plot, zone, mock: true }); } });
  deck.layouts.fullExhibit({ ...header('retyped'), evidence: 'Smith 2025 Table 2',
    visual(s, zone) { s.table({ zone, columns: [{ header: 'Category' }], rows: [['Invented']] }); } });
  deck.layouts.conceptDiagram({ ...header('canvas-title'), section: 'What changed?', visual(s, zone) {
    const c = s.canvas(zone);
    c.label({ x: 0.5, y: 0.12, w: 0.90, align: 'center', text: 'What does this process do?', bold: true, size: 12 });
    c.box({ x: 0.05, y: 0.30, w: 0.9, h: 0.22, text: 'Read inputs', reason: 'Names the first step' });
  } });
  deck.layouts.conceptDiagram({ ...header('canvas-bold'), visual(s, zone) {
    const c = s.canvas(zone);
    c.label({ x: 0, y: 0.08, w: 1, text: 'Input and retrieval stages', bold: true, size: 16 });
    c.box({ x: 0.05, y: 0.30, w: 0.9, h: 0.22, text: 'Read inputs', reason: 'Names the first step' });
  } });
  deck.layouts.fullExhibit({ ...header('canvas-content'), visual(s, zone) {
    const c = s.canvas(zone);
    s.figure({ path: png, zone: { ...zone, y: c.Y(0.28), h: zone.h * 0.50 }, textPt: 12,
      sourceText: 'Recorded count 54', callouts: [{ x: 0.6, y: 0.5, text: 'Free leader' }] });
    c.box({ x: 0.01, y: 0.04, w: 0.32, h: 0.14, text: 'What changed?', bold: true });
    c.box({ x: 0.01, y: 0.80, w: 0.24, h: 0.12, text: 'Recorded count 54' });
    c.label({ x: 0.60, y: 0.24, text: 'Inside panel' });
    s.pptx.addShape(deck.pptx.shapes.RECTANGLE, {
      x: c.X(0.56), y: c.Y(0.17), w: 0.32 * c.w, h: 0.14 * c.h, fill: { color: 'F1F3F5' },
    });
    c.lane({ y: 0.50, label: 'Review lane', segments: [{ from: 0.50, to: 0.75, text: 'Lane segment' }] });
    c.arrow({ x1: 0.55, y1: 0.72, x2: 0.75, y2: 0.72, label: 'Send to review' });
    c.label({ x: 0.60, y: 0.90, text: 'Free label' });
  } });
  deck.layouts.comparison({ ...header('orientation'),
    left(s, zone) {
      const { top, bottom } = s.splitV(0.1, zone);
      s.text('Before', top, 'label', { reason: 'Orients the left side' });
      s.figure({ path: png, zone: bottom, textPt: 14, sourceText: 'Diagram' });
    },
    right(s, zone) {
      const { top, bottom } = s.splitV(0.1, zone);
      s.text('After', top, 'label', { reason: 'Orients the right side' });
      s.figure({ path: png, zone: bottom, textPt: 14, sourceText: 'Diagram' });
    },
  });
  const side = (s, zone) => s.canvas(zone).box({
    x: 0.1, y: 0.33, w: 0.8, h: 0.23, text: 'Shared measured value', reason: 'Names the measure in both views',
  });
  deck.layouts.comparison({ ...header('reciprocal'), left: side, right: side });
  deck.backup({ id: 'appendix' });
  await deck.save();
}

async function ownerRulings() {
  // A tinted box with words has to be part of a drawing.
  const box = (style, extra = () => {}) => {
    const deck = make('tinted-box', { kind: 'progress' });
    const c = deck.slide(header('tinted')).canvas();
    c.box({ x: 0, y: 0.1, w: 1, h: 0.12, text: 'Each person counts under both plans until the record stops fitting', style });
    extra(c);
    return deck.save();
  };
  await assert.rejects(box('soft'), /slide 1 .*the tinted box "Each person counts/);
  await assert.rejects(box('accent', c => c.line({ x1: 0.1, y1: 0.6, x2: 0.5, y2: 0.6 })), /not joined to the drawing/);
  await box('soft', c => c.arrow({ x1: 0.5, y1: 0.22, x2: 0.5, y2: 0.5 }));

  // Every window of a study design states its day range in brackets.
  const deck = make('window-ranges', { kind: 'progress', cohort: true, newAnalysis: true });
  const draw = (range, more = {}) => deck.slide(header(`w${Math.random()}`)).designDiagram({ layout: 'boundaries',
    boundaries: [{ key: 'start', label: 'Start' }, { key: 'a', label: '−180' }, { key: 'pre', label: '' }, { key: 'zero', label: '0', anchor: { name: 'Index date' } }, { key: 'end', label: '' }],
    dayCell: { from: 'pre', to: 'zero' },
    windows: [{ kind: 'inclusion', content: 'Membership', range, from: 'a', to: 'zero', ...more }] });
  for (const range of ['180 days', 'within 5 years', 'any time before', '(not to scale)', undefined]) assert.throws(() => draw(range), /give its day range in brackets/);
  draw('Days [−180, 0]');
  draw('Days [Start, −1]', { from: 'start', to: 'pre' });
  draw('Days (0, end of record]', { kind: 'followup', from: 'zero', to: 'end' });
  draw('Day 0', { from: 'pre' });
  assert.throws(() => draw('on the day', { from: 'pre' }), /give its day range/);
}

async function columnWrapping() {
  const deck = make('column-wrapping', { kind: 'progress' });
  const slide = deck.slide({ ...header('phases'),
    title: 'Compare how the reviewers identified the same set of events from reports collected in three phases' });
  slide.textColumns([
    { heading: 'Past notes?', body: 'Review 26 notes.' },
    { heading: 'Does it hold on new notes in real time?', body: [
      { text: 'Silent deployment for 3' }, { text: ' months.', options: { bold: true } },
    ] },
    { heading: 'Does it make human reviewers faster, more accurate, more consistent?', body: 'Review 17 records.' },
  ], { x: 0.7, y: 2, w: 8.2, h: 3 });
  slide.slot({ name: 'explicit-label', text: 'First line\nThese are the final review labels', style: 'label',
    box: { x: 9.6, y: 2, w: 2.15, h: 1 } });
  await deck.save();
}

// The arrangement follows the exhibits' own shapes.
async function arrangements() {
  const deck = make('arrangements', { kind: 'progress', unfinished: true });
  const sharp = require('sharp');
  const blank = async (name, w, h, color = '#777777') => {
    const file = path.join(dir, name);
    await sharp({ create: { width: w, height: h, channels: 3, background: color } }).withMetadata({ density: 300 }).png().toFile(file);
    return { path: file, textPt: 7, exhibit: { original: false } };
  };
  const strip = await blank('strip.png', 2160, 170), head = await blank('head.png', 2160, 60);
  const small = await blank('small.png', 680, 480), tall = await blank('tall.png', 660, 1300);
  const facts = [{ label: 'Agreement', value: 'Higher', detail: 'In both sets', accent: true }];
  const add = (id, exhibits, list) => deck.layouts.exhibits({ ...header(id), exhibits, facts: list });
  assert.equal(add('figure-and-rows', [small, { pieces: [head, strip] }], facts).arrangement, 'facts beside the narrow exhibit');
  assert.equal(add('tall-figure', [tall], facts).arrangement, 'facts beside');
  assert.equal(add('wide-table', [strip], facts).arrangement, 'facts above');
  assert.equal(add('two-tall', [tall, tall]).arrangement, 'side by side');
  assert.throws(() => add('no-size', [{ path: small.path }]), /needs textPt/);
  assert.throws(() => add('covered', [{ ...small, marks: [{ x: 0, y: 0, w: 1, h: 0.5, label: 'Here' }] }]), /would cover/);
  assert.throws(() => add('mocked', [{ ...small, mock: true }]), /fullExhibit/);
  const crowded = { heading: 'Phase', pairs: [{ label: 'F1', value: '0.92 (95% CI 0.88 to 0.95)' }] };
  assert.throws(() => deck.layouts.columns({ ...header('crowded'), columns: [crowded, crowded, crowded, crowded] }), /no room for its label/);
  const split = { heading: 'Phase', pairs: [{ label: 'Interannotator', value: '0.92 (0.88–0.95)' }] };
  assert.throws(() => deck.layouts.columns({ ...header('split-word'), columns: [split, split, split, split] }), /no room for its label/);
  deck.slide(header('korean-steps')).steps([{ heading: '등급', lines: ['ABC 단계 판정', 'XyZ 6종 검출'] }, { heading: '검토', lines: ['단계별 질문'] }]);
  assert.throws(() => deck.slide(header('own-look')).text([{ text: 'Own look', options: { color: 'FF0000' } }]), /not a deck colour/);
  // a tall figure that fills the slide builds with a status line and under a two-line headline
  const slim = { ...tall, textPt: 5.5 };
  deck.layouts.fullExhibit({ ...header('two-lines'), title: 'A headline that is long enough to need a second line on the slide because it names the whole comparison under study',
    visual: (s, zone) => s.figure({ ...slim, zone, scaleUp: true }) });
  deck.layouts.fullExhibit({ ...header('with-status'), visual: (s, zone) => s.figure({ ...slim, zone, scaleUp: true, status: 'Preliminary' }) });
  deck.slide({ id: 'untitled', section: 'Results' }).textColumns([{ heading: 'Left', items: ['One'] }, { heading: 'Right', items: ['Two'] }]);
  deck.slide(header('unmeasured')).figure({ path: small.path });
  deck.slide(header('mixed')).text([{ text: 'Plain, ' }, { text: 'bold', options: { bold: true } }, { text: ' 한글 text' }]);
  deck.layouts.earlierWork({ ...header('earlier'), rows: [{ label: 'Data', before: 'One site', here: ['Three sites', 'Two years'] }] });
  deck.layouts.columns({ ...header('phases'), columns: [
    { heading: 'Phase 1', sub: 'Past notes', pairs: [{ label: 'Detection', value: '0.92' }, { label: 'Grading', value: '0.66', accent: true }] },
    { heading: 'Phase 2', sub: 'New notes', pairs: [{ label: 'Detection', value: '0.76' }] },
  ] });
  const mark = deck.slide(header('blue-exhibit'));
  mark.figure({ ...(await blank('blue.png', 1500, 900, '#0072B2')), textPt: 12, marks: [{ x: 0.1, y: 0.1, w: 0.2, h: 0.2 }] });
  deck.closing({ line: 'Fictional reference, 2026' });
  await deck.save();
}

(async () => {
  await toggles();
  await defects();
  await sourceProbes();
  await layoutCases();
  await ownerRulings();
  await columnWrapping();
  await arrangements();
})().catch(error => { console.error(error); process.exitCode = 1; });
