// Usage: deck.sh build build_example.js [directory-with-storyline-and-manifest] [output.pptx]
const fs = require('node:fs');
const path = require('node:path');
const sharp = require('sharp');
const makeDeck = require('deck_lib');

const defaultInput = path.join(__dirname, '..', 'examples', 'recovery');
const input = process.argv[2] || defaultInput;
const output = process.argv[3] || 'example_progress.pptx';

function readTable(filename, section, { optional = false } = {}) {
  const lines = fs.readFileSync(path.join(input, filename), 'utf8').split(/\r?\n/);
  const heading = lines.findIndex(line => line.trim() === '## ' + section);
  if (heading === -1 && optional) return [];
  if (heading === -1) throw new Error(`Missing section "${section}" in ${filename}`);
  const nextHeading = lines.findIndex((line, i) => i > heading && /^#{1,6}\s/.test(line));
  const rows = lines.slice(heading + 1, nextHeading === -1 ? undefined : nextHeading)
    .map(line => line.trim())
    .filter(line => line.startsWith('|'))
    .map(line => line.split(/(?<!\\)\|/).slice(1, -1).map(cell => cell.trim().replace(/\\\|/g, '|')));
  const [head, , ...body] = rows;
  if (!head || !body.length) throw new Error(`Missing table under "${section}" in ${filename}`);
  if (new Set(head).size !== head.length) throw new Error(`Repeated column names under "${section}" in ${filename}`);
  body.forEach((row, i) => {
    if (row.length !== head.length) {
      throw new Error(`${filename}, table under "${section}", row ${i + 1}: ${row.length} cells; the header has ` +
        `${head.length}. A literal | inside a cell splits it: write it as \\|.`);
    }
  });
  return body.map(row => Object.fromEntries(head.map((label, i) => [label, row[i]])));
}

function readManifest() {
  const file = 'figure_manifest.md';
  const exhibits = new Map();
  for (const row of readTable(file, 'Exhibits')) {
    if (!makeDeck.EXHIBIT_ID.test(row.ID) || !row.Asset || exhibits.has(row.ID)) {
      throw new Error(`Expected a unique exhibit ID such as E01 or E02c and one assembled asset: "${row.ID}"`);
    }
    exhibits.set(row.ID, row);
  }
  const ids = new Set(exhibits.keys());
  for (const row of readTable(file, 'Panel provenance', { optional: true })) {
    const panel = row['Panel ID'];
    if (!exhibits.has(row['Exhibit ID']) || !makeDeck.EXHIBIT_ID.test(panel || '') || ids.has(panel)) {
      throw new Error(`Expected a unique panel ID linked to an existing exhibit: "${panel}"`);
    }
    ids.add(panel);
  }
  return exhibits;
}

async function build() {
  const storyline = readTable('storyline.md', 'Slide plan');
  const exhibits = readManifest();
  const claim = 'Slide claim and title';
  // The Source anchors column holds file and row anchors for reviewers and is never printed; the slide's source
  // line prints the Display source (data source or full citation).
  if (!('Display source' in storyline[0])) throw new Error('Slide plan needs a Display source column');
  // Section display labels: English unless the storyline folder maps them in deck_sections.txt.
  const sectionLabels = makeDeck.sectionLabels(path.join(input, 'deck_sections.txt'));
  const deck = makeDeck(output, { title: storyline[0][claim], sectionLabels });

  if ([...exhibits.values()].some(exhibit => exhibit.Asset === 'usual-care-440.png')) {
    // Synthetic test panels have the same pixel canvas and different DPI metadata.
    await sharp('img/aligned/usual-care.png').withMetadata({ density: 440 })
      .toFile('img/aligned/usual-care-440.png');
    // The copy draws the same words: carry the drawn-text record over with the copy's own MD5.
    const record = JSON.parse(fs.readFileSync('img/aligned/usual-care.png.text.json', 'utf8'));
    record.png = 'usual-care-440.png';
    record.md5 = require('crypto').createHash('md5').update(fs.readFileSync('img/aligned/usual-care-440.png')).digest('hex');
    fs.writeFileSync('img/aligned/usual-care-440.png.text.json', JSON.stringify(record) + '\n');
  }
  await deck.loadFigs(['img', 'img/aligned']);

  for (const row of storyline) {
    const title = row[claim];
    if (row.Section === 'Cover') {
      deck.titleSlide(title, 'Synthetic pilot');
      continue;
    }
    if (row.Section === 'Backup divider') {
      deck.sectionSlide(title, { backup: true });
      continue;
    }
    const src = row['Display source'];
    const sublabel = row['Section sub-label'] || undefined;
    // A Backup slide's sub-label is the question it answers, printed as "Backup · question".
    const backup = row.Section === 'Backup' ? sublabel : undefined;
    if (row.Section === 'Backup' && !row['Exhibit IDs']) {
      const slide = deck.newSlide();
      deck.title(slide, title, undefined, undefined, undefined, { backup });
      deck.src(slide, src);
      continue;
    }
    const assets = row['Exhibit IDs'].split(',').map(id => {
      const exhibit = exhibits.get(id.trim());
      if (!exhibit) throw new Error('Unknown exhibit ' + id);
      return exhibit;
    });
    const sub = row['Plain sentence'];
    const tag = row['Analysis tag'];
    const analysis = tag ? { name: tag, colour: row['Tag colour'] } : undefined;
    // Main content slides name their paper section in the title header, from the slide plan.
    const section = makeDeck.SECTIONS.includes(row.Section) ? row.Section : undefined;
    const part = section ? sublabel : undefined;
    // Diagrams drawn to the concept canvas, R diagrams included, go on conceptSlide; figSlide would shrink them.
    if (assets.length === 1 && ['Concept', 'Concept overview', 'R diagram'].includes(assets[0].Type)) {
      deck.conceptSlide({ title, sub, src, analysis, section, sublabel: part, backup, fig: assets[0].Asset, alt: assets[0]['Alt text'] });
    } else {
      const options = {
        title, sub, src, analysis, section, sublabel: part, backup, figs: assets.map(exhibit => exhibit.Asset),
        alts: assets.map(exhibit => exhibit['Alt text'])
      };
      if (assets.some(exhibit => exhibit.Asset === 'usual-care-440.png')) {
        options.labels = ['Usual care + exercises', 'Usual care alone'];
        options.sharedWidth = 5.8;
      }
      deck.figSlide(options);
    }
  }
  await deck.write();
}

build().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
