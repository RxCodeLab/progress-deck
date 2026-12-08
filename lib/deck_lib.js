// Layout helpers for research progress decks (pptxgenjs, 16:9 wide, 13.333 x 7.5 in).
// R exhibits and concept figures are placed here as PNGs; this library adds a title, an optional
// short subtitle and an optional source line. The look is deliberately plain: white slides, black text in one font,
// no colour accents, boxes or decorative shapes. Rules: ../SKILL.md.
//
//   const makeDeck = require('deck_lib');            // scripts/deck.sh build puts lib/ on NODE_PATH
//   const D = makeDeck('out.pptx', { title: 'Progress, 2026-11', author: 'Your Name' });
//   await D.loadFigs(['img']);                       // every PNG in these folders, keyed by file name, untrimmed
//   D.titleSlide('Drug A and the course of disease X', 'Progress report, November 2026');
//   D.figSlide({ title: 'Study design', figs: ['design.png'] });
//   await D.write();
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const pptxgen = require('pptxgenjs');
const sharp = require('sharp');

const C = { text: '000000', grey: '595959', line: 'BFBFBF', white: 'FFFFFF' };
const FONT = 'Arial';                    // LibreOffice previews use the metric-compatible Liberation Sans
const W = 13.333, H = 7.5, X0 = 0.5, CW = W - 2 * X0;
const SRC_Y = 6.95;                      // the source line sits at the bottom
const SECTIONS = ['Background', 'Methods', 'Results', 'Discussion'];
const HEADER_KEYS = [...SECTIONS, 'Backup'];
// One exhibit ID pattern for storylines, manifests and builds: a capital letter, a number and an optional
// lower-case panel or part letter (E01, E02c). Backup slides without an exhibit take keys of their own (BK01).
const EXHIBIT_ID = /^[A-Z]\d+[a-z]?$/;
// Display labels for the section keys and the Backup header word. A deck in another language maps them in
// deck_sections.txt (one "Key<TAB>label" line each); deck.sh check reads the same file to compare the shown label.
function sectionLabels(file) {
  const labels = Object.fromEntries(HEADER_KEYS.map(k => [k, k]));
  if (!file || !fs.existsSync(file)) return labels;
  for (const line of fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '').split(/\r?\n/)) {
    if (!line.trim() || line.trim().startsWith('#')) continue;
    const [key, label] = line.split('\t').map(x => (x || '').trim());
    if (!HEADER_KEYS.includes(key) || !label) throw new Error(`${file}: expected "<${HEADER_KEYS.join('|')}><TAB>label": ${line}`);
    labels[key] = label;
  }
  return labels;
}
// One badge style per estimate state (references/status.md), the same in templates/status_badge.R: the word is
// always printed, and the style only repeats it. fill, line and text are hex colours; dash marks an open state.
const STATUS = {
  'Finding': { fill: '000000', line: '000000', text: 'FFFFFF', dash: false },
  'Inconclusive': { fill: '595959', line: '595959', text: 'FFFFFF', dash: false },
  'Preliminary': { fill: 'FFFFFF', line: '000000', text: '000000', dash: false },
  'Not estimable': { fill: 'F2F2F2', line: '595959', text: '595959', dash: false },
  'Pending': { fill: 'D9D9D9', line: 'D9D9D9', text: '000000', dash: false },
  'Planned': { fill: 'FFFFFF', line: '595959', text: '595959', dash: true },
  'Design open': { fill: 'FFFFFF', line: '000000', text: '000000', dash: true }
};

// Arial advance widths in thousandths of an em (the metric-compatible Liberation Sans has the same), for wrapping
// note text by measured width rather than a fixed character count. Wide glyphs outside this table (CJK, Hangul)
// count a full em; other characters count as a digit.
const ARIAL = (() => {
  const w = {};
  const set = (chars, width) => { for (const c of chars) w[c] = width; };
  set(' ,./:;![]\\fIijlt·', 278); set('ijl', 222); set("'", 191); set('"', 355); set('()-r`{}*', 333); set('|', 260);
  set('0123456789#$?_abdeghnopqu–', 556); set('ckszvxy', 500); set('+<=>~±×', 584); set('%', 889); set('&ABEKPSVXY', 667);
  set('CDHNRUw', 722); set('FTZ', 611); set('GOQ', 778); set('Mm', 833); set('W', 944); set('J', 500); set('L', 556);
  set('@', 1015); set('—', 1000); set('‘’', 222); set('“”', 333);
  return w;
})();
function textInches(text, pt) {
  let units = 0;
  for (const c of text) units += ARIAL[c] ?? (/[\u1100-\u11ff\u3000-\u9fff\uac00-\ud7af\uff00-\uffef]/.test(c) ? 1000 : 556);
  return units / 1000 * pt / 72;
}
// Lines a note takes when wrapped at word boundaries in a box w inches wide (less the text box's default insets).
function noteLines(text, w, pt) {
  const usable = w - 0.2;
  return String(text).split(/\r?\n/).reduce((count, paragraph) => {
    let lines = 1, line = '';
    for (const word of paragraph.split(/\s+/).filter(Boolean)) {
      const next = line ? line + ' ' + word : word;
      if (line && textInches(next, pt) > usable) { lines++; line = word; } else line = next;
    }
    return count + lines;
  }, 0);
}

// CSV as write.csv / readr write it: quoted fields, doubled quotes, newlines inside quotes
function csvRows(file) {
  const txt = fs.readFileSync(file, 'utf8').replace(/^﻿/, '').trim();
  const rows = []; let row = [], f = '', q = false;
  for (let i = 0; i < txt.length; i++) {
    const c = txt[i];
    if (q) { if (c === '"' && txt[i + 1] === '"') { f += '"'; i++; } else if (c === '"') q = false; else f += c; }
    else if (c === '"') q = true;
    else if (c === ',') { row.push(f); f = ''; }
    else if (c === '\n') { row.push(f.replace(/\r$/, '')); rows.push(row); row = []; f = ''; }
    else f += c;
  }
  row.push(f); rows.push(row);
  return rows;
}
function csv(file) { const rows = csvRows(file); const h = rows.shift(); return rows.map(r => Object.fromEntries(h.map((k, i) => [k, r[i]]))); }
const fmtN = n => Number(n).toLocaleString('en-US');

function makeDeck(out, opt = {}) {
  const pres = new pptxgen();
  pres.layout = 'LAYOUT_WIDE';
  pres.title = opt.title || path.basename(out, '.pptx');
  if (opt.author) pres.author = opt.author;
  const font = opt.font || FONT, numbers = opt.slideNumbers !== false;
  const figs = {}, placed = new Set(); let slideNo = 0;
  // PptxGenJS emits altLang="en-US" on text runs when lang is set.
  const T = (s, t, o) => s.addText(t, Object.assign({ isTextBox: true, margin: 0, fontFace: font, lang: opt.lang, color: C.text, valign: 'top' }, o));

  // R exhibits are drawn at a fixed canvas size, so they load untrimmed by default: trimming cut light tinted bands
  // (and their text) as background and shifted start lines between panels. Pass { trim: true } only for figures with
  // plain white margins, usually in Backup; it removes near-white edges only. The PNG's own resolution (ragg records
  // it) gives the size it was drawn at, in inches, so a figure is never enlarged past that and its text keeps the
  // point size it was drawn with; opt.dpi is the fallback for PNGs without one.
  // The words an R helper drew into a PNG, from its <file>.text.json (templates/drawn_text.R). A record whose MD5
  // no longer matches the PNG is stale: the figure was redrawn without it, so the check treats it as unrecorded.
  function drawnText(file) {
    const sidecar = file + '.text.json';
    if (!fs.existsSync(sidecar)) return { drawn: null };
    const record = JSON.parse(fs.readFileSync(sidecar, 'utf8'));
    const md5 = crypto.createHash('md5').update(fs.readFileSync(file)).digest('hex');
    if (record.md5 !== md5) {
      console.warn(`${sidecar} is stale (the PNG was redrawn without it); the check will read this image by OCR or list it`);
      return { drawn: null, stale: true };
    }
    return { drawn: record.strings, rows: record.rows ?? null };
  }
  async function loadFigs(dirs, { trim = false } = {}) {
    for (const dir of [].concat(dirs).filter(d => fs.existsSync(d))) {
      for (const f of fs.readdirSync(dir).filter(n => n.toLowerCase().endsWith('.png'))) {
        if (figs[f]) throw new Error(`figure ${f} is in two folders; rename one`);
        const file = path.join(dir, f);
        const image = sharp(file);
        const meta = await image.metadata();
        const dpi = meta.density || opt.dpi || 220;
        const { data, info } = trim
          ? await image.trim({ background: '#ffffff', threshold: 1 }).png().toBuffer({ resolveWithObject: true })
          : { data: await fs.promises.readFile(file), info: meta };
        figs[f] = { data: 'image/png;base64,' + data.toString('base64'), w: info.width, h: info.height, nw: info.width / dpi, trimmed: trim,
          sha256: crypto.createHash('sha256').update(data).digest('hex'), ...drawnText(file) };
      }
    }
  }
  const hasFig = name => !!figs[name];

  function newSlide() {
    const s = pres.addSlide(); slideNo++;
    s.background = { color: C.white };
    if (numbers) T(s, String(slideNo), { x: W - 1.0, y: 7.05, w: 0.5, h: 0.25, fontSize: 10, color: C.grey, align: 'right', objectName: 'Slide number' });
    return s;
  }
  // Header line above the title. section: the paper section key of a main content slide (Background, Methods,
  // Results or Discussion), shown with its display label from opt.sectionLabels. With an analysis tag the line reads
  // "Results · Walking recovery" (label in dark grey, tag in its colour); without one, the label alone. sublabel: an
  // optional per-slide name printed after the label in grey, for a user's own section names inside a fixed key
  // ("Discussion · Limitations"). backup: the question a Backup slide answers, drawn as "Backup · question" under
  // its own object name, which the check accepts on Backup slides only. The claim title keeps its full width below.
  const labels = Object.assign(Object.fromEntries(HEADER_KEYS.map(k => [k, k])), opt.sectionLabels || {});
  function title(s, t, sub, analysis, section, { sublabel, backup } = {}) {
    if (section && !SECTIONS.includes(section)) throw new Error('section must be one of ' + SECTIONS.join(', '));
    if (backup && (section || analysis)) throw new Error('a Backup header line takes no section or analysis tag');
    if (sublabel && !section) throw new Error('a section sub-label needs its section');
    if (section || analysis || backup) {
      const runs = [];
      const grey = text => runs.push({ text, options: { color: C.grey } });
      if (backup) { grey(labels.Backup); grey(' · '); grey(backup); }
      if (section) grey(labels[section]);
      if (sublabel) { grey(' · '); grey(sublabel); }
      if (section && analysis) grey(' · ');
      if (analysis) runs.push({ text: analysis.name, options: { color: analysis.colour } });
      T(s, runs, { x: X0, y: 0.08, w: CW, h: 0.26, fontSize: 14, bold: true,
        objectName: backup ? 'Backup label' : section ? 'Section label' : 'Analysis tag' });
    }
    T(s, t, { x: X0, y: 0.35, w: CW, h: 0.7, fontSize: 28, objectName: 'Slide title' });
    if (sub) T(s, sub, { x: X0, y: 1.05, w: CW, h: 0.4, fontSize: 16, color: C.grey, objectName: 'Subtitle' });
  }
  // full citations only (first author et al., journal, year;volume:pages); long lists shrink by a point and grow
  // upward. opt.sourceSize sets the deck's source-line size (default 9 points).
  const SRC_PT = opt.sourceSize || 9;
  function srcLayout(text) {
    const fz = text.length > 450 ? SRC_PT - 1 : SRC_PT, lines = Math.ceil(text.length / (1900 / fz)), h = Math.max(lines * fz * 1.25 / 72, 0.3);
    return { fz, h, y: Math.min(SRC_Y, 7.42 - h) };
  }
  function src(s, text) {
    if (!text) return null;
    const t = [].concat(text).join('; '), L = srcLayout(t);
    T(s, t, { x: X0, y: L.y, w: CW - 0.7, h: L.h, fontSize: L.fz, color: C.grey, objectName: 'Source block' });
    return L.y;
  }
  // A status badge: the estimate state's word in its fixed style, h inches tall, width from the word. Returns its box.
  function badge(s, status, x, y, { h = 0.3, fontSize = 12 } = {}) {
    const st = STATUS[status];
    if (!st) throw new Error(`status must be one of ${Object.keys(STATUS).join(', ')}: ${status}`);
    const w = status.length * fontSize * 0.55 / 72 + 0.24;
    s.addText(status, { x, y, w, h, shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.06, fill: { color: st.fill },
      line: { color: st.line, width: 1, dashType: st.dash ? 'dash' : 'solid' }, color: st.text, fontFace: font,
      fontSize, bold: true, align: 'center', valign: 'middle', margin: 0, lang: opt.lang, objectName: 'Status badge' });
    return { x, y, w, h };
  }
  // A key for the states a slide uses, in one row from x, y; the badges themselves carry the words.
  function statusKey(s, statuses, x, y, opts = {}) {
    let at = x;
    for (const status of statuses) at += badge(s, status, at, y, opts).w + 0.15;
    return at - x - 0.15;
  }
  function cap(s, t, x, y, w, h = Math.max(0.3, String(t).split(/\r?\n/).length * 0.21 + 0.06)) {
    T(s, t, { x, y, w, h, fontSize: 11, color: C.grey, objectName: 'Exhibit note' });
  }
  // fit inside the w x h box, centred horizontally, at most maxScale times the drawn size (default 1: never enlarged)
  function fig(s, name, x, y, w, h, alt, maxScale, centerY = false) {
    const f = figs[name]; if (!f) throw new Error('missing figure ' + name);
    const r = f.w / f.h; let fw = w, fh = w / r;
    if (fh > h) { fh = h; fw = h * r; }
    const cap = (maxScale || opt.maxScale || 1) * f.nw;
    if (fw > cap) { fw = cap; fh = cap / r; }
    const fx = x + (w - fw) / 2;
    const fy = centerY ? y + (h - fh) / 2 : y;
    s.addImage({ data: f.data, x: fx, y: fy, w: fw, h: fh, altText: alt || 'Figure' });
    placed.add(name);
    return { x: fx, y: fy, w: fw, h: fh };
  }

  function titleSlide(t, sub, foot) {
    const s = pres.addSlide(); slideNo++;
    s.background = { color: C.white };
    T(s, t, { x: 1.0, y: 2.4, w: W - 2.0, h: 1.3, fontSize: 36, align: 'center', valign: 'bottom', objectName: 'Slide title' });
    if (sub) T(s, sub, { x: 1.0, y: 3.85, w: W - 2.0, h: 0.6, fontSize: 18, color: C.grey, align: 'center', objectName: 'Subtitle' });
    if (foot) T(s, foot, { x: 1.0, y: 6.4, w: W - 2.0, h: 0.4, fontSize: 14, color: C.grey, align: 'center', objectName: 'Cover foot' });
    return s;
  }
  function sectionSlide(t, { backup = false } = {}) {
    const s = newSlide();
    T(s, t, { x: 1.0, y: 3.0, w: W - 2.0, h: 1.0, fontSize: 32, align: 'center', valign: 'middle', objectName: backup ? 'Backup divider' : 'Slide title' });
    return s;
  }

  function checkSharedWidth(names, width, columnWidth, availableHeight) {
    if (names.length < 2 || !Number.isFinite(width) || width <= 0 || width > columnWidth) {
      throw new Error('sharedWidth needs two or more panels and a positive width that fits a column');
    }
    const first = figs[names[0]];
    for (const name of names) {
      const panel = figs[name];
      if (!panel) throw new Error('missing figure ' + name);
      if (panel.trimmed || panel.w !== first.w || panel.h !== first.h) {
        throw new Error('sharedWidth requires untrimmed panels with identical pixel canvases: ' + name);
      }
    }
    if (width * first.h / first.w > availableHeight) {
      throw new Error('sharedWidth makes the panels too tall for the slide');
    }
  }
  // one to three R figures side by side under the title, each fitted into an equal column; labels are optional
  // few-word headings over each figure
  function exhibitSlide(o, concept) {
    const s = newSlide();
    title(s, o.title, o.sub, o.analysis, o.section, { sublabel: o.sublabel, backup: o.backup });
    const names = [].concat(o.figs), n = names.length, gap = 0.4, w = (CW - gap * (n - 1)) / n;
    const srcY = o.src ? srcLayout([].concat(o.src).join('; ')).y : SRC_Y;
    const labH = o.labels ? 0.38 : 0;
    const noteH = o.note ? 0.22 * noteLines(o.note, CW, 11) + 0.08 : 0;
    const top = concept ? (o.sub ? 1.53 : 1.12) : (o.sub ? 1.6 : 1.3);
    const h = srcY - 0.12 - top - labH - noteH;
    const shared = o.sharedWidth !== undefined;
    if (shared) checkSharedWidth(names, o.sharedWidth, w, h);
    // placed boxes in inches, one per figure, so revealSteps can mark parts of a placed exhibit
    s.placed = names.map((nm, i) => {
      const x = X0 + i * (w + gap);
      if (o.labels && o.labels[i]) T(s, o.labels[i], { x, y: top, w, h: 0.32, fontSize: 14, objectName: 'Panel label' });
      const width = shared ? o.sharedWidth : w;
      return fig(s, nm, x + (w - width) / 2, top + labH, width, h, o.alts?.[i], concept || shared ? Infinity : o.maxScale, concept);
    });
    if (o.note) T(s, o.note, { x: X0, y: srcY - 0.06 - noteH, w: CW, h: noteH, fontSize: 11, color: C.grey, objectName: 'Exhibit note' });
    src(s, o.src);
    return s;
  }
  function figSlide(o) {
    return exhibitSlide(o, false);
  }
  // Use conceptSlide for any full-width diagram drawn to the concept canvas, R diagrams included: it starts higher
  // than figSlide (1.12 in against 1.3 in) and may enlarge the figure, so a diagram placed with figSlide shrinks.
  function conceptSlide({ fig: name, alt, title, sub, note, src, analysis, section, sublabel, backup }) {
    return exhibitSlide({ title, sub, note, src, analysis, section, sublabel, backup, figs: [name], alts: [alt] }, true);
  }
  // a long table that comes as a CSV from an R package (e.g. CohortMethod createCmTable1 saved with write.csv),
  // split into up to three columns; headRows rows repeat at the top of each column, and a row whose cells are all
  // empty but the first is a section header. Prefer an R-rendered table PNG (templates/table_grob.R) when it fits
  // on one slide; use this when the package's own long table is the thing to show.
  function csvTable(s, rows, o = {}) {
    const hr = o.headRows || 1, head = rows.slice(0, hr), body = rows.slice(hr);
    const cols = o.columns || (body.length > 60 ? 3 : body.length > 30 ? 2 : 1);
    const per = Math.ceil(body.length / cols), gap = 0.15, w = (CW - gap * (cols - 1)) / cols;
    const nc = rows[0].length, first = o.firstColFrac || 0.43;
    const colW = [w * first].concat(Array(nc - 1).fill(w * (1 - first) / (nc - 1)));
    const cell = (v, k, extra) => ({ text: String(v).trim(), options: Object.assign({ fontSize: o.fontSize || 7.5, color: C.text, lang: opt.lang, align: k === 0 ? 'left' : 'center', valign: 'middle' }, extra) });
    for (let j = 0; j < cols; j++) {
      const part = body.slice(j * per, (j + 1) * per);
      const tr = part.map(r => { const sec = r.slice(1).every(v => !String(v).trim()); return r.map((v, k) => cell(v, k, sec ? { bold: true } : {})); });
      s.addTable(head.map(r => r.map((v, k) => cell(v, k, { bold: true, fontSize: o.headSize || 7 }))).concat(tr),
        { x: X0 + j * (w + gap), y: o.y || 1.4, w, colW, fontFace: font, lang: opt.lang, border: { type: 'solid', pt: 0.5, color: C.line }, margin: 0.01, rowH: o.rowH || 0.13 });
    }
  }

  // Progressive reveal for a slide that must stay dense. The first view in the slide show is the complete slide;
  // click k outlines step k and clears the outline of step k - 1. Static renders (PDF, PNG, deck.sh check) show
  // every outline at once, so reviewers see the complete slide. boxes, in click order: { x, y, w, h } in inches, or
  // { of: k, x, y, w, h } as fractions (0-1) of the k-th figure placed by figSlide or conceptSlide (slide.placed[k]).
  function revealSteps(s, boxes, { colour = C.text, width = 2.25 } = {}) {
    if (!Array.isArray(boxes) || boxes.length < 2) throw new Error('revealSteps needs two or more step boxes');
    if (s._revealSteps) throw new Error('a slide takes one revealSteps call');
    s._revealSteps = boxes.length;
    boxes = boxes.map(b => {
      if (b.of === undefined) return b;
      const f = s.placed && s.placed[b.of];
      if (!f) throw new Error('revealSteps: no placed figure ' + b.of + ' on this slide');
      return { x: f.x + b.x * f.w, y: f.y + b.y * f.h, w: b.w * f.w, h: b.h * f.h };
    });
    boxes.forEach((b, i) => s.addShape(pres.shapes.RECTANGLE, {
      x: b.x, y: b.y, w: b.w, h: b.h, line: { color: colour, width }, objectName: `Reveal step ${i + 1}`
    }));
    return s;
  }
  function revealTiming(ids) {
    let n = 2;
    const set = (id, cls, node, vis) => {
      const a = ++n, b = ++n;
      return `<p:par><p:cTn id="${a}" presetID="1" presetClass="${cls}" presetSubtype="0" fill="hold" nodeType="${node}">` +
        `<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst><p:set><p:cBhvr>` +
        `<p:cTn id="${b}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>` +
        `<p:tgtEl><p:spTgt spid="${id}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst>` +
        `</p:cBhvr><p:to><p:strVal val="${vis}"/></p:to></p:set></p:childTnLst></p:cTn></p:par>`;
    };
    const clicks = ids.map((id, k) => {
      const outer = ++n, inner = ++n;
      let effect = set(id, 'entr', 'clickEffect', 'visible');
      if (k) effect += set(ids[k - 1], 'exit', 'withEffect', 'hidden');
      return `<p:par><p:cTn id="${outer}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst>` +
        `<p:par><p:cTn id="${inner}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>` +
        `${effect}</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>`;
    });
    return '<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>' +
      '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>' +
      clicks.join('') +
      '</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>' +
      '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>' +
      '</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>';
  }
  // pptxgenjs writes no animation, so the click timing is added to the slide XML after writing.
  async function addRevealTiming(buffer) {
    const JSZip = require(require.resolve('jszip', { paths: [path.dirname(require.resolve('pptxgenjs'))] }));
    const zip = await JSZip.loadAsync(buffer);
    for (const name of Object.keys(zip.files).filter(f => /^ppt\/slides\/slide\d+\.xml$/.test(f))) {
      let xml = await zip.file(name).async('string');
      const ids = [];
      for (let k = 1; ; k++) {
        const m = xml.match(new RegExp(`<p:cNvPr id="(\\d+)" name="Reveal step ${k}"`));
        if (!m) break;
        ids.push(m[1]);
      }
      if (!ids.length) continue;
      if (xml.includes('<p:timing')) throw new Error(name + ' already has animation timing');
      const anchor = ['</p:transition>', '</p:clrMapOvr>', '</p:cSld>'].find(tag => xml.includes(tag));
      xml = xml.replace(anchor, anchor + revealTiming(ids));
      zip.file(name, xml);
    }
    return zip.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' });
  }

  async function write() {
    // A reviewed deck is never overwritten by accident: bump the version in the output name, or rebuild an
    // unreviewed draft with deck.sh build --force.
    if (fs.existsSync(out) && process.env.DECK_OVERWRITE !== '1') {
      throw new Error(`${out} exists; write a new version or rerun deck.sh build --force for an unreviewed draft`);
    }
    // Beside the deck: the drawn words of every placed image, keyed by its embedded bytes, for deck.sh check.
    const record = out.replace(/\.pptx$/i, '') + '.drawn-text.json';
    const figures = [...placed].map(name => ({ file: name, sha256: figs[name].sha256, strings: figs[name].drawn, rows: figs[name].rows ?? null,
      ...(figs[name].stale ? { stale: true } : {}) }));
    fs.writeFileSync(record, JSON.stringify({ deck: path.basename(out), figures }, null, 1) + '\n');
    const reveal = pres.slides.some(s => s._revealSteps);
    if (reveal) fs.writeFileSync(out, await addRevealTiming(await pres.write({ outputType: 'nodebuffer' })));
    else await pres.writeFile({ fileName: out });
    console.log('wrote', out, slideNo, 'slides');
  }
  return { pres, newSlide, title, src, cap, fig, hasFig, loadFigs, titleSlide, sectionSlide, figSlide, conceptSlide, revealSteps, csvTable, badge, statusKey, write, C, FONT: font, W, H };
}

module.exports = makeDeck;
Object.assign(module.exports, { csv, csvRows, fmtN, noteLines, textInches, sectionLabels, SECTIONS, STATUS, EXHIBIT_ID, C, FONT, W, H });
