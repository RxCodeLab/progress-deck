// Editable PowerPoint kit for presenting a paper or a research plan.
const fs = require('fs');
const os = require('os');
const zlib = require('zlib');
const crypto = require('crypto');
const path = require('path');
const { execFileSync } = require('child_process');
const pptxgen = require('pptxgenjs');
const METRICS = require('./font_metrics');
const { triggeredParts } = require('./deck_plan');
const { installLayouts } = require('./deck_layouts');
const installDrawing = require('./design_diagram');

// ---- style values ----
// lib/style.json is the only place that sets type sizes and colours. The checker reads the same file.
// One accent (with its tint) marks "look here". Teal belongs to the section tag alone. Red is not part of the furniture.
const STYLE = require('./style.json');
const COLOR = STYLE.color;
const SIZE = STYLE.size;
const SCALE = [...new Set(Object.values(SIZE))].sort((a, b) => a - b);
const W = 13.333, H = 7.5, L = 0.70, CW = 11.93, R = L + CW;       // slide, left margin, content width, right edge
const G = 0.24;                                                      // the one gap between exhibits
const ZONE = { section: { y: 0.30, h: 0.24 }, title: { y: 0.56 }, topAfterTitle: 0.26, bottom: 6.72, source: { y: 6.86, h: 0.4 }, number: { x: 12.03, y: 7.14, w: 0.6, h: 0.26 } };
const LINE = 1.2207;                                                 // Calibri single line pitch, in em
const SAFETY = 0.97;                                                 // measured widths are tested against 97% of the box
const DPI = 300;
const ROLES = {
  section: { size: SIZE.section, bold: true, color: COLOR.tag, charSpacing: 1.2 },
  title: { size: SIZE.title, bold: true, color: COLOR.ink },
  heading: { size: SIZE.heading, bold: true, color: COLOR.ink },
  body: { size: SIZE.body, color: COLOR.ink },
  label: { size: SIZE.label, bold: true, color: COLOR.grey },
  detail: { size: SIZE.label, color: COLOR.ink },
  small: { size: SIZE.small, color: COLOR.grey },
  foot: { size: SIZE.foot, color: COLOR.grey },
};
function inScale(size) {
  if (!SCALE.includes(size)) throw new Error(`${size} pt is not a deck text size. Use ${SCALE.join(', ')} (lib/style.json).`);
  return size;
}
const PALETTE = new Set([...Object.values(COLOR), ...STYLE.diagramColor]);
function inPalette(color) {
  if (!PALETTE.has(String(color).toUpperCase())) throw new Error(`${color} is not a deck colour. Use kit.COLOR (lib/style.json).`);
  return color;
}
const DEFAULT_LABELS = { Background: 'Background', Methods: 'Methods', Results: 'Results', Discussion: 'Discussion', Appendix: 'Appendix', Backup: 'Appendix',
  mock: 'Planned exhibit: no results yet', seminar: 'Journal seminar', closing: 'Thank you', page1: 'Paper page 1', expected: '(expected)',
  time: 'Time', day: 'Day', days: 'Days', start: 'Start', censor: 'Censor', inclusion: 'Inclusion', exclusion: 'Exclusion',
  exposure: 'Exposure', washout: 'Washout', covariate: 'Covariates', outcome: 'Outcome and follow-up', followup: 'Outcome and follow-up' };


// ---- measuring ----
// Calibri-compatible advance widths (Carlito) for regular and bold; other fonts use the same table, so keep Calibri,
// Carlito or another metric-compatible face. CJK and other wide glyphs count a full em, unknown glyphs 0.55 em.
const WIDE = /[ᄀ-ᇿ　-鿿가-힯＀-￯]/;
function glyph(c, bold) {
  if (c === '\u00a0') c = ' '; else if (c === '\u2011') c = '-';
  const t = METRICS[bold ? 'b' : 'r'];
  if (t[c] !== undefined) return t[c] / 1000;
  return WIDE.test(c) ? 1.05 : 0.6;   // wide glyphs err long; fallback faces differ, so check Korean and other scripts on the render
}
// Hangul and other CJK characters (for the font split and the render check).
const CJK_CH = '\u1100-\u11ff\u3040-\u30ff\u3130-\u318f\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef';
const CJK_RUN = new RegExp(`([${CJK_CH}]+(?:[ \\u00a0]+[${CJK_CH}]+)*)`);
const hasCjk = t => new RegExp(`[${CJK_CH}]`).test(String(t));
// Malgun Gothic comes with Office on Windows and on the Mac, so a Korean deck keeps its face on another computer.
const defaultCjkFont = () => 'Malgun Gothic';
// Width in inches of one line of text at pt points; charSpacing is in points added after every character.
function textWidth(text, pt, { bold = false, charSpacing = 0 } = {}) {
  let em = 0, n = 0;
  for (const c of String(text)) { em += glyph(c, bold); n++; }
  return (em * pt + n * charSpacing) / 72;
}
function prepareText(runs, w, pt, { bold = false, charSpacing = 0, keepLastWords = false } = {}) {
  const list = typeof runs === 'string' ? [{ text: runs }] :
    runs.map(run => typeof run === 'string' ? { text: run } : run);
  const source = list.map(run => String(run.text) + (run.options?.breakLine ? '\n' : '')).join('');
  const bind = space => '\u00a0'.repeat(space.length);
  let text = source.replace(/((?<![\p{L}\p{N}])\p{Nd}+(?:[.,]\p{Nd}+)*)([ \t]+)(?=\p{L})/gu,
    (_, number, space) => number + bind(space));
  if (keepLastWords || source.trimEnd().endsWith('?')) {
    // Preserve authored breaks and keep the last two words together when they fit.
    const pair = /(\S+)([ \t]+)(\S+)(?=[ \t]*$)/u;
    const weight = bold || list.some(run => run.options?.bold);
    const fits = line => textWidth(line, pt, { bold: weight, charSpacing }) <= w * SAFETY;
    text = text.split(/(\r?\n)/).map(line => fits(line) ? line :
      line.replace(pair, (phrase, first, space, last) => fits(phrase) ? first + bind(space) + last : phrase)
    ).join('');
  }
  if (typeof runs === 'string') return text;
  let offset = 0;
  return list.map(run => {
    const end = offset + String(run.text).length;
    const next = { ...run, text: text.slice(offset, end) };
    offset = end + (run.options?.breakLine ? 1 : 0);
    return next;
  });
}
// Runs: a string, or [{ text, options: { bold, breakLine, color } }]. Returns paragraphs of [{text, bold}] pieces.
function toParagraphs(runs, boldAll = false) {
  const list = typeof runs === 'string' ? [{ text: runs, options: {} }] : runs.map(r => (typeof r === 'string' ? { text: r, options: {} } : { text: r.text, options: r.options || {} }));
  const paras = [[]];
  for (const r of list) {
    const parts = String(r.text).split(/\r?\n/);
    parts.forEach((p, i) => {
      if (i > 0) paras.push([]);
      if (p) paras[paras.length - 1].push({ text: p, bold: boldAll || !!r.options.bold });
    });
    if (r.options.breakLine) paras.push([]);
  }
  if (!paras[paras.length - 1].length && paras.length > 1) paras.pop();
  return paras;
}
// Number of lines the runs take in a box w inches wide (zero insets), wrapped at spaces. A word wider than the box wraps
// by character in one step, so the loop always ends. A width under 0.1 in is rejected.
function wrapLines(runs, w, pt, options = {}) {
  if (!(w >= 0.1) || !(pt > 0)) {
    const e = new Error(`text box width ${Number.isFinite(w) ? w.toFixed(2) : w} in is too small to hold text ("${(typeof runs === 'string' ? runs : runs.map(r => r.text || r).join('')).slice(0, 40)}")`);
    e.kitRange = true; throw e;
  }
  const { bold = false, charSpacing = 0 } = options;
  const usable = w * SAFETY;
  let total = 0;
  for (const para of toParagraphs(prepareText(runs, w, pt, options), bold)) {
    let lines = 1, cur = 0;
    const tokens = [];
    for (const piece of para) {
      for (const part of piece.text.match(/[^ \t\f\v]+|[ \t\f\v]+/g) || []) {
        const space = /^[ \t\f\v]/.test(part);
        // both PowerPoint and LibreOffice may break a line after the hyphen inside a word
        part.split(/(?<=\p{L}-)(?=\p{L})/u).forEach((bit, i) => {
          const width = textWidth(bit, pt, { bold: piece.bold, charSpacing });
          if (!i && tokens.at(-1)?.space === space) tokens.at(-1).width += width;
          else tokens.push({ space, width });
        });
      }
    }
    for (const { space, width } of tokens) {
      if (space) { cur += width; continue; }
      if (width > usable) {                                    // oversized word: break by character
        if (cur > 0) { lines++; cur = 0; }
        const extra = Math.ceil(width / usable) - 1;
        lines += extra; cur = width - extra * usable;
      } else if (cur > 0 && cur + width > usable) { lines++; cur = width; } else cur += width;
    }
    total += lines;
  }
  return total;
}
// true when wrapping leaves one short word alone on the last line; the larger of two text sizes is not worth that
const leavesOrphan = (text, w, pt, o) => String(text).split('\n').some(line => {
  const words = line.trim().split(/\s+/);
  return words.length > 2 && wrapLines(words.slice(0, -1).join(' '), w, pt, o) < wrapLines(line, w, pt, o);
});
const lineHeight = pt => pt * LINE / 72;
const textHeight = (runs, w, pt, o) => wrapLines(runs, w, pt, o) * lineHeight(pt);
const keepsLastWords = role => ['title', 'heading', 'label', 'section'].includes(role);

// ---- helpers ----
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
// Display labels for the section names and the Backup word, for a deck in another language: one "Key<TAB>label"
// line each in a text file, using the keys in DEFAULT_LABELS.
function sectionLabels(file) {
  const labels = Object.assign({}, DEFAULT_LABELS);
  if (!file || !fs.existsSync(file)) return labels;
  for (const line of fs.readFileSync(file, 'utf8').replace(/^﻿/, '').split(/\r?\n/)) {
    if (!line.trim() || line.trim().startsWith('#')) continue;
    const [key, label] = line.split('\t').map(x => (x || '').trim());
    if (!(key in DEFAULT_LABELS) || !label) throw new Error(`${file}: expected "<${Object.keys(DEFAULT_LABELS).join('|')}><TAB>label": ${line}`);
    labels[key] = label;
  }
  return labels;
}


// Round down so a figure drawn to these dimensions fits the entire zone.
function figureSize(zone, options = {}) {
  rejectRemovedOptions(options);
  return { w: Math.floor(zone.w * 100) / 100, h: Math.floor(zone.h * 100) / 100 };
}
const STATUS_H = 0.34;

// ---- trimming near-white borders from a PNG (8-bit, non-interlaced; other files are placed untrimmed) ----
function decodePng(buf) {
  if (buf.slice(1, 4).toString() !== 'PNG') return null;
  let p = 8, ihdr = null, plte = null; const idat = []; let dpiX = null;
  while (p < buf.length) {
    const len = buf.readUInt32BE(p), type = buf.slice(p + 4, p + 8).toString(), data = buf.slice(p + 8, p + 8 + len);
    if (type === 'IHDR') ihdr = { w: data.readUInt32BE(0), h: data.readUInt32BE(4), depth: data[8], color: data[9], interlace: data[12] };
    else if (type === 'IDAT') idat.push(data);
    else if (type === 'pHYs' && data[8] === 1) dpiX = data.readUInt32BE(0);
    else if (type === 'IEND') break;
    p += 12 + len;
  }
  if (!ihdr || ihdr.depth !== 8 || ihdr.interlace !== 0 || ![0, 2, 4, 6].includes(ihdr.color)) return null;
  const ch = { 0: 1, 2: 3, 4: 2, 6: 4 }[ihdr.color], stride = ihdr.w * ch;
  const raw = zlib.inflateSync(Buffer.concat(idat)), px = Buffer.alloc(ihdr.h * stride);
  for (let y = 0; y < ihdr.h; y++) {
    const f = raw[y * (stride + 1)], src = y * (stride + 1) + 1, dst = y * stride;
    for (let x = 0; x < stride; x++) {
      const a = x >= ch ? px[dst + x - ch] : 0, b = y > 0 ? px[dst - stride + x] : 0, c = x >= ch && y > 0 ? px[dst - stride + x - ch] : 0;
      let v = raw[src + x];
      if (f === 1) v += a; else if (f === 2) v += b; else if (f === 3) v += (a + b) >> 1;
      else if (f === 4) { const pp = a + b - c, pa = Math.abs(pp - a), pb = Math.abs(pp - b), pc = Math.abs(pp - c); v += pa <= pb && pa <= pc ? a : (pb <= pc ? b : c); }
      px[dst + x] = v & 255;
    }
  }
  return { w: ihdr.w, h: ihdr.h, ch, color: ihdr.color, px, dpiX };
}
const CRC = (() => { const t = new Int32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c; } return t; })();
const crc32 = b => { let c = -1; for (const x of b) c = CRC[(c ^ x) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
function pngChunk(type, data) { const b = Buffer.alloc(12 + data.length); b.writeUInt32BE(data.length, 0); b.write(type, 4); data.copy(b, 8); b.writeUInt32BE(crc32(b.slice(4, 8 + data.length)), 8 + data.length); return b; }
// Crop the picture to its non-white area (every channel under 245), keeping marginIn inches; returns { file, w, h, dpi, trimmed } in pixels.
function trimPicture(file, marginIn) {
  const info = imageInfo(file), img = decodePng(fs.readFileSync(file));
  if (!img) return { file, w: info.w, h: info.h, dpi: info.dpi, trimmed: false };
  const ink = (x, y) => {
    const o = (y * img.w + x) * img.ch;
    if (img.color === 4 || img.color === 6) { if (img.px[o + img.ch - 1] < 10) return false; }   // transparent counts as white
    for (let c = 0; c < (img.color === 0 || img.color === 4 ? 1 : 3); c++) if (img.px[o + c] < 245) return true;
    return false;
  };
  let x0 = img.w, y0 = img.h, x1 = -1, y1 = -1;
  for (let y = 0; y < img.h; y++) for (let x = 0; x < img.w; x++) if (ink(x, y)) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  if (x1 < 0) return { file, w: info.w, h: info.h, dpi: info.dpi, trimmed: false };
  const m = Math.round(marginIn * info.dpi);
  x0 = Math.max(0, x0 - m); y0 = Math.max(0, y0 - m); x1 = Math.min(img.w - 1, x1 + m); y1 = Math.min(img.h - 1, y1 + m);
  const w = x1 - x0 + 1, h = y1 - y0 + 1;
  if (w === img.w && h === img.h) return { file, w, h, dpi: info.dpi, trimmed: false };
  const stride = w * img.ch, rows = Buffer.alloc(h * (stride + 1));
  for (let y = 0; y < h; y++) img.px.copy(rows, y * (stride + 1) + 1, ((y0 + y) * img.w + x0) * img.ch, ((y0 + y) * img.w + x0 + w) * img.ch);
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = img.color;
  const phys = Buffer.alloc(9); const ppm = Math.round(info.dpi / 0.0254); phys.writeUInt32BE(ppm, 0); phys.writeUInt32BE(ppm, 4); phys[8] = 1;
  const out = Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), pngChunk('IHDR', ihdr), pngChunk('pHYs', phys), pngChunk('IDAT', zlib.deflateSync(rows)), pngChunk('IEND', Buffer.alloc(0))]);
  const dir = path.join(os.tmpdir(), 'deck_kit_trim'); fs.mkdirSync(dir, { recursive: true });
  const f2 = path.join(dir, crypto.createHash('md5').update(out).digest('hex') + '.png'); fs.writeFileSync(f2, out);
  return { file: f2, w, h, dpi: info.dpi, trimmed: true };
}

// Share of a PNG's inked pixels that are blue. A blue exhibit takes ink marks, because an accent mark would not stand out on it.
function blueShare(file) {
  const img = decodePng(fs.readFileSync(file));
  if (!img || ![2, 6].includes(img.color)) return 0;
  let blue = 0, inked = 0;
  for (let i = 0; i < img.w * img.h; i += 7) {
    const o = i * img.ch, r = img.px[o], g = img.px[o + 1], b = img.px[o + 2];
    if (Math.min(r, g, b) > 235) continue;
    inked++;
    if (b > 90 && b - r > 50 && b >= g) blue++;
  }
  return inked ? blue / inked : 0;
}

// ---- image size without decoding ----
function imageInfo(file) {
  const b = fs.readFileSync(file);
  if (b.slice(1, 4).toString() === 'PNG') {
    const w = b.readUInt32BE(16), h = b.readUInt32BE(20);
    let dpi = DPI, p = 8;
    while (p < b.length - 12) {
      const len = b.readUInt32BE(p), type = b.slice(p + 4, p + 8).toString();
      if (type === 'pHYs' && b[p + 16] === 1) dpi = Math.round(b.readUInt32BE(p + 8) * 0.0254);
      if (type === 'IDAT') break;
      p += 12 + len;
    }
    return { w, h, dpi };
  }
  if (b[0] === 0xff && b[1] === 0xd8) {
    let p = 2;
    while (p < b.length) {
      if (b[p] !== 0xff) { p++; continue; }
      const m = b[p + 1];
      if (m >= 0xc0 && m <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(m)) return { w: b.readUInt16BE(p + 7), h: b.readUInt16BE(p + 5), dpi: DPI };
      p += 2 + b.readUInt16BE(p + 2);
    }
  }
  throw new Error(`${file}: only PNG and JPEG pictures are supported`);
}


// ---- the deck ----
const HOLDER_NAMES = { headline: 'Headline', section: 'Section tag', source: 'Source line' };
const REMOVED = {
  cards: 'put the explanation on the exhibit instead: s.table({ markRows, markCells, cellNotes }), s.figure({ marks, callouts }), or a declared cue',
  chain: 'draw the sequence with s.canvas(zone): c.box and c.arrow, or c.lane for a timeline',
  band: 'say it aloud or use the headline',
  carve: 'use a layout with a visual and attached cues',
  note: 'put the point in the talk point',
  summary: 'choose a form for the summary viewer task',
  aside: 'put a necessary qualifier in its group',
  mockBadge: 'pass mock: true to the exhibit to add its visible mock label',
};

function rejectRemovedOptions(options) {
  for (const key of ['caption', 'selected', 'carve', 'note', 'inlineCaption']) {
    if (Object.hasOwn(options, key)) throw new Error(`The ${key} option was removed. Say it in the talk point, or attach a cue to the visual.`);
  }
}

const ROLES_PART = 'customXml/researchDeckRoles.xml';
const FURNITURE = new Set(['presenter', 'section', 'slide-number', 'status', 'mock-label']);

function rejectFurniture(role) {
  if (FURNITURE.has(role)) throw new Error(`The ${role} role is reserved for deck furniture`);
}

const digest = value => crypto.createHash('sha256').update(value).digest('hex');
const textDigest = text => digest(text.normalize('NFKC').trim().replace(/\s+/g, ' '));

function publicRoles(full, serialized) {
  const pick = (object, keys) => Object.fromEntries(keys.filter(k => Object.hasOwn(object, k)).map(k => [k, object[k]]));
  return {
    version: 2, kind: full.kind, recordId: full.recordId, sidecarSha256: digest(serialized),
    slides: full.slides.map(s => {
      const groupIds = new Map(Object.keys(s.groups).map((name, i) => [name, `Group ${i + 1}`]));
      const group = name => groupIds.get(name) ?? (name && (
        /^Research Deck [A-Za-z]+ \d+$/.test(name) ? name : `Group ${digest(name).slice(0, 12)}`
      ));
      const textRole = (t, i) => ({
        ...pick(t, ['shape', 'role', 'optional', 'box', 'row', 'col', 'lines', 'furniture']),
        ...(t.name ? { name: `Slot ${i + 1}` } : {}),
        ...(t.parent ? { parent: group(t.parent) } : {}),
        textSha256: textDigest(t.text),
        hasReason: typeof t.reason === 'string' && !!t.reason.trim(),
      });
      return {
        ...pick(s, ['id', 'form', 'backup', 'mock', 'mockLabels', 'statusZones']),
        groups: Object.fromEntries(Object.entries(s.groups).map(([name, box]) => [group(name), box])),
        sidePanel: groupIds.get('side'),
        text: s.text.map(textRole),
        visuals: s.visuals.map(v => ({
          ...pick(v, ['shape', 'kind', 'box', 'members', 'supplementary', 'valuesSha256']),
          name: group(v.name),
          ...(v.text ? { text: v.text.map(textRole) } : {}),
        })),
        exhibits: s.exhibits.map(e => ({
          ...pick(e, ['shape', 'sha256', 'perceptualHash', 'bounds', 'crop', 'ratio', 'kind', 'supplementary', 'original', 'dpi', 'pixels', 'textPt']),
          ...(e.smallTextReason && { hasSmallTextReason: true }),
          ...(Number.isInteger(e.source?.page) ? { page: e.source.page } : {}),
        })),
      };
    }),
  };
}


function newDeck(opt = {}) {
  if (!opt.out) throw new Error('newDeck needs { out }');
  if ((process.env.DECK_OWNER_FILE || fs.existsSync(opt.out)) && !opt.ownerChangesReviewed) {
    throw new Error('Start from the owner’s saved copy with deck.sh revise. Set ownerChangesReviewed only after preserving its edits in the builder.');
  }
  const font = opt.font || 'Calibri', lang = opt.lang || 'en-US';
  const cjkFont = opt.cjkFont || defaultCjkFont();
  const collect = !!opt.collectErrors || process.env.DECK_COLLECT === '1', problems = [];
  const customLabels = { ...opt.labels, ...(opt.labelsFile && sectionLabels(opt.labelsFile)) };
  const labels = { ...DEFAULT_LABELS, ...customLabels };
  labels.Appendix = customLabels.Appendix ?? customLabels.Backup ?? labels.Appendix;
  const pres = new pptxgen();
  pres.layout = 'LAYOUT_WIDE';
  pres.theme = { headFontFace: font, bodyFontFace: font, lang };
  pres.title = opt.title || 'Research presentation';
  pres.subject = '';
  if (opt.author) pres.author = opt.author;
  // Real slide layouts: the headline, section tag, source line and slide number are placeholders, so their look and
  // position are changed once in PowerPoint's slide master view.
  const holder = (name, type, box, role, over = {}) => {
    const r = { ...ROLES[role], ...over };
    return { placeholder: { text: { headline: 'Headline', section: 'SECTION', source: 'Source' }[name], options: { name, type, ...box, margin: 0, align: 'left', valign: r.valign || 'top',
      fontFace: font, fontSize: r.size, bold: !!r.bold, color: r.color, charSpacing: r.charSpacing || 0 } } };
  };
  const number = { ...ZONE.number, fontFace: font, fontSize: SIZE.foot, color: COLOR.grey, align: 'right', valign: 'bottom', margin: 0 };
  const tag = holder('section', 'body', { x: L, y: ZONE.section.y, w: CW, h: ZONE.section.h }, 'section');
  const HOLDERS = {
    Content: { section: tag, headline: holder('headline', 'title', { x: L, y: ZONE.title.y, w: CW, h: lineHeight(SIZE.title) }, 'title') },
    'Content, two-line headline': { section: tag, headline: holder('headline', 'title', { x: L, y: ZONE.title.y, w: CW, h: 2 * lineHeight(SIZE.title) }, 'title') },
    Cover: { headline: holder('headline', 'title', { x: L, y: 2.4, w: 10.6, h: 3 * lineHeight(SIZE.cover) }, 'title', { size: SIZE.cover }) },
    'Paper cover': { section: holder('section', 'body', { x: L, y: 1.02, w: 6.1, h: ZONE.section.h }, 'section'),
      headline: holder('headline', 'title', { x: L, y: 1.38, w: 6.1, h: 6 * lineHeight(SIZE.cover) }, 'title', { size: SIZE.cover }) },
    Divider: { section: holder('section', 'body', { x: L, y: 2.55, w: 10.6, h: ZONE.section.h }, 'section'),
      headline: holder('headline', 'title', { x: L, y: 2.92, w: 10.6, h: 3 * lineHeight(SIZE.divider) }, 'title', { size: SIZE.divider }) },
  };
  for (const kind of ['Content', 'Content, two-line headline']) {
    HOLDERS[kind].source = holder('source', 'body', { x: L, y: ZONE.number.y + ZONE.number.h - 2 * lineHeight(SIZE.foot), w: 11, h: 2 * lineHeight(SIZE.foot) }, 'foot', { valign: 'bottom' });
  }
  const layoutBox = (layout, name) => {
    const { x, y, w, h } = structuredClone(HOLDERS[layout][name].placeholder.options);
    return { x, y, w, h };
  };
  for (const [title, holders] of Object.entries(HOLDERS)) {
    pres.defineSlideMaster({ title, background: { color: COLOR.white }, objects: structuredClone(Object.values(holders)),
      ...(title.startsWith('Content') && { slideNumber: { ...number } }) });
  }
  let count = 0, backup = false;
  const plan = { kind: 'progress', ...opt.plan };
  const parts = triggeredParts(plan);
  const hasFooter = opt.footer !== false;
  const recordId = crypto.randomUUID();
  const imageFiles = new Map();
  const records = new Map();
  const drawings = new Map();   // slide -> its check for tinted boxes no line reaches, run when the drawing is complete
  const contexts = new Map();
  const enclosureCandidates = new WeakSet();
  function addSlide(o, layout) {
    const id = o.id;
    if (typeof id !== 'string' || !/^[a-zA-Z0-9][a-zA-Z0-9._-]*$/.test(id) || [...records.values()].some(r => r.id === id)) {
      throw new Error(`Slide ID is invalid or already in use: ${id}`);
    }
    const slide = pres.addSlide({ masterName: layout });
    slide._slideNumberProps = null;
    slide._name = id; // PptxGenJS serializes this into the slide's cSld name.
    count++;
    records.set(slide, {
      id, form: o.form ?? null, backup: backup || ['Appendix', 'Backup'].includes(o.section), viewerTask: o.viewerTask ?? null, talkPoint: o.talkPoint ?? null,
      evidence: o.evidence ?? null, readingOrder: o.readingOrder ?? null, part: o.part ?? null,
      text: [], visuals: [], groups: {}, exhibits: [], mockLabels: [], statusZones: {},
    });
    if (o.notes) slide.addNotes(Array.isArray(o.notes) ? o.notes.join('\n') : o.notes);
    return slide;
  }
  const patches = [];  // post-save XML patches for what pptxgenjs cannot write: pattern fills, arrow shaft thickness
  let nameSeq = 0;
  const uniqueName = base => `Research Deck ${base} ${++nameSeq}`;
  const sec = key => (labels[key] !== undefined ? labels[key] : key);

  // Runs holding Hangul or other CJK are split into Latin and CJK runs; the CJK runs get the CJK font. No space is added at a boundary.
  function splitCjk(list) {
    const out = [];
    // a line break inside a run becomes its own paragraph end first; otherwise pptxgenjs also breaks where the script changes
    const lines = list.flatMap(r => {
      const parts = String(r.text).split(/\r?\n/);
      if (parts.length === 1 || !hasCjk(r.text)) return [r];
      return parts.map((text, i) => ({ text, options: { ...r.options, ...(i < parts.length - 1 && { breakLine: true }) } }));
    });
    for (const r of lines) {
      const text = String(r.text);
      if (!hasCjk(text)) { out.push(r); continue; }
      const parts = text.split(CJK_RUN).filter(x => x !== '');
      parts.forEach((part, i) => {
        const o = Object.assign({}, r.options);
        if (i < parts.length - 1) delete o.breakLine;
        if (hasCjk(part)) o.fontFace = cjkFont;
        out.push({ text: part, options: o });
      });
    }
    return out;
  }
  // text box with role styling; every piece of text is a real text run
  function put(slide, runs, box, role, over = {}, declaration = {}) {
    const r = Object.assign({}, ROLES[role || 'body'], over);
    const list = typeof runs === 'string' ? [{ text: runs }] : runs.map(x => typeof x === 'string' ? { text: x } : x);
    for (const { options } of list) { if (options?.fontSize) inScale(options.fontSize); if (options?.color) inPalette(options.color); }
    const prepared = prepareText(list, box.w, r.size, {
      ...r, keepLastWords: r.keepLastWords ?? keepsLastWords(role),
    });
    const out = splitCjk(prepared.map(x => ({ text: x.text, options: structuredClone(x.options || {}) })));   // a clone: pptxgenjs writes link ids into the options it is given
    const extra = {};
    for (const k of ['shape', 'fill', 'line', 'rotate', 'objectName']) if (over[k] !== undefined) extra[k] = over[k];
    const record = records.get(slide);
    const context = contexts.get(slide);
    const text = list.map(x => String(x.text) + (x.options?.breakLine ? '\n' : '')).join('');
    extra.objectName = HOLDER_NAMES[declaration.holder] || extra.objectName || uniqueName('Text');
    if (text.trim()) {
      const kind = declaration.role ?? (role === 'title' ? 'headline' : context?.drawing ? 'visual-label' : role);
      const parent = declaration.parent ?? context?.parent ?? null;
      const nameRole = kind === 'visual-content' ? 'visual-label' : kind;
      const name = declaration.name ?? (kind === 'headline' ? 'headline' : `${nameRole}-${record.text.length + 1}`);
      const shape = extra.objectName;
      const entry = {
        shape, name, text, role: kind, parent, optional: declaration.optional ?? true,
        reason: declaration.reason ?? null,
        box, lines: declaration.lines, furniture: declaration.furniture,
      };
      if (declaration.checkEnclosure) enclosureCandidates.add(entry);
      record.text.push(entry);
    }
    if (declaration.holder) {   // position and look come from the slide layout; finalizeDeck removes the copies pptxgenjs writes
      slide.addText(out, { placeholder: declaration.holder, objectName: extra.objectName });
      return;
    }
    slide.addText(out, Object.assign({
      x: box.x, y: box.y, w: box.w, h: box.h, fontFace: font, lang, fontSize: r.size, bold: !!r.bold, italic: !!r.italic, color: r.color,
      charSpacing: r.charSpacing, align: r.align || 'left', valign: r.valign || 'top', margin: r.margin === undefined ? 0 : r.margin, fit: 'none', wrap: true,
    }, extra));
  }

  function classifyEnclosedLabels(slide, entries) {
    const panels = slide._slideObjects.filter(object => {
      const o = object.options;
      return ['rect', 'roundRect'].includes(object.shape) && (object.text === null || o.shape)
        && ((o.fill?.color && o.fill.transparency !== 100) ||
          (o.line?.color && o.line.type !== 'none' && o.line.transparency !== 100 && o.line.width !== 0))
        && [o.x, o.y, o.w, o.h].every(Number.isFinite) && o.w > 0 && o.h > 0 && !o.rotate;
    }).map(object => object.options);
    return entries.map(entry => {
      if (!enclosureCandidates.has(entry)) return entry;
      const { x, y, w, h } = entry.box;
      const eps = 0.02;
      if (panels.some(p => x >= p.x - eps && y >= p.y - eps
          && x + w <= p.x + p.w + eps && y + h <= p.y + p.h + eps)) {
        return { ...entry, role: 'visual-content', optional: false };
      }
      return entry;
    });
  }

  const required = (name, reason, role = name) => ({
    name, reason, role, optional: false, furniture: FURNITURE.has(role) || undefined,
  });
  // Furniture text goes into its layout placeholder. The section tag is set in capitals.
  function furnish(slide, layout, name, text, reason) {
    const box = layoutBox(layout, name);
    const role = { headline: 'title', source: 'foot' }[name] || name;
    const over = { headline: { size: HOLDERS[layout].headline.placeholder.options.fontSize } }[name] || {};
    put(slide, name === 'section' ? String(text).toUpperCase() : String(text), box, role, over, { ...required(name, reason), holder: name });
  }
  function picture(slide, file, box, options = {}) {
    const record = records.get(slide);
    const { w, h, dpi } = imageInfo(file);
    const shape = uniqueName('Picture');
    const bytes = fs.readFileSync(file);
    const sha256 = digest(bytes);
    if (!imageFiles.has(sha256)) imageFiles.set(sha256, path.resolve(file));
    slide.addImage({ path: file, ...box, altText: options.alt, objectName: shape });
    const exhibit = {
      shape, asset: path.basename(file), sha256,
      source: options.source ?? null, sourceBounds: options.bounds ?? null, bounds: options.bounds ?? [0, 0, w, h],
      crop: [0, 0, 0, 0], ratio: w / h, kind: options.kind || 'figure',
      supplementary: !!options.supplementary, original: !!options.original,
      dpi, pixels: [w, h], textPt: options.textPt ?? null, smallTextReason: options.smallTextReason ?? null, sourceText: options.sourceText ?? null,
    };
    record.exhibits.push(exhibit);
    record.visuals.push({ shape, name: contexts.get(slide)?.parent || shape, kind: exhibit.kind, box });
    return exhibit;
  }

  // ---- slides without the standard frame ----
  const api = {
    parts,
    planTemplate: parts.planTemplate,
    planPrompts: parts.planPrompts,
    reviewChecklist: parts.reviewChecklist,
    when(part, build) { return parts.enabled(part) ? build(api) : null; },
    cover({ id = 'cover', title, subtitle, subtitleReason, date, ...o }) {
      rejectRemovedOptions(o);
      if (plan.kind === 'journal') return journalCover({ id, title, date, ...o });
      const name = `cover "${title}"`, box = layoutBox('Cover', 'headline'), w = box.w;
      const hT = fit(name, 'title', title, w, box.h, SIZE.cover, { bold: true, keepLastWords: true });
      const hS = subtitle ? fit(name, 'subtitle', subtitle, w, 3 * lineHeight(SIZE.coverSub), SIZE.coverSub, { keepLastWords: true }) : 0;
      const s = addSlide({ id, form: 'cover', ...o }, 'Cover');
      furnish(s, 'Cover', 'headline', title, 'Identifies the planned paper');
      let y = box.y + hT + 0.25;
      if (subtitle) { put(s, subtitle, { x: L, y, w, h: hS }, 'body', { size: SIZE.coverSub, color: COLOR.grey, keepLastWords: true }, { name: 'subtitle', reason: subtitleReason }); y += hS + 0.2; }
      const meta = [opt.author, date].filter(Boolean).join('   ·   ');
      if (meta) put(s, meta, { x: L, y, w, h: lineHeight(SIZE.label) }, 'detail', { color: COLOR.grey }, required('presenter', 'Identifies the presenter or date'));
      return s;
    },
    // A divider is optional and plain: a grey word, then the section's one-sentence conclusion or scope. skip: true makes the call a no-op.
    section({ id, label, title, skip, ...o }) {
      if (skip) return null;
      rejectRemovedOptions(o);
      const text = sec(label), box = layoutBox('Divider', 'headline');
      const distinct = title && title.trim() !== text.trim();
      const head = distinct ? title : text;
      fit(`section "${head}"`, 'title', head, box.w, box.h, SIZE.divider, { bold: true, keepLastWords: true });
      const s = addSlide({ id, form: 'section', section: label, ...o }, 'Divider');
      if (distinct) furnish(s, 'Divider', 'section', text, 'Names the paper section');
      furnish(s, 'Divider', 'headline', head, 'Introduces the paper section');
      return s;
    },
    // The last slide of the main talk: a short thank-you and, if wanted, the paper's reference.
    closing({ id = 'closing', title = labels.closing, line, ...o } = {}) {
      rejectRemovedOptions(o);
      const box = layoutBox('Divider', 'headline');
      const hT = fit('closing', 'title', title, box.w, box.h, SIZE.divider, { bold: true, keepLastWords: true });
      const s = addSlide({ id, form: 'closing', ...o }, 'Divider');
      furnish(s, 'Divider', 'headline', title, 'Closes the talk');
      if (line) put(s, line, { x: L, y: box.y + hT + 0.3, w: CW, h: fit('closing', 'reference', line, CW, 1, SIZE.label) }, 'detail', { color: COLOR.grey }, required('citation', 'Repeats the reference of the paper'));
      return s;
    },
    appendix(o = {}) {
      backup = true;
      return api.section({ ...o, label: 'Appendix' });
    },
    backup(o = {}) { return api.appendix(o); },
    slide(o = {}) { return o.part && !parts.enabled(o.part) ? null : makeSlide(o); },
    async save() {
      for (const [slide, check] of drawings) if (records.has(slide)) problems.push(...check().filter(m => !problems.includes(m)));
      if (problems.length) throw new Error(`${problems.length} problem${problems.length > 1 ? 's' : ''} found, no file written:\n` + problems.map((m, i) => `${i + 1}. ${m}`).join('\n'));
      const slides = [...records].map(([slide, record]) => ({
        ...record, text: classifyEnclosedLabels(slide, record.text),
      }));
      const exhibits = slides.flatMap(slide => slide.exhibits);
      const keys = [...new Set(exhibits.map(exhibit => exhibit.sha256))];
      if (keys.length) {
        const hashes = JSON.parse(execFileSync(path.join(__dirname, '../scripts/deck.sh'), ['image-hash'], {
          input: JSON.stringify(keys.map(key => imageFiles.get(key))), encoding: 'utf8',
        }));
        const byDigest = new Map(keys.map((key, i) => [key, hashes[i]]));
        for (const exhibit of exhibits) exhibit.perceptualHash = byDigest.get(exhibit.sha256);
      }
      const full = { version: 2, kind: plan.kind, recordId, slides };
      const roles = JSON.stringify(full, null, 2) + '\n';
      // Patch the package before publishing it. A failed patch leaves no new incomplete deck.
      const file = await pres.write({ outputType: 'nodebuffer' });
      const result = await finalizeDeck(file, patches, JSON.stringify(publicRoles(full, roles)), font);
      const requested = path.resolve(opt.out);
      const runDir = process.env.DECK_RUN_DIR && path.resolve(process.env.DECK_RUN_DIR);
      fs.mkdirSync(path.dirname(requested), { recursive: true });
      const out = runDir && path.dirname(requested) === runDir
        ? requested
        : path.join(fs.mkdtempSync(path.join(path.dirname(requested), 'run.')), path.basename(requested));
      const temp = `${out}.${recordId}.tmp`;
      try {
        fs.writeFileSync(temp, result, { flag: 'wx' });
        fs.writeFileSync(`${out}.roles.json`, roles, { flag: 'wx' });
        try { fs.linkSync(temp, out); }
        catch (error) { fs.rmSync(`${out}.roles.json`); throw error; }
      } finally { fs.rmSync(temp, { force: true }); }
      console.log(`PowerPoint: ${out}`);
      return out;
    },
    pptx: pres,
  };

  function journalCover({ id = 'cover', title, citation, page1, date, presenter, ...o }) {
    if (!title?.trim() || !citation?.trim() || !page1?.path) {
      throw new Error('The journal cover needs a paper title, citation and page-1 image');
    }
    const box = layoutBox('Paper cover', 'headline'), w = box.w;
    const right = { x: L + w + 2 * G, y: 0.48, w: CW - w - 2 * G, h: 6.54 };
    const titleH = fit('journal cover', 'title', title, w, box.h, SIZE.cover, { bold: true, keepLastWords: true });
    const citeH = fit('journal cover', 'citation', citation, w, 1.7, SIZE.label);
    const meta = [presenter || opt.author, date].filter(Boolean).join('\n');
    const metaH = meta ? fit('journal cover', 'presenter and date', meta, w, 0.95, SIZE.label) : 0;
    const info = imageInfo(page1.path);
    const scale = Math.min(right.w / info.w, right.h / info.h);
    const pw = info.w * scale, ph = info.h * scale;
    rejectRemovedOptions(o);
    let y = box.y + titleH + 0.32;
    if (y + citeH + 0.32 + metaH > H - 0.4) throw new Error('The journal cover text is taller than the slide. Shorten the citation or the presenter lines.');
    const s = addSlide({
      viewerTask: 'Identify the paper from the citation and first page.',
      readingOrder: 'Title and citation, then the first page.',
      evidence: page1.source || { page: 1 },
      ...o, id, form: 'titleWithPage1',
    }, 'Paper cover');
    furnish(s, 'Paper cover', 'section', labels.seminar, 'Identifies the seminar');
    furnish(s, 'Paper cover', 'headline', title, 'Identifies the paper');
    put(s, citation, { x: L, y, w, h: citeH }, 'detail', {}, required('citation', 'Credits the paper'));
    if (meta) put(s, meta, { x: L, y: y + citeH + 0.32, w, h: metaH }, 'detail', { color: COLOR.grey }, required('presenter', 'Identifies the presenter or date'));
    picture(s, page1.path, { x: right.x + (right.w - pw) / 2, y: right.y + (right.h - ph) / 2, w: pw, h: ph },
      { ...page1, source: page1.source || { page: 1 }, kind: 'page1', original: page1.original !== false, alt: labels.page1 });
    return s;
  }
  const titleLinesFor = title => wrapLines(title, CW, SIZE.title, { bold: true, keepLastWords: true });
  api.layouts = installLayouts(api, journalCover, { G, SIZE, floor: STYLE.exhibitTextFloor, imageInfo });

  // collect mode (collectErrors: true or DECK_COLLECT=1): errors are gathered and thrown together by save()
  const stubRect = () => { const r = { x: L, y: 1.4, w: CW, h: 0, scale: 1, effectivePt: 99 }; return Object.assign(r, { left: r, right: r, top: r, bottom: r, main: r, strip: r }); };
  const stubSlide = nm => new Proxy({ name: nm }, { get: (t, k) => (k in t ? t[k] : (() => stubCanvas())) });
  const stubCanvas = () => new Proxy(stubRect(), { get: (t, k) => (k in t ? t[k] : (() => stubRect())) });
  const record = e => { problems.push(e.message); return stubRect(); };
  if (collect) for (const k of ['cover', 'section', 'closing', 'appendix', 'backup']) { const fn = api[k]; api[k] = (...a) => { try { return fn(...a); } catch (e) { record(e); return stubSlide(k); } }; }
  // throws when the runs need more than boxH; returns the height they take
  function fit(slideName, what, runs, w, boxH, pt, o = {}) {
    const lines = wrapLines(runs, w, pt, o), h = lines * lineHeight(pt);
    if (h > boxH + 0.01) {
      const shown = (typeof runs === 'string' ? runs : runs.map(r => r.text || r).join('')).replace(/\s+/g, ' ');
      throw new Error(`${slideName}: ${what} needs ${lines} lines (${h.toFixed(2)} in) at ${pt} pt but the box is ${w.toFixed(2)} x ${boxH.toFixed(2)} in: "${shown.slice(0, 70)}${shown.length > 70 ? '...' : ''}". Shorten it, or give it more room.`);
    }
    return h;
  }

  function makeSlide(o) {
    const before = pres.slides.length, countBefore = count, seqBefore = nameSeq, patchBefore = patches.length;
    try { return makeSlideInner(o); }
    catch (e) { while (pres.slides.length > before) records.delete(pres.slides.pop()); count = countBefore; nameSeq = seqBefore; patches.length = patchBefore; if (collect) { record(e); return stubSlide('slide'); } throw e; }   // a failed header leaves no extra slide
  }
  function makeSlideInner(o) {
    rejectRemovedOptions(o);
    if (o.tracker) throw new Error('slide: the step tracker is not part of the kit; use the plain section word (section: "Methods")');
    if (o.scope) throw new Error('slide: scope badges are not part of the kit; give the exhibit a status line (status: "...")');
    const titleLines = o.title ? titleLinesFor(o.title) : 1;
    const layout = titleLines > 1 ? 'Content, two-line headline' : 'Content';
    const s = addSlide(o, layout);
    const slideRecord = records.get(s);
    const n = count;
    const name = `slide ${n}${o.title ? ` ("${String(o.title).slice(0, 40)}")` : ''}`;
    if (titleLines > 2) throw new Error(`${name}: title needs ${titleLines} lines at ${SIZE.title} pt (two at most): "${String(o.title).slice(0, 70)}...". Shorten it.`);
    const top = ZONE.title.y + titleLines * lineHeight(SIZE.title) + ZONE.topAfterTitle;
    const body = { x: L, y: top, w: CW, h: ZONE.bottom - top };

    // section word, title, source, number
    const secText = backup ? sec('Appendix') : (o.section ? sec(o.section) : '');
    if (secText) {
      fit(name, 'section word', secText.toUpperCase(), CW, ZONE.section.h, SIZE.section, { bold: true, charSpacing: ROLES.section.charSpacing, keepLastWords: true });
      furnish(s, layout, 'section', secText, 'Names the paper section');
    }
    if (o.title) furnish(s, layout, 'headline', o.title, 'Labels the slide');
    if (hasFooter && o.footer !== false && o.source) {
      const box = layoutBox(layout, 'source');
      fit(name, 'source line', o.source, box.w, box.h, SIZE.foot);
      furnish(s, layout, 'source', o.source, 'Credits the evidence');
    }
    if (hasFooter && o.footer !== false) s.slideNumber = { ...number };

    const inZone = z => z || body;

    // A result status, when needed, sits above its exhibit.
    function header(z, o, mock = false) {
      rejectRemovedOptions(o);
      if (o.status && !mock && !parts.enabled('workStates')) {
        throw new Error('A result status requires unfinished work in the plan');
      }
      if (mock && !labels.mock?.trim()) throw new Error('A mock exhibit needs a visible mock label');
      const status = mock ? [labels.mock, o.status].filter(Boolean).join(' · ') : o.status;
      if (!status) return z.y;
      const width = textWidth(status, SIZE.small) + 0.1;
      if (width > z.w * SAFETY) throw new Error('The result status does not fit above the exhibit');
      put(s, status, { x: z.x, y: z.y, w: width, h: STATUS_H - 0.04 }, 'small',
        { valign: 'middle' },
        { name: mock ? 'mock-label' : 'result-status', role: mock ? 'mock-label' : 'status', furniture: true,
          reason: o.statusReason ?? (mock ? 'Identifies an exhibit without results' : '') });
      const shape = slideRecord.text.at(-1).shape;
      slideRecord.statusZones[shape] = z;
      if (mock) slideRecord.mockLabels.push(shape);
      return z.y + STATUS_H;
    }
    const addShape = (type, options) => s.addShape(type, { objectName: uniqueName('Shape'), ...options });

    // a label with a leader line, in the accent colour: the one drawing of a mark's explanation (used by tables and figures)
    function leaderLabel(px, py, side, text, bounds, gap = 0.22, reason = '', color = COLOR.accent) {
      const lw = Math.min(textWidth(text, SIZE.small, { bold: true }) + 0.14, bounds.w), lh = 0.26;
      let lx, ly, x2, y2;
      if (side === 'top') { x2 = px; y2 = py - gap; lx = px - lw / 2; ly = y2 - lh; }
      else if (side === 'bottom') { x2 = px; y2 = py + gap; lx = px - lw / 2; ly = y2; }
      else if (side === 'left') { x2 = px - gap; y2 = py; lx = x2 - lw; ly = py - lh / 2; }
      else { x2 = px + gap; y2 = py; lx = x2; ly = py - lh / 2; }
      lx = Math.max(bounds.x, Math.min(lx, bounds.x + bounds.w - lw)); ly = Math.max(bounds.y, Math.min(ly, bounds.y + bounds.h - lh));
      addShape(pres.shapes.LINE, { x: Math.min(px, x2), y: Math.min(py, y2), w: Math.abs(x2 - px), h: Math.abs(y2 - py), line: { color, width: 1 } });
      put(s, text, { x: lx, y: ly, w: lw, h: lh }, 'small', { color, bold: true, align: side === 'left' ? 'right' : (side === 'right' ? 'left' : 'center'), valign: 'middle', fill: { color: COLOR.white } }, { role: 'cue', reason, checkEnclosure: true });
      return { x: lx, y: ly, w: lw, h: lh };
    }

    const alignedX = (z, w, align = 'center') => align === 'left' ? z.x : z.x + (z.w - w) / 2;
    // The size a picture's text has on the slide. The build stops when it is below the floor and the picture could still be larger.
    // A picture that already fills the slide in one direction passes, and so does one with a reason recorded for the reviewer.
    function readable(file, textPt, scale, reason, advice, used = 0) {
      if (!textPt) return null;
      const { w, h, dpi } = imageInfo(file);
      const pt = textPt * scale, floor = STYLE.exhibitTextFloor, largest = Math.min(body.w / (w / dpi), (body.h - used) / (h / dpi));
      if (scale < 0.94 * largest && pt < floor - 0.05 && !reason?.trim()) throw new Error(`${path.basename(file)}: its text would be ${pt.toFixed(1)} pt on the slide, below ${floor} pt. ${advice} If it must stay this small, say why in smallTextReason.`);
      return pt;
    }

    // ---- the slide object ----
    const sl = {
      pptx: s, name,
      zone: () => Object.assign({}, body),
      body: () => Object.assign({}, body),
      split(ratio = 0.5, zone) {
        const z = inZone(zone), lw = (z.w - G) * ratio;
        return { left: { x: z.x, y: z.y, w: lw, h: z.h }, right: { x: z.x + lw + G, y: z.y, w: z.w - lw - G, h: z.h } };
      },
      splitV(ratio = 0.5, zone) {
        const z = inZone(zone), th = (z.h - G) * ratio;
        return { top: { x: z.x, y: z.y, w: z.w, h: th }, bottom: { x: z.x, y: z.y + th + G, w: z.w, h: z.h - th - G } };
      },
      // the rectangle left below a placed rectangle, one gap down
      below(rect, zone) { const z = inZone(zone); const y = rect.y + rect.h + G; return { x: z.x, y, w: z.w, h: z.y + z.h - y }; },
      group(name, box) {
        if (!name || !box || Object.hasOwn(slideRecord.groups, name)) throw new Error(`Invalid or duplicate group: ${name}`);
        Object.defineProperty(slideRecord.groups, name, { value: box, enumerable: true, configurable: true });
        return box;
      },
      visual(name, box, draw) {
        if (typeof draw !== 'function') throw new Error('A layout needs a visual callback');
        sl.group(name, box);
        const region = { name, kind: 'planned-region', box, members: [] };
        const start = s._slideObjects.length;
        slideRecord.visuals.push(region);
        const previous = contexts.get(s);
        contexts.set(s, { parent: name });
        try { return draw(sl, box); }
        finally {
          const seen = new Map();
          region.members = s._slideObjects.map(object => {
            const shape = object.options?.objectName;
            if (!shape) return null;
            const occurrence = (seen.get(shape) || 0) + 1;
            seen.set(shape, occurrence);
            return [shape, occurrence];
          }).slice(start).filter(Boolean);
          contexts.set(s, previous);
        }
      },
      slot({ name, text, reason, role = 'body', parent = null, box, style = 'body' }) {
        rejectFurniture(role);
        if (typeof text !== 'string' || !text.trim()) return null;
        // A caption style on a visual label is drawn as a label.
        const type = style === 'caption' && role === 'visual-label' ? 'label' : style;
        if (!ROLES[type]) throw new Error(`Unknown slot style: ${style}`);
        const z = inZone(box), r = ROLES[type];
        const h = fit(sl.name, name, text, z.w, z.h, r.size, { bold: r.bold, keepLastWords: keepsLastWords(type) });
        const placed = { ...z, h };
        put(s, text, placed, type, {}, { name, reason: reason ?? '', role, parent });
        return placed;
      },
      text(runs, zone, role = 'body', declaration = {}) {
        rejectFurniture(declaration.role ?? role);
        rejectFurniture(role);
        const z = inZone(zone), r = ROLES[role];
        if (!r) throw new Error(`${name}: unknown text role "${role}" (${Object.keys(ROLES).join(', ')})`);
        const h = fit(name, `text "${role}"`, runs, z.w, z.h, r.size, { bold: r.bold, charSpacing: r.charSpacing || 0, keepLastWords: keepsLastWords(role) });
        put(s, runs, { x: z.x, y: z.y, w: z.w, h: z.h }, role, {}, { ...declaration, reason: declaration.reason ?? '' });
        return { x: z.x, y: z.y, w: z.w, h };
      },
      // Peer columns: heading, optional grey line under it, one rule, then the content. Rows line up across the columns.
      //   content: body (runs), items ['one line', ...] or pairs [{ label, value, accent }] with the values in one right-hand column
      // The text is set at the lead size where it fits, else at body size; spare height opens the rows a little.
      textColumns(columns, zone) {
        if (!Array.isArray(columns) || !columns.length) throw new Error('textColumns needs at least one column');
        const z = inZone(zone), gap = columns.length > 1 ? 2 * G : 0, w = (z.w - gap * (columns.length - 1)) / columns.length;
        const content = columns.map(({ body, items, pairs }) => [
          ...(body ? [{ text: body }] : []), ...(items || []).map(text => ({ text })), ...(pairs || []).map(({ label, ...pair }) => ({ text: label, ...pair })),
        ]);
        const plan = ({ head, text, small }) => {
          const heads = columns.map(({ heading, sub }) => ({
            h: wrapLines(heading, w, head, { bold: true, keepLastWords: true }) * lineHeight(head),
            sub: sub ? wrapLines(sub, w, small) * lineHeight(small) : 0,
          }));
          const valueW = value => textWidth(value, text === SIZE.lead ? SIZE.lead : SIZE.body, { bold: true }) / SAFETY + 0.06;
          const labelW = value => value ? w - valueW(value) - 0.15 : w;
          const rowH = Array.from({ length: Math.max(...content.map(rows => rows.length)) }, (_, k) =>
            Math.max(...content.map(rows => !rows[k] ? 0 : wrapLines(rows[k].text, Math.max(labelW(rows[k].value), 0.1), text) * lineHeight(text))));
          const orphan = content.flat().some(item => item.value && labelW(item.value) < longestWord(item.text, text) || typeof item.text === 'string' && leavesOrphan(item.text, Math.max(labelW(item.value), 0.1), text));
          const headH = Math.max(...heads.map(q => q.h + q.sub)), used = headH + 0.32 + rowH.reduce((a, b) => a + b, 0) + 0.14 * Math.max(0, rowH.length - 1);
          return { head, text, small, heads, valueW, labelW, rowH, headH, used, orphan };
        };
        if (content.flat().filter(item => item.accent).length > 1) throw new Error('columns: accent one item, the first thing to look at');
        const longestWord = (text, pt) => Math.max(0.8, ...String(text).split(/\s+/).map(word => textWidth(word, pt) / SAFETY + 0.02));
        const crowded = content.flat().find(({ text, value }) => value && w - textWidth(value, SIZE.body, { bold: true }) / SAFETY - 0.21 < longestWord(text, SIZE.body));
        if (crowded) throw new Error(`the value "${crowded.value}" leaves no room for its label in a ${w.toFixed(2)} in column. Shorten it, use fewer columns, or show it with facts.`);
        const sizes = [{ head: SIZE.lead, text: SIZE.lead, small: SIZE.body }, { head: SIZE.heading, text: SIZE.body, small: SIZE.label }];
        const q = sizes.map(plan).find(p => p.text === SIZE.lead ? p.used <= z.h * 0.92 && !p.orphan : p.used <= z.h + 0.01);
        if (!q) throw new Error(`the columns need ${plan(sizes[1]).used.toFixed(2)} in of height but have ${z.h.toFixed(2)} in. Shorten them, or say a line aloud.`);
        const open = 0.14 + Math.min(0.26, Math.max(0, z.h - q.used) / Math.max(1, q.rowH.length - 1));
        const last = columns.map(({ heading, sub }, i) => {
          const x = z.x + i * (w + gap);
          put(s, heading, { x, y: z.y, w, h: q.heads[i].h }, 'heading', { size: q.head });
          if (sub) put(s, sub, { x, y: z.y + q.heads[i].h, w, h: q.heads[i].sub }, 'detail', { size: q.small, color: COLOR.grey });
          addShape(pres.shapes.LINE, { x, y: z.y + q.headH + 0.1, w, h: 0, line: { color: COLOR.ink, width: 1.25 } });
          let y = z.y + q.headH + 0.32;
          content[i].forEach(({ text, value, accent }, k) => {
            put(s, text, { x, y, w: q.labelW(value), h: q.rowH[k] }, 'body', { size: q.text });
            if (value) put(s, value, { x: x + w - q.valueW(value), y, w: q.valueW(value), h: q.rowH[k] }, 'heading', { size: q.text === SIZE.lead ? SIZE.lead : SIZE.body, align: 'right', ...(accent && { color: COLOR.accent }) });
            y += q.rowH[k] + open;
          });
          return y - open;
        });
        return { ...z, h: Math.max(...last) - z.y };
      },

      // What the presenter reads off an exhibit, each fact kept with its own label: [{ label, value, detail, accent }].
      //   direction 'down' (beside an exhibit) or 'across' (above or below a wide one). One accent at most.
      facts(items, zone, { direction = 'down', measure = false } = {}) {
        if (!Array.isArray(items) || !items.length) throw new Error('facts needs [{ label, value, detail }]');
        if (items.filter(item => item.accent).length > 1) throw new Error('facts: accent one item, the first thing to look at');
        const z = inZone(zone), across = direction === 'across';
        const w = across ? (z.w - 2 * G * (items.length - 1)) / items.length : z.w;
        const plan = ({ label: small, value: big, gap }) => {
          const tall = (text, size, bold) => text ? wrapLines(text, w, size, { bold, keepLastWords: bold }) * lineHeight(size) : 0;
          const rows = items.map(({ label, value, detail }) => ({ label: tall(label, small, true), value: tall(value, big, true), detail: tall(detail, small, false) }));
          const heights = rows.map(r => r.label + r.value + r.detail + 0.03 * ([r.label, r.value, r.detail].filter(Boolean).length - 1));
          return { small, big, gap, rows, heights, orphan: items.some(({ label, value, detail }) => [[label, small, true], [value, big, true], [detail, small, false]].some(([text, size, bold]) => text && leavesOrphan(text, w, size, { bold }))),
            total: across ? Math.max(...heights) : heights.reduce((a, b) => a + b, 0) + gap * (items.length - 1) };
        };
        const sizes = [{ label: SIZE.body, value: SIZE.lead, gap: 0.36 }, { label: SIZE.label, value: SIZE.heading, gap: 0.26 }];
        const q = sizes.map(plan).find((p, i) => p.total <= z.h + 0.01 && (i || !p.orphan));
        if (!q) throw new Error(`the facts need ${plan(sizes[1]).total.toFixed(2)} in of height but have ${z.h.toFixed(2)} in. Say one of them aloud, or give them more room.`);
        if (measure) return q.total;
        let y = z.y;
        items.forEach(({ label, value, detail, accent }, i) => {
          const x = across ? z.x + i * (w + 2 * G) : z.x, r = q.rows[i];
          let at = across ? z.y : y;
          if (label) { put(s, label, { x, y: at, w, h: r.label }, 'label', { size: q.small }); at += r.label + 0.03; }
          if (value) { put(s, value, { x, y: at, w, h: r.value }, 'heading', { size: q.big, ...(accent && { color: COLOR.accent }) }); at += r.value + 0.03; }
          if (detail) put(s, detail, { x, y: at, w, h: r.detail }, 'detail', { size: q.small });
          y += q.heights[i] + q.gap;
        });
        return { x: z.x, y: z.y, w: z.w, h: q.total };
      },

      // Steps in a row joined by arrows: [{ heading, lines: ['one fact', ...], accent }]
      steps(items, zone) {
        if (!Array.isArray(items) || items.length < 2) throw new Error('steps needs at least two steps');
        const z = inZone(zone), gap = 2 * G, w = (z.w - gap * (items.length - 1)) / items.length;
        const plan = ({ head, text }) => {
          const headH = Math.max(...items.map(({ heading }) => wrapLines(heading, w, head, { bold: true, keepLastWords: true }))) * lineHeight(head);
          const bodyH = Math.max(...items.map(({ lines = [] }) => lines.length ? wrapLines(lines.join('\n'), w, text) * lineHeight(text) : 0));
          return { head, text, headH, bodyH, used: headH + 0.1 + bodyH, orphan: items.some(({ lines = [] }) => lines.some(line => leavesOrphan(line, w, text))) };
        };
        const sizes = [{ head: SIZE.lead, text: SIZE.lead }, { head: SIZE.heading, text: SIZE.body }];
        const q = sizes.map(plan).find((p, i) => p.used <= z.h + 0.01 && (i || !p.orphan));
        if (!q) throw new Error(`the steps need ${plan(sizes[1]).used.toFixed(2)} in of height but have ${z.h.toFixed(2)} in. Shorten them or split the slide.`);
        items.forEach(({ heading, lines = [], accent }, i) => {
          const x = z.x + i * (w + gap);
          put(s, heading, { x, y: z.y, w, h: q.headH }, 'heading', { size: q.head, ...(accent && { color: COLOR.accent }) });
          if (i) addShape(pres.shapes.LINE, { x: x - gap + 0.02, y: z.y + lineHeight(q.head) / 2, w: gap - 0.12, h: 0, line: { color: COLOR.grey, width: 1.25, endArrowType: 'triangle' } });
          if (lines.length) put(s, lines.join('\n'), { x, y: z.y + q.headH + 0.1, w, h: q.bodyH }, 'body', { size: q.text });
        });
        return { ...z, h: q.used };
      },

      // The opening image. trim (when requested) cuts near-white borders, keeps a 0.05 in margin, then scales the picture to the zone's width or height, whichever binds.
      overview({ path: file, alt, trim = false, zone, textPt, sourceText, align, smallTextReason, ...o }) {
        rejectRemovedOptions(o);
        const z = inZone(zone);
        const pic = trim ? trimPicture(file, 0.05) : (({ w, h, dpi }) => ({ file, w, h, dpi, trimmed: false }))(imageInfo(file));
        const y = header(z, o);
        const availH = z.y + z.h - y, nat = { w: pic.w / pic.dpi, h: pic.h / pic.dpi };
        const scale = Math.min(z.w / nat.w, availH / nat.h), w = nat.w * scale, h = nat.h * scale;
        const effectivePt = readable(file, textPt, scale, smallTextReason, 'Generate it again with larger or fewer labels.', y - z.y);
        picture(s, pic.file, { x: alignedX(z, w, align), y, w, h }, { alt: alt || 'Study overview', kind: 'overview', textPt, sourceText, smallTextReason });
        return { x: z.x, y: z.y, w: z.w, h: (y - z.y) + h, scale, trimmed: pic.trimmed, effectivePt };
      },

      // A figure or table picture, centred in its zone. An original exhibit grows to fill the zone until its text reaches body
      // size; a picture drawn for the deck stays at 1.00 scale unless scaleUp is set. The build stops when the text would be too small.
      //   marks:    [{ x, y, w, h, label, side }]  fractions of the picture: an outline, a short label and a leader line
      //   callouts: [{ x, y, text, side }]         one point on the picture: a dot, a leader line and a short label
      //   tone:     'accent' or 'ink' for the marks; by default ink on a picture that already uses blue
      figure({ path: file, zone, marks, callouts, alt, mock, textPt, scaleUp, exhibit = {}, sourceText, align, tone, smallTextReason, ...o }) {
        const z = inZone(zone), info = imageInfo(file);
        const y = header(z, o, mock);
        const maxW = z.w, maxH = z.y + z.h - y;
        if (!(maxW > 0.2 && maxH > 0.1)) throw new Error(`the zone leaves ${maxW.toFixed(2)} x ${maxH.toFixed(2)} in for the picture`);
        const original = exhibit.original ?? (!!exhibit.source || (plan.kind === 'journal' && !mock));
        if (original && !textPt) throw new Error(`${path.basename(file)}: give textPt, the size of the exhibit's smallest ordinary text at the picture's own size. deck.sh crop measures it.`);
        const natW = info.w / info.dpi, natH = info.h / info.dpi, fitScale = Math.min(maxW / natW, maxH / natH);
        const scale = scaleUp ? fitScale : Math.min(fitScale, original ? Math.max(1, SIZE.body / textPt) : 1);
        const pw = natW * scale, ph = natH * scale;
        const effectivePt = readable(file, textPt, scale, smallTextReason,
          'Give it the full width, stack it with the other exhibit (deck.layouts.exhibits), crop to the rows you will talk about, or draw it at kit.figureSize(zone).', y - z.y);
        const px = alignedX(z, pw, align), py = y;
        picture(s, file, { x: px, y: py, w: pw, h: ph },
          { ...exhibit, original, alt: alt || 'Figure', textPt, sourceText, smallTextReason });
        if (mock) slideRecord.mock = true;
        const markTone = marks?.length || callouts?.length ? tone ?? (blueShare(file) > 0.12 ? 'ink' : 'accent') : 'accent';
        if (!['accent', 'ink'].includes(markTone)) throw new Error('tone is accent or ink');
        const markColor = COLOR[markTone];
        const bounds = { x: z.x, y, w: z.w, h: z.y + z.h - y };
        for (const m of marks || []) {
          const bx = px + m.x * pw, by = py + m.y * ph, bw = m.w * pw, bh = m.h * ph;
          addShape(pres.shapes.RECTANGLE, { x: bx, y: by, w: bw, h: bh, fill: { type: 'none' }, line: { color: markColor, width: markTone === 'ink' ? 2.25 : 1.75 } });
          if (m.label) {
            const side = m.side || 'top', at = { top: [bx + bw / 2, by], bottom: [bx + bw / 2, by + bh], left: [bx, by + bh / 2], right: [bx + bw, by + bh / 2] }[side];
            if (!at) throw new Error(`mark side "${side}" is not top, bottom, left or right`);
            leaderLabel(at[0], at[1], side, m.label, bounds, undefined, m.reason, markColor);
          }
        }
        for (const c of callouts || []) {
          const cx = px + c.x * pw, cy = py + c.y * ph;
          addShape(pres.shapes.OVAL, { x: cx - 0.06, y: cy - 0.06, w: 0.12, h: 0.12, fill: { color: markColor }, line: { color: COLOR.white, width: 0.75 } });
          leaderLabel(cx, cy, c.side || 'right', c.text, bounds, 0.3, c.reason, markColor);
        }
        return { x: px, y: z.y, w: pw, h: (y - z.y) + ph, scale, effectivePt, picture: { x: px, y: py, w: pw, h: ph } };
      },

      // A native table made for the deck. Rows are arrays of cells (a string or { text, bold }); { group: 'Label' } is a full-width group heading.
      // markRows / markCells / cellNotes use zero-based indexes into rows (group rows count, the header does not).
      table({ stretch = false, columns, rows, markRows, emphasisRow, markCells, cellNotes, zone, mock, emptyMark, groups, ruleAbove, supplementary, ...o }) {
        if (!Array.isArray(columns) || !columns.length) throw new Error('columns must be a non-empty array of { header, width, align }');
        if (!Array.isArray(rows)) throw new Error('rows must be an array of arrays, one cell per column');
        const isGroup = r => r && !Array.isArray(r) && typeof r === 'object' && r.group !== undefined;
        rows.forEach((r, i) => { if (!isGroup(r) && (!Array.isArray(r) || r.length !== columns.length)) throw new Error(`row ${i} has ${Array.isArray(r) ? r.length : 'no'} cells but there are ${columns.length} columns`); });
        columns.forEach((c, i) => { if (c.width !== undefined && !(c.width > 0)) throw new Error(`column ${i} width must be a positive weight`); });
        const marked = new Set([].concat(markRows || [], emphasisRow === undefined || emphasisRow === null ? [] : [emphasisRow]));
        for (const ri of marked) if (!(Number.isInteger(ri) && ri >= 0 && ri < rows.length) || isGroup(rows[ri])) throw new Error(`markRows: ${ri} is not a data row index (0 to ${rows.length - 1}, zero-based, header excluded)`);
        const cellOk = (c, w) => { if (!(c && Number.isInteger(c.row) && Number.isInteger(c.col) && c.row >= 0 && c.row < rows.length && c.col >= 0 && c.col < columns.length) || isGroup(rows[c.row])) throw new Error(`${w}: ${JSON.stringify(c)} is not a { row, col } of a data cell`); };
        (markCells || []).forEach(c => cellOk(c, 'markCells')); (cellNotes || []).forEach(c => { cellOk(c, 'cellNotes'); if (!c.text) throw new Error('cellNotes: every note needs text'); });
        const z0 = inZone(zone);
        const y0 = header(z0, o, mock);
        const cellText = cell => {
          if (cell?.expected) return `${cell.text} ${labels.expected}`;
          const value = cell && typeof cell === 'object' ? cell.text : cell;
          if (value === undefined || value === null || value === '') return mock && emptyMark ? String(emptyMark) : '';
          return String(value);
        };
        // room for the notes just outside the table edge nearest each noted cell
        const wSum = columns.map(c => c.width || 1).reduce((a, b) => a + b, 0);
        const sideOf = nt => {
          if (nt.side) return nt.side;
          let cx = 0; for (let i = 0; i < nt.col; i++) cx += (columns[i].width || 1); cx = (cx + (columns[nt.col].width || 1) / 2) / wSum;
          return cx < 0.5 ? 'left' : 'right';   // the nearer side edge; give side: 'top' or 'bottom' to use another edge
        };
        const notes = (cellNotes || []).map(nt => Object.assign({}, nt, { side: sideOf(nt) }));
        const reserve = { left: 0, right: 0, top: 0, bottom: 0 };
        for (const nt of notes) {
          if (nt.side === 'left' || nt.side === 'right') reserve[nt.side] = Math.max(reserve[nt.side], Math.min(textWidth(nt.text, SIZE.small, { bold: true }) + 0.16, 2.6) + 0.34);
          else reserve[nt.side] = 0.5;
        }
        const z = { x: z0.x + reserve.left, y: y0 + reserve.top, w: z0.w - reserve.left - reserve.right, h: z0.y + z0.h - y0 - reserve.top - reserve.bottom };
        // Without author widths a table is as wide as its content, so a value stays near its label. stretch: true fills the zone.
        const zoneW = z.w;
        const setWidths = p => {
          const natural = !columns.some(c => c.width) && columns.map((c, i) => Math.max(...[{ text: String(c.header), bold: true }, ...rows.filter(r => !isGroup(r)).map(r => ({ text: cellText(r[i]), bold: !!r[i]?.bold }))]
            .flatMap(({ text, bold }) => text.split('\n').map(line => textWidth(line, p, { bold })))) / SAFETY + 0.55);
          const wide = Math.max(0, ...rows.filter(isGroup).map(r => textWidth(String(r.group), p, { bold: true }) / SAFETY + 0.2));
          const content = natural && natural.reduce((a, b) => a + b, 0);
          if (natural && wide > content) natural[natural.length - 1] += Math.min(wide, zoneW) - content;
          const total = natural && natural.reduce((a, b) => a + b, 0);
          const weights = natural && (stretch || total <= zoneW) ? natural : columns.map(c => c.width || 1), sum = weights.reduce((a, b) => a + b, 0);
          z.w = natural && total <= zoneW && !stretch ? total : zoneW;
          return weights.map(v => v / sum * z.w);
        };
        let colW = setWidths(SIZE.body);
        colW.forEach((w, i) => { if (w < 0.5) throw new Error(`column ${i} ("${columns[i].header}") gets ${w.toFixed(2)} in of the ${z.w.toFixed(2)} in zone; give it a larger width weight or the table a wider zone`); });
        const padH = 0.1, padV = 0.06;
        const expected = [];
        for (const row of rows) if (!isGroup(row)) for (const cell of row) if (cell?.expected) {
          if (!cell.source || cell.text === undefined || cell.text === null || cell.text === '') {
            throw new Error('An expected value needs both a value and its source');
          }
          expected.push({ value: String(cell.text), source: cell.source });
        }
        // the largest text size (20, 16 or 14 pt) at which the table fits its zone
        const headerCells = p => columns.map((c, i) => ({
          text: prepareText(String(c.header), colW[i] - 2 * padH, p, { bold: true, keepLastWords: true }), bold: true,
        }));
        const heightAt = p => {
          let h = rowHeight(headerCells(p), colW, padH, padV, p);
          if (groups) h += Math.max(...groups.map((g, gi) => lineHeight(p) * wrapLines(String(g.label || ''), colW[gi] - 2 * padH, p, { bold: true }) + 2 * padV));
          for (const row of rows) {
            if (isGroup(row)) h += lineHeight(p) * wrapLines(String(row.group), z.w - 2 * padH, p, { bold: true }) + 2 * padV + 0.12;
            else h += rowHeight(row.map(c => ({ text: cellText(c), bold: !!(c && c.bold) })), colW, padH, padV, p) + 0.0;
          }
          return h;
        };
        const pt = [SIZE.lead, SIZE.body, SIZE.label].find((p, i, all) => {
          colW = setWidths(p);
          const orphan = () => rows.some(row => !isGroup(row) && row.some((c, k) => leavesOrphan(cellText(c), colW[k] - 2 * padH, p, { bold: !!c?.bold })));
          return (heightAt(p) <= z.h * (p === SIZE.lead ? 0.85 : 0.97) && !(p === SIZE.lead && orphan())) || i === all.length - 1;
        });
        const ink = mock ? COLOR.grey : COLOR.ink;
        const none = { type: 'none' };
        const hair = { type: mock ? 'dash' : 'solid', pt: 0.75, color: COLOR.rule };
        const rowH = [], cellRows = [], rowTop = [];   // rowTop[i]: y offset of body row i from the top of the table
        cellRows.push(headerCells(pt).map(({ text }, i) => ({ text, options: { bold: true, color: columns[i].accent ? COLOR.accent : ink, fontSize: pt, fontFace: font, align: columns[i].align || 'left', valign: 'middle',
          fill: { color: COLOR.white }, border: [none, none, { type: 'solid', pt: 1.25, color: mock ? COLOR.ghost : COLOR.ink }, none], margin: [padV, padH, padV, i ? padH : 0] } })));
        rowH.push(rowHeight(headerCells(pt), colW, padH, padV, pt));
        let acc = rowH[0];
        rows.forEach((row, ri) => {
          rowTop[ri] = acc;
          if (isGroup(row)) {
            const h = lineHeight(pt) * wrapLines(String(row.group), z.w - 2 * padH, pt, { bold: true }) + 2 * padV + 0.12;
            const cell = { text: String(row.group), options: { bold: true, color: ink, fontSize: pt, fontFace: font, align: 'left', valign: 'bottom', colspan: columns.length, fill: { color: COLOR.white },
              border: [none, none, { type: 'solid', pt: 0.75, color: COLOR.ghost }, none], margin: [padV + 0.1, padH, padV, 0] } };
            cellRows.push([cell]); rowH.push(h); acc += h; return;
          }
          const mk = marked.has(ri);
          const cells = row.map((c, i) => {
            const mc = (markCells || []).some(m => m.row === ri && m.col === i);
            const bold = mk || mc || !!(c && typeof c === 'object' && c.bold === true), exp = !!(c && c.expected);
            return { text: prepareText(cellText(c), colW[i] - 2 * padH, pt, { bold }), options: { bold, italic: exp, color: exp ? COLOR.grey : ink, fontSize: pt, fontFace: font, align: columns[i].align || 'left', valign: 'middle',
              fill: { color: mk ? COLOR.tint : COLOR.white }, border: [none, none, hair, none], margin: [padV, padH, padV, i ? padH : 0] } };
          });
          cellRows.push(cells);
          const h = rowHeight(row.map((c, i) => ({ text: cellText(c), bold: cells[i].options.bold })), colW, padH, padV, pt);
          rowH.push(h); acc += h;
        });
        for (const ri of ruleAbove || []) {   // a stronger rule above those body rows
          if (!Number.isInteger(ri) || ri < 0 || ri >= rows.length) throw new Error(`ruleAbove ${ri} is not a row index (0 to ${rows.length - 1})`);
          const strong = { type: 'solid', pt: 1, color: mock ? COLOR.ghost : COLOR.ink };
          cellRows[ri + 1].forEach(c => { c.options.border = [strong, none, c.options.border[2], none]; });
          cellRows[ri].forEach(c => { c.options.border = [c.options.border[0], none, strong, none]; });
        }
        // spare height goes to the data rows as padding (at most 0.2 in each), so a short table does not huddle at the top
        {
          const spare = z.h - rowH.reduce((a, b) => a + b, 0) - (groups ? 0.6 : 0);
          const dataIdx = []; rows.forEach((r, i) => { if (!isGroup(r)) dataIdx.push(i + 1); });
          const add = Math.max(0, Math.min(0.2, spare / Math.max(rows.length + 1, 1) * 0.9));
          if (add > 0.01) {
            rowH[0] += add; acc = rowH[0];
            rows.forEach((r, ri) => { rowTop[ri] = acc; rowH[ri + 1] += add; acc += rowH[ri + 1]; });
          }
        }
        let headerH = 0;
        if (groups) {   // a spanning header row above the column headers
          const used = groups.reduce((a, g) => a + (g.span || 1), 0);
          if (used > columns.length) throw new Error(`groups span ${used} columns but the table has ${columns.length}`);
          const gr = []; let col = 0, gh = 0;
          for (const g of groups) {
            const sp = g.span || 1, gw = colW.slice(col, col + sp).reduce((a, b) => a + b, 0) - 2 * padH;
            gh = Math.max(gh, lineHeight(pt) * wrapLines(String(g.label || ''), gw, pt, { bold: true }) + 2 * padV);
            gr.push({ text: String(g.label || ''), options: { bold: true, color: ink, fontSize: pt, fontFace: font, align: 'center', valign: 'middle', colspan: sp,
              border: [none, none, g.label ? { type: 'solid', pt: 0.75, color: COLOR.ghost } : none, none], margin: [padV, padH, padV, padH] } });
            col += sp;
          }
          for (; col < columns.length; col++) gr.push({ text: '', options: { fontSize: pt, fontFace: font, border: [none, none, none, none], margin: [padV, padH, padV, padH] } });
          cellRows.unshift(gr); rowH.unshift(gh); headerH = gh;
        }
        const total = rowH.reduce((a, b) => a + b, 0);
        if (total > z.h + 0.01) throw new Error(`table needs ${total.toFixed(2)} in of height but the zone has ${z.h.toFixed(2)} in (${rows.length} rows). Use a larger zone or reduce the deck-only table.`);
        const tableName = uniqueName('Table');
        const tableText = cellRows.flatMap((row, ri) => {
          let col = 0;
          return row.map(cell => {
            const item = { row: ri, col, text: cell.text };
            col += cell.options.colspan || 1;
            return item;
          });
        }).filter(cell => cell.text.trim());
        slideRecord.visuals.push({ shape: tableName, kind: 'table', box: { ...z, h: total }, supplementary: !!supplementary, expected,
          name: contexts.get(s)?.parent || tableName, text: tableText.map(cell => ({ ...cell, role: 'cell', parent: tableName, reason: 'Data or label in the native visual' })) });
        if (mock) slideRecord.mock = true;
        for (const row of cellRows) for (const c of row) if (typeof c.text === 'string' && hasCjk(c.text)) { const base = Object.assign({}, c.options); c.text = splitCjk([{ text: c.text, options: {} }]); c.options = base; }
        s.addTable(cellRows, { x: z.x, y: z.y, w: z.w, colW, rowH, fontFace: font, fontSize: pt, objectName: tableName });
        // marks drawn on the table
        const cellRect = (r, c) => ({ x: z.x + colW.slice(0, c).reduce((a, b) => a + b, 0), y: z.y + headerH + rowTop[r], w: colW[c], h: rowH[headerH ? r + 2 : r + 1] });
        const outline = r => addShape(pres.shapes.RECTANGLE, { x: r.x + 0.02, y: r.y + 0.02, w: r.w - 0.04, h: r.h - 0.04, fill: { type: 'none' }, line: { color: COLOR.accent, width: 1.5 } });
        for (const m of markCells || []) outline(cellRect(m.row, m.col));
        for (const nt of notes) {
          const r = cellRect(nt.row, nt.col); outline(r);
          const at = { left: [z.x, r.y + r.h / 2], right: [z.x + z.w, r.y + r.h / 2], top: [r.x + r.w / 2, z.y], bottom: [r.x + r.w / 2, z.y + total] }[nt.side];
          if (!at) throw new Error(`cellNotes side "${nt.side}" is not top, bottom, left or right`);
          // the leader starts at the cell outline and runs out through the table edge
          const from = { left: [r.x, at[1]], right: [r.x + r.w, at[1]], top: [at[0], r.y], bottom: [at[0], r.y + r.h] }[nt.side];
          addShape(pres.shapes.LINE, { x: Math.min(from[0], at[0]), y: Math.min(from[1], at[1]), w: Math.abs(at[0] - from[0]), h: Math.abs(at[1] - from[1]), line: { color: COLOR.accent, width: 1 } });
          leaderLabel(at[0], at[1], nt.side, nt.text, { x: z0.x, y: z0.y, w: z0.w, h: z0.h }, 0.18, nt.reason);
        }
        return { x: z0.x, y: z0.y, w: z0.w, h: (y0 - z0.y) + reserve.top + total + reserve.bottom };
      },

      chart({ type = 'bar', categories, series, zone, alt, mock = false, markers = false, labels: dataLabels = false, ...o }) {
        if (!Array.isArray(categories) || !categories.length) throw new Error('categories must be a non-empty array');
        if (!Array.isArray(series) || !series.length) throw new Error('series must be a non-empty array of { name, values, color }');
        series.forEach((se, i) => { if (!se || !Array.isArray(se.values) || se.values.length !== categories.length || se.values.some(v => typeof v !== 'number' || !Number.isFinite(v))) throw new Error(`series ${i} (${se && se.name}) needs ${categories.length} finite numbers, one per category`); });
        const z = inZone(zone), y = header(z, o, mock);
        const kindMap = { bar: pres.charts.BAR, column: pres.charts.BAR, line: pres.charts.LINE, area: pres.charts.AREA, pie: pres.charts.PIE, doughnut: pres.charts.DOUGHNUT };
        if (!kindMap[type]) throw new Error(`${name}: chart type "${type}" is not one of ${Object.keys(kindMap).join(', ')}`);
        const data = series.map(se => ({ name: se.name, labels: categories, values: se.values }));
        const PAL = ['0072B2', 'B04A00', '555D66', '8A94A0', '20242A'];   // paper-figure colours: not the slide accent
        const palette = series.map((se, i) => se.color || PAL[i % PAL.length]);
        const pie = type === 'pie' || type === 'doughnut';
        if (pie && series.length > 1) throw new Error(`a ${type} chart shows one series; got ${series.length} (${series.map(se => se.name).join(', ')}). Use a bar chart for several series or pass one.`);
        const chartName = uniqueName('Chart');
        const o2 = { objectName: chartName, x: z.x, y, w: z.w, h: z.y + z.h - y, chartColors: pie ? categories.map((_, i) => PAL[i % PAL.length]) : palette,
          catAxisLabelFontFace: font, valAxisLabelFontFace: font, catAxisLabelFontSize: SIZE.small, valAxisLabelFontSize: SIZE.small,
          catAxisLabelColor: COLOR.grey, valAxisLabelColor: COLOR.grey, valGridLine: { color: COLOR.rule, size: 0.5 }, catGridLine: { style: 'none' },
          showLegend: series.length > 1 || pie, legendPos: 'b', legendFontFace: font, legendFontSize: SIZE.small, legendColor: COLOR.ink,
          dataLabelFontFace: font, dataLabelFontSize: SIZE.small, dataLabelColor: COLOR.ink, altText: alt || 'Chart' };
        if (type === 'bar' || type === 'column') Object.assign(o2, { barDir: 'col', barGapWidthPct: 60 });
        if (type === 'line') Object.assign(o2, { lineSize: 2, lineDataSymbol: markers ? 'circle' : 'none', lineDataSymbolSize: 7 });
        if (dataLabels) Object.assign(o2, { showValue: true, dataLabelPosition: type === 'line' ? 't' : (type === 'bar' || type === 'column' ? 'outEnd' : 'bestFit'), dataLabelFormatCode: '#,##0.##' });
        s.addChart(kindMap[type], data, o2);
        const text = [...categories.map(String), ...(o2.showLegend && !pie ? series.map(se => String(se.name)) : [])];
        slideRecord.visuals.push({ shape: chartName, name: contexts.get(s)?.parent || chartName, kind: 'chart',
          box: { x: o2.x, y: o2.y, w: o2.w, h: o2.h },
          valuesSha256: digest(Buffer.concat(series.map(se => {
            const values = Buffer.alloc(8 * (se.values.length + 1));
            values.writeBigUInt64BE(BigInt(se.values.length));
            se.values.forEach((value, index) => values.writeDoubleBE(value || 0, 8 * (index + 1)));
            return values;
          }))),
          text: text.map(value => ({ text: value, role: 'chart-label', parent: chartName, reason: 'Label in the native visual' })) });
        if (mock) slideRecord.mock = true;
        return { x: z.x, y: z.y, w: z.w, h: z.h };
      },
    };
    for (const k of Object.keys(REMOVED)) sl[k] = () => { throw new Error(`${name}: s.${k}() is not part of the kit: ${REMOVED[k]}.`); };

    function drawingContext(draw, canvas = false) {
      return (...args) => {
        const prior = contexts.get(s);
        contexts.set(s, { parent: prior?.parent, drawing: true });
        try {
          const result = draw(...args);
          if (!canvas) return result;
          // Canvas methods draw later. Bind them to the visual they were created in.
          for (const key of Object.keys(result)) if (typeof result[key] === 'function') {
            const method = result[key];
            result[key] = (...a) => {
              const later = contexts.get(s);
              contexts.set(s, { parent: prior?.parent, drawing: true });
              try { return method(...a); }
              finally { contexts.set(s, later); }
            };
          }
          return result;
        } finally { contexts.set(s, prior); }
      };
    }

    // drawing primitives, the study design diagram and the empty exhibits
    const draw = installDrawing({ pres, s, name, n, font, lang, put, splitCjk, fit, header, patches, uniqueName, inZone,
      COLOR, SIZE, ZONE, G, CW, L, labels, textWidth, wrapLines, lineHeight, collect, record, SCALE, inScale, inPalette });
    drawings.set(s, () => draw.looseBoxes().map(m => `${name}: ${m}`));
    sl.canvas = drawingContext(draw.canvas, true);
    sl.designDiagram = drawingContext(o => {
      rejectRemovedOptions(o);
      return parts.enabled('cohortTemplates') ? draw.designDiagram(o) : null;
    });
    sl.mockFigure = drawingContext(o => {
      rejectRemovedOptions(o);
      const result = draw.mockFigure(o);
      slideRecord.mock = true;
      return result;
    });

    // every component names the slide and the call in its errors, and claims its rectangle: two components may not overlap
    const placed = [];
    const claim = (rect, what) => {
      if (rect && rect.h > 0.02 && rect.w > 0.02) {
        for (const q of placed) {
          const ox = Math.min(rect.x + rect.w, q.rect.x + q.rect.w) - Math.max(rect.x, q.rect.x), oy = Math.min(rect.y + rect.h, q.rect.y + q.rect.h) - Math.max(rect.y, q.rect.y);
          if (ox > 0.03 && oy > 0.03) throw new Error(`${what} overlaps the ${q.what} already placed (${ox.toFixed(2)} x ${oy.toFixed(2)} in). Give each component its own zone (s.split, s.splitV).`);
        }
        placed.push({ rect, what });
      }
      return rect;
    };
    for (const k of ['text', 'textColumns', 'facts', 'steps', 'overview', 'figure', 'table', 'chart', 'canvas', 'designDiagram', 'mockFigure']) {
      const fn = sl[k];
      sl[k] = (...args) => {
        const t0 = slideRecord.text.length, v0 = slideRecord.visuals.length, e0 = slideRecord.exhibits.length;
        const groups0 = Object.keys(slideRecord.groups), mock0 = slideRecord.mock, mLabel0 = slideRecord.mockLabels.length;
        const status0 = { ...slideRecord.statusZones };
        const o0 = s._slideObjects.length, c0 = s._relsChart.length, m0 = s._relsMedia.length, r0 = s._rels.length, n0 = placed.length, p0 = patches.length;
        try {
          const r = fn(...args);
          // A canvas is a coordinate space. Shared comparison labels may use it
          // without reserving space already used by either half.
          if (k !== 'canvas' && typeof r === 'object') claim(r, `s.${k}()`);
          if (r && ['canvas', 'designDiagram', 'mockFigure'].includes(k)) {
            slideRecord.visuals.push({ name: contexts.get(s)?.parent || k, kind: k, box: { x: r.x, y: r.y, w: r.w, h: r.h } });
          }
          return r;
        }
        catch (e) {
          // a placement that throws leaves nothing on the slide
          slideRecord.text.length = t0; slideRecord.visuals.length = v0; slideRecord.exhibits.length = e0;
          for (const key of Object.keys(slideRecord.groups)) if (!groups0.includes(key)) delete slideRecord.groups[key];
          slideRecord.mock = mock0;
          slideRecord.mockLabels.length = mLabel0;
          slideRecord.statusZones = status0;
          s._slideObjects.length = o0; s._relsChart.length = c0; s._relsMedia.length = m0; s._rels.length = r0; placed.length = n0; patches.length = p0;
          if (!e.kitNamed) { e.message = e.message.startsWith(name) ? e.message : `${name}, s.${k}(): ${e.message}`; e.kitNamed = true; } if (collect) return record(e); throw e; }
      };
    }
    return sl;
  }

  function rowHeight(cells, colW, padH, padV, pt = SIZE.body) {
    let m = 1;
    cells.forEach((c, i) => { m = Math.max(m, wrapLines(c.text, colW[i] - 2 * padH, pt, { bold: c.bold })); });
    return m * lineHeight(pt) + 2 * padV + 0.04;
  }

  return api;
}

// pptxgenjs copies a placeholder's position and look onto each slide and adds the empty placeholders of the layout. Removing both
// leaves the slide layout in charge: a change made there reaches every slide.
function nameHolder(shape) {
  const name = /type="title"/.test(shape) ? HOLDER_NAMES.headline : /idx="100"/.test(shape) ? HOLDER_NAMES.section : HOLDER_NAMES.source;
  return shape.replace(/(<p:cNvPr id="\d+" name=")[^"]*"/, `$1${name}"`).replace(/\s*hasCustomPrompt="1"/, '');
}
// The layouts' own placeholders: zero insets, so text starts on the margin line, and the source line sits at its lower edge.
function finishLayout(xml) {
  return xml.replace(/<p:sp>[\s\S]*?<\/p:sp>/g, shape => {
    if (!/<p:ph\s/.test(shape) || /type="sldNum"/.test(shape)) return shape;
    const named = nameHolder(shape).replace(/(<p:ph\b[^>]*?)\s*\/>/, '$1 hasCustomPrompt="1"/>');
    const anchor = named.includes(`name="${HOLDER_NAMES.source}"`) ? 'b' : 't';
    return named.replace(/<a:bodyPr[^>]*>/, `<a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="${anchor}" rtlCol="0">`);
  });
}
function inheritFromLayout(xml, font) {
  // a paragraph has its properties once, at its start; pptxgenjs repeats them before later runs
  const single = xml.replace(/<a:p>([\s\S]*?)<\/a:p>/g, (paragraph, inner) => {
    const property = /<a:pPr\b(?:[^>]*\/>|[^>]*[^\/]>[\s\S]*?<\/a:pPr>|>[\s\S]*?<\/a:pPr>)/g;
    let first = true;
    return `<a:p>${inner.replace(property, (match, at) => { const keep = first && at === 0; first = false; return keep ? match : ''; })}</a:p>`;
  });
  return single.replace(/<p:sp>[\s\S]*?<\/p:sp>/g, shape => {
    if (!/<p:ph\s/.test(shape) || /type="sldNum"/.test(shape)) return shape;
    if (!/<a:t>[^<]+<\/a:t>/.test(shape)) return '';
    return nameHolder(shape).replace(/<p:spPr>[\s\S]*?<\/p:spPr>/, '<p:spPr/>')
      .replace(/<a:bodyPr[\s\S]*?(?:\/>|<\/a:bodyPr>)/, '<a:bodyPr/>')
      .replace(/<a:pPr[^>]*?(?:\/>|>[\s\S]*?<\/a:pPr>)/g, '')
      .replace(/<a:rPr([^>]*)>([\s\S]*?)<\/a:rPr>/g, (_, attributes, inner) => {
        const keep = [...inner.matchAll(/<a:(?:latin|ea|cs) typeface="([^"]+)"[^>]*\/>/g)].filter(m => m[1] !== font).map(m => m[0]).join('');
        return `<a:rPr${(attributes.match(/ (?:lang|altLang|dirty)="[^"]*"/g) || []).join('')}>${keep}</a:rPr>`;
      })
      .replace(/<a:endParaRPr[^>]*?(?:\/>|>[\s\S]*?<\/a:endParaRPr>)/g, '');
  });
}
// pptxgenjs cannot write pattern fills or arrow adjustments: patch the saved file's slide XML for the shapes registered by name
async function finalizeDeck(file, list, roles, font) {
  const JSZip = require('jszip');
  const zip = await JSZip.loadAsync(file);
  const slideFiles = Object.keys(zip.files).filter(f => /^ppt\/slides\/slide\d+\.xml$/.test(f));
  const left = new Set(list.map(p => p.name));
  for (const f of slideFiles) {
    const written = await zip.file(f).async('string');
    let xml = inheritFromLayout(written, font), changed = xml !== written;
    for (const p of list) {
      const at = xml.indexOf(`name="${p.name}"`);
      if (at < 0) continue;
      const end = xml.indexOf('</p:spPr>', at), seg = xml.slice(at, end);
      let out = seg;
      if (p.kind === 'hatch') out = seg.replace(/<a:solidFill><a:srgbClr val="[0-9A-Fa-f]{6}"\/><\/a:solidFill>/, `<a:pattFill prst="wdDnDiag"><a:fgClr><a:srgbClr val="${p.color}"/></a:fgClr><a:bgClr><a:srgbClr val="FFFFFF"/></a:bgClr></a:pattFill>`);
      else if (p.kind === 'adj') out = seg.replace(/<a:avLst\s*\/>|<a:avLst><\/a:avLst>/, `<a:avLst>${Object.entries(p.adj).map(([k, v]) => `<a:gd name="${k}" fmla="val ${v}"/>`).join('')}</a:avLst>`);
      if (out === seg) throw new Error(`could not patch shape ${p.name} (${p.kind})`);
      xml = xml.slice(0, at) + out + xml.slice(end); changed = true; left.delete(p.name);
    }
    if (changed) zip.file(f, xml);
  }
  if (left.size) throw new Error(`patched shapes not found in the saved file: ${[...left].join(', ')}`);
  for (const f of Object.keys(zip.files).filter(f => /^ppt\/slideLayouts\/slideLayout\d+\.xml$/.test(f))) {
    zip.file(f, finishLayout(await zip.file(f).async('string')));
  }
  // the house colours in PowerPoint's own colour menu
  const theme = zip.file('ppt/theme/theme1.xml');
  const slot = { dk2: COLOR.ink, lt2: COLOR.soft, accent1: COLOR.accent, accent2: COLOR.tag, accent3: COLOR.grey, accent4: COLOR.ghost, accent5: COLOR.rule, accent6: COLOR.tint };
  let colours = await theme.async('string');
  for (const [key, value] of Object.entries(slot)) {
    const before = colours;
    colours = colours.replace(new RegExp(`<a:${key}><a:srgbClr val="[0-9A-Fa-f]{6}"/></a:${key}>`), `<a:${key}><a:srgbClr val="${value}"/></a:${key}>`);
    if (colours === before && !before.includes(value)) throw new Error(`could not set the theme colour ${key}`);
  }
  zip.file('ppt/theme/theme1.xml', colours);
  const escaped = roles.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
  zip.file(ROLES_PART, `<?xml version="1.0" encoding="UTF-8"?><researchDeckRoles>${escaped}</researchDeckRoles>`);
  const rels = await zip.file('_rels/.rels').async('string');
  const rel = `<Relationship Id="rIdResearchDeckRoles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/customXml" Target="${ROLES_PART}"/>`;
  zip.file('_rels/.rels', rels.replace('</Relationships>', `${rel}</Relationships>`));
  return zip.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' });
}

module.exports = {
  newDeck, sectionLabels, csv, csvRows, fmtN,
  COLOR, SIZE, SCALE, ROLES, STYLE, ZONE, W, H, L, R, CW, G, DPI, LINE,
  textWidth, wrapLines, textHeight, lineHeight, imageInfo, figureSize, hasCjk, defaultCjkFont, figureText: { labels: 11, ticks: 10.5 },
};
