// Two fictional decks, with a synthetic paper page and independent source exhibits.
const fs = require('node:fs/promises');
const path = require('node:path');
const sharp = require('sharp');
const kit = require('deck_kit_next');
const progressPlan = require('./progress.outline.json');
const seminarPlan = require('./seminar.outline.json');

const spoken = (plan, id) => plan.slides.find(slide => slide.id === id).items
  .filter(item => item.delivery === 'spoken').map(item => item.text).join('\n');

const output = process.argv[2] || path.join(__dirname, 'out');
const out = filename => path.join(output, filename);

async function picture(file, width, height, drawing) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
    <rect x="0" y="0" width="${width}" height="${height}" fill="white"/>
    <g font-family="sans-serif" fill="#20242A">${drawing}</g>
  </svg>`;
  await sharp(Buffer.from(svg)).withMetadata({ density: 300 }).png().toFile(file);
  return file;
}

async function progress() {
  const deck = kit.newDeck({
    out: out('progress.pptx'), author: 'Sample presenter',
    plan: { kind: 'progress', unfinished: true, ownerDecision: true },
  });
  deck.layouts.conceptDiagram({
    id: 'progress-cover', title: 'Recording urban bird calls', section: 'Progress',
    source: 'Synthetic field log, 2026', viewerTask: 'Point to the listening stops along the route',
    evidence: 'Invented route diagram', readingOrder: 'Follow the listening stops from left to right', notes: spoken(progressPlan, 'progress-cover'),
    visual(s, zone) {
      const c = s.canvas(zone);
      const points = [[0.10, 0.60], [0.32, 0.60], [0.50, 0.38], [0.70, 0.38], [0.87, 0.54]];
      points.slice(1).forEach(([x, y], i) => {
        const [x1, y1] = points[i];
        c.line({ x1, y1, x2: x, y2: y, style: 'accent' });
      });
      points.forEach(([x, y]) => c.lane({ y, markers: [{ at: x, shape: 'circle', style: 'accent' }] }));
      c.label({ x: 0.10, y: 0.50, text: 'Listening stops', size: 16, reason: 'Identifies what the dots represent' });
    },
  });
  deck.layouts.columns({
    id: 'route', section: 'Methods', title: 'Study steps',
    viewerTask: 'Trace the path from route selection through review', evidence: 'Invented study plan, Methods',
    notes: spoken(progressPlan, 'route'), readingOrder: 'Route, Record, Review',
    visualHeight: 1.4,
    visual: (s, zone) => s.steps([
      { heading: 'Choose route', lines: ['Quiet streets', 'Five listening stops'] },
      { heading: 'Record calls', lines: ['Two passes on one morning', 'Ten minutes at each stop'] },
      { heading: 'Review clips', lines: ['Two listeners', 'Each clip heard separately'] },
    ], zone),
    columns: [
      { heading: 'Route', pairs: [{ label: 'Stops', value: '5' }, { label: 'Length', value: '2 km' }] },
      { heading: 'Recording', pairs: [{ label: 'Passes', value: '2' }, { label: 'Per stop', value: '10 min' }] },
      { heading: 'Review', pairs: [{ label: 'Listeners', value: '2' }, { label: 'Categories', value: '3' }] },
    ],
  });
  deck.layouts.fullExhibit({
    id: 'recordings', section: 'Results', title: 'Readable recordings',
    viewerTask: 'Compare the counts on both passes', readingOrder: 'First pass, then second pass', evidence: 'Synthetic field log',
    source: 'Synthetic field log', talkPoint: 'The counts describe readable recordings at the same sites.',
    visual(s, zone) {
      s.table({ zone, columns: [{ header: 'Listening pass' }, { header: 'Readable recordings' }],
        rows: [['First pass', '33'], ['Second pass', '23']] });
    },
  });
  deck.layouts.fullExhibit({
    id: 'planned-review', part: 'workStates', section: 'Results', title: 'Planned clip review',
    viewerTask: 'Point to the empty cells that will hold the classification', readingOrder: 'Category, then empty count',
    evidence: 'Invented study plan, review grid', talkPoint: 'The team has not started the second review.',
    visual(s, zone) {
      s.table({ zone, mock: true, columns: [{ header: 'Review category' }, { header: 'Clip count', align: 'right' }],
        rows: [['Clear call', ''], ['Uncertain call', ''], ['Background only', '']] });
    },
  });
  deck.layouts.columns({
    id: 'next-route', part: 'ownerDecision', section: 'Appendix', title: 'Route for the next visit',
    viewerTask: 'Point to the distinct constraint on each route', readingOrder: 'Same route, then quieter route', evidence: 'Invented study plan, next visit',
    notes: spoken(progressPlan, 'next-route'),
    columns: [
      { heading: 'Same route', items: ['Matches the earlier visit', 'Traffic noise stays'] },
      { heading: 'Quieter route', items: ['Tests a different setting', 'No earlier counts to compare'] },
    ],
  });
  await deck.save();
}

async function journal() {
  const page1 = await picture(out('paper-page-1.png'), 1200, 1560, `
    <text x="94" y="96" font-size="36" fill="#555D66">FIELD METHODS NOTES</text>
    <path d="M94 125h1012" stroke="#D8DDE2" stroke-width="4"/>
    <text x="94" y="194" font-size="32" fill="#555D66">SYNTHETIC ARTICLE · 2026</text>
    <text x="94" y="299" font-size="65" font-weight="bold">How volunteers describe</text>
    <text x="94" y="380" font-size="65" font-weight="bold">shared gardens after dark</text>
    <text x="94" y="459" font-size="39">Mira Chen and Alex Vale</text>
    <text x="94" y="600" font-size="37" font-weight="bold">Abstract</text>
    <text x="94" y="661" font-size="29">This fictional paper illustrates a qualitative analysis.</text>
    <text x="94" y="706" font-size="29">Short invented responses describe shared gardens</text>
    <text x="94" y="751" font-size="29">at different times of day. The examples show how</text>
    <text x="94" y="796" font-size="29">codes are grouped into broader themes.</text>
    <text x="94" y="922" font-size="37" font-weight="bold">Methods</text>
    <text x="94" y="983" font-size="29">Responses were read in context before coding.</text>
    <text x="94" y="1028" font-size="29">The same response could support several codes.</text>
    <path d="M94 1400h1012" stroke="#D8DDE2" stroke-width="4"/>
    <text x="94" y="1470" font-size="28" fill="#555D66">Illustration for a slide-building example</text>
    <text x="1090" y="1470" text-anchor="end" font-size="30">1</text>
  `);
  const exhibit = await picture(out('themes.png'), 1600, 620, `
    <text x="40" y="70" font-size="44" fill="#555D66">Invented material for demonstration</text>
    <rect x="45" y="185" width="540" height="120" rx="7" fill="#F1F3F5"/>
    <rect x="45" y="365" width="540" height="120" rx="7" fill="#F1F3F5"/>
    <rect x="890" y="275" width="660" height="120" rx="7" fill="#F1F3F5"/>
    <path d="M585 245h100l115 90h90M585 425h100l115-90" stroke="#555D66" stroke-width="6" fill="none"/>
    <path d="M872 323l18 12-18 12" fill="none" stroke="#555D66" stroke-width="6"/>
    <text x="315" y="263" text-anchor="middle" font-size="56">Lamps on paths</text>
    <text x="315" y="443" text-anchor="middle" font-size="56">Gate left open</text>
    <text x="1220" y="353" text-anchor="middle" font-size="56">Feeling welcome</text>
  `);
  const rows = await picture(out('counts.png'), 2130, 170, `
    <rect x="0" y="0" width="2130" height="56" fill="#DAD6C4"/>
    <g font-size="29"><g font-weight="bold"><text x="14" y="38">Code</text><text x="900" y="38">Responses</text><text x="1500" y="38">Gardens</text></g>
    <text x="14" y="95">Lamps on paths</text><text x="900" y="95">12</text><text x="1500" y="95">3</text>
    <text x="14" y="152">Gate left open</text><text x="900" y="152">9</text><text x="1500" y="152">2</text></g>
    <path d="M0 57h2130M0 112h2130M0 168h2130" stroke="#7D7868" stroke-width="2"/>
  `);
  const deck = kit.newDeck({ out: out('seminar.pptx'), plan: { kind: 'journal', paperHasOverview: true } });
  deck.cover({
    title: 'How volunteers describe shared gardens after dark',
    citation: 'Chen M and Vale A. Field Methods Notes, 2026. Synthetic article.',
    presenter: 'Sample presenter', date: '15 December 2026',
    page1: { path: page1, original: false, source: { locator: 'Synthetic article', page: 1 }, textPt: 6.72 },
    talkPoint: 'The paper and all participant responses are fictional.',
  });
  deck.layouts.workedExample({
    id: 'coding', section: 'Methods', title: 'Coding example',
    viewerTask: 'Trace the invented response to its code', readingOrder: 'Response, then code', evidence: 'Synthetic article, Methods',
    notes: spoken(seminarPlan, 'coding'),
    visual(s, zone) {
      const c = s.canvas(zone);
      c.box({ x: 0, y: 0.22, w: 0.4, h: 0.3, text: 'Invented response\n“The path was easy to see.”', size: 20, style: 'soft', reason: 'Shows the words being coded' });
      c.arrow({ x1: 0.4, y1: 0.37, x2: 0.6, y2: 0.37 });
      c.box({ x: 0.6, y: 0.22, w: 0.4, h: 0.3, text: 'Code\nPath lighting', size: 20, style: 'accent', reason: 'Identifies the code assigned to the response' });
    },
  });
  deck.layouts.fullExhibit({
    id: 'themes', section: 'Results', title: 'Codes and theme',
    viewerTask: 'Follow both arrows to the same destination', readingOrder: 'Read the two labels on the left and follow their arrows', evidence: 'Synthetic article, Figure 1',
    source: 'Figure 1', talkPoint: 'A code names a detail. A theme ties details together. Here the theme connects access and visibility.',
    visual(s, zone) {
      s.figure({ path: exhibit, zone, scaleUp: true, textPt: 10.5, exhibit: { original: false, source: { locator: 'Synthetic article, Figure 1', page: 2 } },
        sourceText: ['Invented material for demonstration', 'Lamps on paths', 'Gate left open', 'Feeling welcome'] });
    },
  });
  deck.layouts.exhibits({
    id: 'theme-detail', section: 'Results', title: 'Theme and counts',
    viewerTask: 'Match the theme to its two rows', readingOrder: 'Figure, facts, table rows', evidence: 'Synthetic article, Figure 1 and Table 1',
    source: 'Figure 1 · Table 1', notes: spoken(seminarPlan, 'theme-detail'),
    exhibits: [
      { path: exhibit, textPt: 10.5, exhibit: { original: false, source: { locator: 'Synthetic article, Figure 1', page: 2 } }, marks: [{ x: 0.548, y: 0.415, w: 0.43, h: 0.24 }] },
      { path: rows, textPt: 7, exhibit: { original: false, source: { locator: 'Synthetic article, Table 1', page: 2 } } },
    ],
    facts: [{ label: 'Theme', value: 'Feeling welcome', detail: 'Named by both codes', accent: true }],
  });
  deck.layouts.earlierWork({
    id: 'earlier', section: 'Discussion', title: 'Earlier work', viewerTask: 'See what this study adds in each row',
    readingOrder: 'Row by row', evidence: 'Synthetic article, Discussion', notes: spoken(seminarPlan, 'earlier'),
    rows: [
      { label: 'Setting', before: 'Daytime visits', here: 'Visits after dark' },
      { label: 'Data', before: ['Closed questions', 'One garden'], here: ['Open responses', 'Three gardens'] },
    ],
  });
  deck.layouts.columns({
    id: 'strengths', section: 'Discussion', title: 'Strengths and limitations', viewerTask: 'Read one list, then the other',
    readingOrder: 'Left, then right', evidence: 'Synthetic article, Discussion', notes: spoken(seminarPlan, 'strengths'),
    columns: [
      { heading: 'Strengths', items: ['Responses read in context', 'Two independent readers', 'Three gardens compared', 'Codes kept with their quotations'] },
      { heading: 'Limitations', items: ['One season', 'Volunteers only', 'Short written responses', 'No visits after midnight'] },
    ],
  });
  deck.closing({ line: 'Chen M and Vale A. Field Methods Notes, 2026. Synthetic article.' });
  await deck.save();
}

(async () => {
  await fs.mkdir(output, { recursive: true });
  await progress();
  await journal();
})().catch(error => { console.error(error); process.exitCode = 1; });
