// Drawing for deck_kit_next: small native canvas drawings, the study design diagram and empty exhibits.
// The kit draws editable PowerPoint shapes.
const KIND = {
  inclusion: { color: '2272B2', text: '2272B2' },   // blue
  exclusion: { color: '00B0F0', text: '0086B8' },   // cyan; text beside a thin window is a darker cyan for legibility
  covariate: { color: '2F5597', text: '2F5597' },   // dark blue
  washout: { color: '80ABC1', text: '4E7C94' },     // grey-blue
  exposure: { color: '002060', text: '002060' },    // navy
  outcome: { color: '339A73', text: '2B7A5B' },     // green
  followup: { color: '00B050', text: '002060' },    // green hatch and outline, navy text
};
// Boundary layout, grouped form (the default there): one colour per kind, no two kinds share a hue, and the lightness differs
// between kinds (navy 14, purple 38, blue 46, green 50, orange 64, grey 87 on a 0-100 scale) so the kinds also separate in greyscale.
// ink is the text colour on that fill. Band names are the labels at the left margin.
const KIND_GROUPED = {
  inclusion: { color: '2272B2', ink: 'FFFFFF', band: 'Inclusion' },        // medium blue
  exclusion: { color: 'E8893A', ink: '1F2933', band: 'Exclusion' },        // orange
  exposure:  { color: '002060', ink: 'FFFFFF', band: 'Exposure' },         // navy
  washout:   { color: 'D4D8DD', ink: '1F2933', band: 'Washout' },          // neutral grey
  covariate: { color: '6A4C9C', ink: 'FFFFFF', band: 'Covariates' },       // purple
  outcome:   { color: '2B8A64', ink: 'FFFFFF', band: 'Outcome and follow-up' },   // solid green
  followup:  { color: '00B050', ink: '002060', band: 'Outcome and follow-up' },   // green hatch and outline, navy text
};
const BAND_ORDER = ['inclusion', 'exclusion', 'exposure', 'washout', 'covariate', 'outcome', 'followup'];
const ANCHOR = 'C8C8C8';    // the anchor bar

module.exports = function install(ctx) {
  const { pres, s, name, font, lang, put, fit, header, patches, uniqueName, inZone, COLOR, SIZE, textWidth, wrapLines, lineHeight, collect, record, labels, SCALE, inScale, inPalette } = ctx;

  const addShape = (type, options) => s.addShape(type, { objectName: uniqueName('Shape'), ...options });
  const visualContent = { role: 'visual-content', optional: false };

  // ---- shared pieces ----
  const BOX = {
    plain: { fill: COLOR.white, line: COLOR.ink, lw: 1.25, dash: 'solid', ink: COLOR.ink },
    soft: { fill: COLOR.soft, line: COLOR.rule, lw: 1, dash: 'solid', ink: COLOR.ink },
    accent: { fill: COLOR.tint, line: COLOR.accent, lw: 1.5, dash: 'solid', ink: COLOR.ink },
    ghost: { fill: COLOR.white, line: COLOR.ghost, lw: 1.25, dash: 'dash', ink: COLOR.grey },
    mock: { fill: COLOR.white, line: COLOR.ghost, lw: 1.25, dash: 'solid', ink: COLOR.grey },
  };
  const style = k => { const b = BOX[k || 'plain']; if (!b) throw new Error(`box style "${k}" is not one of ${Object.keys(BOX).join(', ')}`); return b; };
  // text in a rectangle, sized to fit: the largest size of the type scale from max down to 10.5 pt; throws when even that does not fit
  function boxText(r, text, st, o = {}) {
    const bold = !!o.bold, pad = 0.07, max = inScale(o.size || 14);
    let pt = null;
    for (const p of SCALE.filter(q => q <= max).sort((a, b) => b - a)) { if (wrapLines(text, r.w - 2 * pad, p, { bold }) * lineHeight(p) <= r.h - 0.06 + 1e-6) { pt = p; break; } }
    if (pt === null && text) throw new Error(`text "${String(text).replace(/\s+/g, ' ').slice(0, 50)}" does not fit a box ${r.w.toFixed(2)} x ${r.h.toFixed(2)} in even at 10.5 pt. Shorten it or enlarge the box.`);
    put(s, text || '', r, 'body', { shape: pres.shapes.RECTANGLE, fill: { color: st.fill }, line: { color: st.line, width: st.lw, dashType: st.dash }, size: pt || max, bold, color: st.ink,
      align: o.align || 'center', valign: 'middle', margin: 5 }, { ...visualContent, reason: o.reason });
    return pt;
  }
  // A tinted box with words belongs to a drawing: a line or arrow has to reach it. Alone it is a card or a band.
  const tinted = [], segments = [];
  const reaches = (r, x, y) => x >= r.x - 0.08 && x <= r.x + r.w + 0.08 && y >= r.y - 0.08 && y <= r.y + r.h + 0.08;
  const looseBoxes = () => tinted.filter(b => !segments.some(q => reaches(b.r, q[0], q[1]) || reaches(b.r, q[2], q[3])))
    .map(b => `the tinted box "${b.text.replace(/\s+/g, ' ').slice(0, 60)}" is not joined to the drawing. Draw what it says, or set it as a plain label where it applies.`);
  function seg(x1, y1, x2, y2, o = {}) {
    segments.push([x1, y1, x2, y2]);
    const sh = { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1), line: { color: o.color || COLOR.grey, width: o.width || 1.25, dashType: o.dash || 'solid' } };
    if (o.end) sh.line.endArrowType = o.end;
    if (o.begin) sh.line.beginArrowType = o.begin;
    if (x2 < x1) sh.flipH = true;
    if (y2 < y1) sh.flipV = true;
    addShape(pres.shapes.LINE, sh);
  }
  const lineLook = k => (k === 'accent' ? { color: COLOR.accent, width: 1.75 } : k === 'dash' ? { color: COLOR.grey, dash: 'dash' } : k === 'ghost' ? { color: COLOR.ghost, dash: 'dash' } : { color: COLOR.grey });
  const guard = (label, fn) => (...a) => {
    try { return fn(...a); } catch (e) { if (!e.kitNamed) { e.message = e.message.startsWith(name) ? e.message : `${name}, ${label}: ${e.message}`; e.kitNamed = true; } if (collect) return record(e); throw e; }
  };

  // ---- canvas: small explanatory drawings; coordinates are fractions of the zone ----
  function makeCanvas(z) {
    const X = f => z.x + f * z.w, Y = f => z.y + f * z.h, inside = (x, y, w, h, what) => {
      if (x < z.x - 0.05 || y < z.y - 0.05 || x + w > z.x + z.w + 0.05 || y + h > z.y + z.h + 0.05) throw new Error(`${what} falls outside the zone (${x.toFixed(2)}, ${y.toFixed(2)}, ${w.toFixed(2)} x ${h.toFixed(2)} in)`);
    };
    // x is the aligned edge and y is the vertical centre, both relative to the zone.
    function drawLabel({ x, y, text, align = 'left', size = 12, bold = false, color, w, reason }, declaration) {
      text = String(text); inScale(size); if (color) inPalette(color);
      const lines = w ? wrapLines(text, w * z.w, size, { bold, keepLastWords: true }) : 1;
      const bw = w ? w * z.w : textWidth(text, size, { bold }) / 0.97 + 0.04;
      const bh = lines * lineHeight(size) + 0.02;
      const bx = align === 'left' ? X(x) : align === 'center' ? X(x) - bw / 2 : X(x) - bw;
      const box = { x: bx, y: Y(y) - bh / 2, w: bw, h: bh };
      inside(box.x, box.y, box.w, box.h, `label "${text.slice(0, 30)}"`);
      put(s, text, box, 'body', { size, bold, color: color || COLOR.ink, align, valign: 'middle', keepLastWords: true }, { ...declaration, reason });
      return box;
    }
    const c = {
      x: z.x, y: z.y, w: z.w, h: z.h, X, Y,
      // style: plain (outline), soft (pale grey fill), accent (tint, accent line), ghost (dashed, planned)
      box({ x, y, w, h, text = '', style: st = 'plain', size, bold = false, align, reason }) {
        const r = { x: X(x), y: Y(y), w: w * z.w, h: h * z.h }; inside(r.x, r.y, r.w, r.h, 'box');
        boxText(r, text, style(st), { size, bold, align, reason });
        if (['soft', 'accent'].includes(st) && String(text).trim()) tinted.push({ r, text: String(text) });
        return r;
      },
      line({ x1, y1, x2, y2, style: st }) { seg(X(x1), Y(y1), X(x2), Y(y2), lineLook(st)); },
      arrow({ x1, y1, x2, y2, style: st, both, label, size = 12 }) {
        if (label) {
          const mid = (y1 + y2) / 2, offset = (lineHeight(size) / 2 + 0.08) / z.h;
          const y = mid - offset >= lineHeight(size) / 2 / z.h ? mid - offset : mid + offset;
          drawLabel({ x: (x1 + x2) / 2, y, text: label, align: 'center', size }, visualContent);
        }
        seg(X(x1), Y(y1), X(x2), Y(y2), { ...lineLook(st), end: 'triangle', begin: both ? 'triangle' : undefined });
      },
      // a bracket over (dir 'up', default) or under ('down') an interval, with a centred label on the open side
      bracket({ x1, x2, y, label, dir = 'up', size = 12, reason }) {
        const a = X(x1), b = X(x2), yy = Y(y), t = dir === 'up' ? 0.1 : -0.1;
        seg(a, yy, b, yy, { color: COLOR.ink }); seg(a, yy, a, yy + t, { color: COLOR.ink }); seg(b, yy, b, yy + t, { color: COLOR.ink });
        if (label) { const lw = Math.max(textWidth(label, size, { bold: true }) + 0.14, 0.3); put(s, label, { x: (a + b) / 2 - lw / 2, y: dir === 'up' ? yy - 0.32 : yy + 0.06, w: lw, h: 0.26 }, 'body', { size, bold: true, align: 'center', valign: 'middle' }, { reason }); }
      },
      label(options) { return drawLabel(options, { checkEnclosure: true }); },
      // a time axis with an arrowhead, short ticks and tick labels below
      axis({ x1, x2, y, ticks = [], arrow = true, label, size = 12, reason }) {
        seg(X(x1), Y(y), X(x2), Y(y), { color: COLOR.ink, width: 1.5, end: arrow ? 'triangle' : undefined });
        for (const t of ticks) {
          seg(X(t.at), Y(y) - 0.06, X(t.at), Y(y) + 0.06, { color: COLOR.ink, width: 1.25 });
          if (t.label !== undefined && t.label !== '') { const lw = Math.max(textWidth(String(t.label), size) + 0.16, 0.3); put(s, String(t.label), { x: X(t.at) - lw / 2, y: Y(y) + 0.09, w: lw, h: lineHeight(size) + 0.02 }, 'body', { size, color: COLOR.grey, align: 'center' }, { reason: t.reason ?? reason }); }
        }
        if (label) { const lw = textWidth(label, size, { bold: true }) + 0.2; put(s, label, { x: X(x2) - lw, y: Y(y) + 0.09 + (ticks.some(t => t.label) ? lineHeight(size) + 0.06 : 0), w: lw, h: lineHeight(size) + 0.02 }, 'body', { size, bold: true, color: COLOR.grey, align: 'right' }, { reason }); }
      },
      // one patient's or one group's timeline on a shared axis: a label in the gutter, segments (boxes) and markers, positions as fractions of the zone width
      lane({ y, h = 0.1, label, labelW = 0.16, segments = [], markers = [], size = 14, reason }) {
        const cy = Y(y), hh = h * z.h;
        if (label) { const lh = wrapLines(label, labelW * z.w - 0.1, size, { bold: true, keepLastWords: true }); if (lh > 2) throw new Error(`lane label "${label}" needs ${lh} lines; shorten it`); put(s, label, { x: z.x, y: cy - hh / 2, w: labelW * z.w - 0.1, h: hh }, 'body', { size, bold: true, valign: 'middle', keepLastWords: true }, { ...visualContent, reason }); }
        for (const sg of segments) {
          const r = { x: X(sg.from), y: cy - hh / 2, w: (sg.to - sg.from) * z.w, h: hh }; inside(r.x, r.y, r.w, r.h, 'lane segment');
          boxText(r, sg.text || '', style(sg.style), { size: sg.size || 12, reason: sg.reason ?? reason });
        }
        for (const m of markers) {
          const d = 0.17, mx = X(m.at), shp = { circle: pres.shapes.OVAL, diamond: pres.shapes.DIAMOND, triangle: pres.shapes.TRIANGLE, square: pres.shapes.RECTANGLE }[m.shape || 'circle'];
          const col = m.style === 'accent' ? COLOR.accent : m.style === 'ghost' ? COLOR.ghost : COLOR.ink;
          if (m.shape === 'tick') seg(mx, cy - hh / 2 - 0.04, mx, cy + hh / 2 + 0.04, { color: col, width: 2 });
          else if (m.shape === 'cross') { seg(mx - d / 2, cy - d / 2, mx + d / 2, cy + d / 2, { color: col, width: 2 }); seg(mx - d / 2, cy + d / 2, mx + d / 2, cy - d / 2, { color: col, width: 2 }); }
          else { if (!shp) throw new Error(`marker shape "${m.shape}" is not circle, diamond, triangle, square, tick or cross`);
            addShape(shp, { x: mx - d / 2, y: cy - d / 2, w: d, h: d, fill: m.open ? { color: COLOR.white } : { color: col }, line: { color: col, width: 1.5 } }); }
          if (m.label) { const lw = textWidth(m.label, 12) + 0.2; const up = m.below ? false : true;
            put(s, m.label, { x: mx - lw / 2, y: up ? cy - hh / 2 - 0.3 : cy + hh / 2 + 0.04, w: lw, h: 0.26 }, 'body', { size: 12, align: 'center', valign: 'middle', color: m.style === 'accent' ? COLOR.accent : COLOR.ink }, { reason: m.reason ?? reason }); }
        }
        return { y: cy - hh / 2, h: hh };
      },
      // a 100% bar split in shares; a segment whose label does not fit inside gets it above
      bar({ x, y, w, h, segments, size = 14, reason }) {
        const tot = segments.reduce((a, b) => a + b.share, 0);
        if (!(tot > 0)) throw new Error('bar: segment shares must add to more than 0');
        let cx = X(x); const out = [];
        for (const sg of segments) {
          const r = { x: cx, y: Y(y), w: sg.share / tot * w * z.w, h: h * z.h }; inside(r.x, r.y, r.w, r.h, 'bar segment');
          let ok = true;
          try { boxText(r, sg.label || '', style(sg.style || 'soft'), { size, reason: sg.reason ?? reason }); } catch (e) { ok = false; }
          if (!ok) { boxText(r, '', style(sg.style || 'soft'), {}); const lw = Math.max(r.w, textWidth(sg.label, 12) + 0.2); put(s, sg.label, { x: r.x + r.w / 2 - lw / 2, y: r.y - 0.3, w: lw, h: 0.26 }, 'body', { size: 12, align: 'center', valign: 'middle' }); }
          out.push(r); cx += r.w;
        }
        return out;
      },
    };
    for (const k of ['box', 'line', 'arrow', 'bracket', 'label', 'axis', 'lane', 'bar']) c[k] = guard(`canvas.${k}()`, c[k]);
    return c;
  }
  const canvas = zone => makeCanvas(inZone(zone));

  // ---- the study design diagram ----

  // ---- design diagram, boundary layout (optional: designDiagram({ layout: 'boundaries', ... })) ----
  // Horizontal positions are the ordered boundary days the windows use, spaced equally and drawn as thin vertical lines (anchors as
  // grey bars). Every box starts and ends on one of these lines; text is always inside its box:
  // line 1 the window kind, line 2 the content, line 3 the range. A box that cannot hold its text at 10.5 pt makes the build fail.
  //   spec.boundaries: [{ key, label, anchor: { name, sub, day } }]  (first = 'Start' tip of left arrows, last = end of follow-up)
  //   spec.windows: [{ kind, kindLabel, content (string or list), range, note, from: key, to: key, row }]  (windows with the same row share a row)
  function boundaryDiagram(spec) {
    const z = inZone(spec.zone), B = spec.boundaries, W = spec.windows;
    const time = spec.axisLabel || labels.time;
    if (!Array.isArray(B) || B.length < 2) throw new Error('designDiagram layout "boundaries" needs boundaries: [{ key, label, anchor }] (at least two)');
    const idx = new Map(B.map((b, i) => [b.key, i]));
    if (idx.size !== B.length) throw new Error('designDiagram boundaries: keys must be unique');
    const y0 = header(z, spec);
    const A = { x: z.x, y: y0, w: z.w, h: z.y + z.h - y0 };
    const axisGap = 0.5, axisY = A.y + A.h - axisGap;
    const hdrPt = 12;
    const anchors = B.map((b, i) => b.anchor ? { i, lines: [b.anchor.name, b.anchor.sub, b.anchor.day].filter(Boolean) } : null).filter(Boolean);
    const hdrH = (anchors.length ? Math.max(...anchors.map(a => a.lines.length)) : 0) * lineHeight(hdrPt) + 0.06;
    const rowsTop = A.y + hdrH + 0.1, rowsBottom = axisY - 0.06, rowsH = rowsBottom - rowsTop;
    const px0 = A.x + 0.15, px1 = A.x + A.w - 0.2, wts = B.map((b, i) => (i === 0 ? 0 : (b.gap || 1))), cumW = wts.reduce((a, v, i) => (a.push((a[i - 1] || 0) + v), a), []), Xb = i => px0 + cumW[i] / cumW[B.length - 1] * (px1 - px0);   // gap (optional, default 1): width of the interval before a boundary, in columns
    const HEAD = 0.3, GAPR = spec.rowGap !== undefined ? spec.rowGap : 0.07;   // rowGap (optional): gap between rows
    // rows
    let auto = 0; const wins = W.map((w, k) => {
      if (!idx.has(w.from) || !idx.has(w.to)) throw new Error(`window ${k} ("${w.content}"): from and to must be boundary keys`);
      const a = idx.get(w.from), b = idx.get(w.to); if (b <= a) throw new Error(`window ${k}: to must come after from`);
      if (!KIND[w.kind]) throw new Error(`window ${k}: kind "${w.kind}" is not one of ${Object.keys(KIND).join(', ')}`);
      return Object.assign({}, w, { a, b, row: w.row !== undefined ? w.row : auto++, left: w.from === B[0].key && w.kind !== 'followup', follow: w.kind === 'followup' });
    });
    const nRows = Math.max(...wins.map(w => w.row)) + 1;
    const rh = Math.min(0.75, (rowsH - GAPR * (nRows - 1)) / nRows);
    // text: largest size at which every box holds its lines
    let FORM = 3;   // 3: kind / content / range on three lines; 2: the range follows the content (used only when three lines do not fit)
    const paras = w => {
      const c = Array.isArray(w.content) ? w.content.join('; ') : w.content;
      const kd = { t: w.kindLabel || (w.kind[0].toUpperCase() + w.kind.slice(1) + ' window'), bold: true };
      if (FORM === 2) return [{ t: kd.t + '  ' + w.range, bold: true, kind: kd.t, rng: w.range }, { t: c, bold: false, note: w.note }].filter(p => p.t);
      return [kd, { t: c, bold: false, note: w.note }, { t: w.range, bold: false }].filter(p => p.t);
    };
    const wrapN = (text, width, pt, bold) => { const words = String(text).split(/\s+/); let n = 1, cur = 0; const sp = textWidth(' ', pt, { bold }); for (const wd of words) { const ww = textWidth(wd, pt, { bold }); if (cur === 0) cur = ww; else if (cur + sp + ww <= width) cur += sp + ww; else { n++; cur = ww; } if (ww > width) return Infinity; } return n; };
    const boxW = w => { const full = Xb(w.b) - Xb(w.a); return full - 0.16 - (w.left ? HEAD : 0) - (w.follow ? HEAD + 0.3 : 0); };
    let ps = null;
    for (const form of [3, 2]) {
      FORM = form;
      for (const pt of [12, 10.5]) {
        const ok = wins.every(w => { const tw = boxW(w) * 0.95, n = paras(w).reduce((a, p) => a + wrapN(p.t + (p.note ? 'X' : ''), tw, pt, p.bold), 0); return n * lineHeight(pt) + 0.03 <= rh; });
        if (ok) { ps = pt; break; }
      }
      if (ps !== null) break;
    }
    if (ps === null) { const bad = wins.find(w => { const tw = boxW(w) * 0.95, n = paras(w).reduce((a, p) => a + wrapN(p.t + (p.note ? 'X' : ''), tw, 10.5, p.bold), 0); return n * lineHeight(10.5) + 0.03 > rh; }); throw new Error(`designDiagram boundaries: the text of "${bad && bad.content}" does not fit its box at 10.5 pt; shorten the content words or use fewer rows`); }
    // boundary lines and anchors (behind the boxes)
    const emitted = [];
    B.forEach((b, i) => {
      const x = Xb(i);
      if (b.anchor) addShape(pres.shapes.DOWN_ARROW, { x: x - 0.06, y: A.y + hdrH + 0.04, w: 0.12, h: axisY + 0.12 - (A.y + hdrH + 0.04), fill: { color: ANCHOR }, line: { color: ANCHOR, width: 0 }, objectName: uniqueName('Anchor') });
      else if (i > 0 && i < B.length - 1) seg(x, rowsTop - 0.04, x, axisY, { color: 'BFBFBF', width: 1 });
    });
    const place = (w, y) => {
      const xs = Xb(w.a), xe = Xb(w.b), col = KIND[w.kind], ww = xe - xs;
      const runs = []; paras(w).forEach((p, k, arr) => {
        const o = { bold: p.bold, breakLine: k < arr.length - 1 };
        if (p.kind) { runs.push({ text: p.kind, options: { bold: true } }, { text: '  ' + p.rng, options: { bold: false, breakLine: k < arr.length - 1 } }); return; }
        runs.push({ text: p.t, options: o });
        if (p.note) { runs[runs.length - 1].options = { bold: false, breakLine: false }; runs.push({ text: String(p.note), options: { superscript: true, breakLine: k < arr.length - 1 } }); }
      });
      emitted.push(xs, xe);
      if (w.follow) {
        const sh = rh * 0.82, sy = y + (rh - sh) / 2, bodyEnd = xe - HEAD, textW = ww - HEAD - 0.3, hw = bodyEnd - xs - textW;
        const nmH = uniqueName('Hatch'), nmA = uniqueName('Arrow');
        addShape(pres.shapes.RECTANGLE, { x: xs, y: sy, w: hw, h: sh, fill: { color: col.color }, line: { color: col.color, width: 0, transparency: 100 }, objectName: nmH });
        patches.push({ kind: 'hatch', name: nmH, color: col.color });
        addShape(pres.shapes.RIGHT_ARROW, { x: xs, y, w: ww, h: rh, fill: { type: 'none' }, line: { color: col.color, width: 1.5 }, objectName: nmA });
        patches.push({ kind: 'adj', name: nmA, adj: { adj1: Math.round(0.82 * 100000), adj2: Math.round(HEAD / Math.min(ww, rh) * 100000) } });
        put(s, runs, { x: xs + hw, y: sy, w: textW, h: sh }, 'body', { size: ps, color: col.text, align: 'center', valign: 'middle' });
      } else if (w.left) {
        const sh = rh * 0.82, nmA = uniqueName('Arrow');
        addShape(pres.shapes.LEFT_ARROW, { x: xs, y, w: ww, h: rh, fill: { color: col.color }, line: { color: col.color, width: 0.5 }, objectName: nmA });
        patches.push({ kind: 'adj', name: nmA, adj: { adj1: Math.round(0.82 * 100000), adj2: Math.round(HEAD / Math.min(ww, rh) * 100000) } });
        put(s, runs, { x: xs + HEAD, y: y + (rh - sh) / 2, w: ww - HEAD, h: sh }, 'body', { size: ps, color: w.kind === 'washout' ? COLOR.ink : COLOR.white, align: 'center', valign: 'middle' });
      } else {
        put(s, runs, { x: xs, y, w: ww, h: rh }, 'body', { shape: pres.shapes.RECTANGLE, fill: { color: col.color }, line: { color: col.color, width: 0.5 }, size: ps, color: w.kind === 'washout' ? COLOR.ink : COLOR.white, align: 'center', valign: 'middle' });
      }
    };
    wins.forEach(w => place(w, rowsTop + w.row * (rh + GAPR)));
    // every box edge lands exactly on a boundary line
    const bx = B.map((b, i) => Xb(i));
    emitted.forEach(x => { if (!bx.some(v => Math.abs(v - x) < 1e-6)) throw new Error('designDiagram boundaries: a box edge is off the boundary lines'); });
    // time axis, boundary days under the lines
    seg(px0 - 0.1, axisY, px1 + 0.1, axisY, { color: COLOR.ink, width: 4.5, begin: 'oval', end: 'triangle' });
    put(s, time, { x: px1 - 0.9, y: axisY + 0.1, w: 1.0, h: 0.28 }, 'body', { size: 12, bold: true, align: 'right' });
    B.forEach((b, i) => { if (b.label) { const lw = Math.max(textWidth(String(b.label), 10.5) + 0.2, 0.4), x = Xb(i), timeL = px1 - 0.05 - textWidth(time, 12, { bold: true }), lx0 = x - lw / 2, lx1 = lx0 + lw, lxs = (lx1 > timeL && lx0 < px1 + 0.1) ? timeL - lw - 0.08 : lx0; put(s, String(b.label), { x: lxs, y: axisY + 0.1, w: lw, h: 0.24 }, 'body', { size: 10.5, align: 'center', color: COLOR.grey }); } });
    anchors.forEach(a => {
      const wd = Math.max(...a.lines.map(t => textWidth(t, hdrPt, { bold: true }))) / 0.97 + 0.1, cx = Xb(a.i);
      const runs = a.lines.map((t, k) => ({ text: t, options: { bold: true, breakLine: k < a.lines.length - 1 } }));
      put(s, runs, { x: Math.min(Math.max(cx - wd / 2, A.x), A.x + A.w - wd), y: A.y, w: wd, h: hdrH }, 'body', { size: hdrPt, bold: true, align: 'center', valign: 'bottom' });
    });
    return { x: z.x, y: z.y, w: z.w, h: z.h, textPt: ps, colors: Object.fromEntries(Object.entries(KIND).map(([k, v]) => [k, v.color])) };
  }


  // ---- boundary layout, grouped form (the default of layout 'boundaries'; spec.grouped === false draws one row per window) ----
  // Windows are grouped by kind into bands, top to bottom: inclusion, exclusion, exposure, washout, covariate, outcome and follow-up.
  // A row never holds two kinds; inside a band longer windows sit above shorter ones and windows that do not overlap share a row.
  // Each band is named once at the left margin, so a box holds only its content and range ("Clinic visit · Days [Start, -180]").
  // Colours: KIND_GROUPED. Options: grouped (default true), bandLabels (default true), bandLabelW (inches, 1.45), bandGap (0.06),
  // rowGap (0.015), dayCell: { from, to } (a pale column behind the boxes: the day-0 cell between the boundary lines "end of day -1"
  // and "end of day 0"; windows that include day 0 end at its right edge, windows that end the day before at its left edge).
  function boundaryGrouped(spec) {
    const z = inZone(spec.zone), B = spec.boundaries, W = spec.windows;
    const time = spec.axisLabel || labels.time;
    if (!Array.isArray(B) || B.length < 2) throw new Error('designDiagram layout "boundaries" needs boundaries: [{ key, label, anchor }] (at least two)');
    const idx = new Map(B.map((b, i) => [b.key, i]));
    if (idx.size !== B.length) throw new Error('designDiagram boundaries: keys must be unique');
    const y0 = header(z, spec);
    const A = { x: z.x, y: y0, w: z.w, h: z.y + z.h - y0 };
    const axisGap = 0.5, axisY = A.y + A.h - axisGap;
    const hdrPt = 12;
    const anchors = B.map((b, i) => b.anchor ? { i, dx: b.anchor.dx || 0, lines: [b.anchor.name, b.anchor.sub, b.anchor.day].filter(Boolean) } : null).filter(Boolean);
    const hdrH = (anchors.length ? Math.max(...anchors.map(a => a.lines.length)) : 0) * lineHeight(hdrPt) + 0.06;
    const rowsTop = A.y + hdrH + 0.1, rowsBottom = axisY - 0.06, rowsH = rowsBottom - rowsTop;
    const bandW = spec.bandLabels === false ? 0 : (spec.bandLabelW || 1.45);
    const px0 = A.x + bandW + 0.15, px1 = A.x + A.w - 0.2;
    const wts = B.map((b, i) => (i === 0 ? 0 : (b.gap || 1))), cumW = wts.reduce((a, v, i) => (a.push((a[i - 1] || 0) + v), a), []);
    // dayCell: { from, to, width }: day 0 as one narrow column (like the anchor bar) between the boundary "from" (its left edge) and "to" (its right edge)
    const DC = spec.dayCell ? { a: idx.get(spec.dayCell.from), b: idx.get(spec.dayCell.to), w: spec.dayCell.width || 0.15 } : null;
    if (DC && (DC.a === undefined || DC.b !== DC.a + 1)) throw new Error('designDiagram dayCell: from and to must be consecutive boundary keys');
    const XS = (() => {
      const g = B.map((b, i) => (i === 0 ? 0 : (DC && i === DC.b ? 0 : (b.gap || 1)))), S = g.reduce((a, v) => a + v, 0), unit = (px1 - px0 - (DC ? DC.w : 0)) / S;
      const xs = [px0]; for (let i = 1; i < B.length; i++) xs.push(xs[i - 1] + (DC && i === DC.b ? DC.w : unit * g[i])); return xs;
    })();
    const Xb = i => XS[i];
    const HEAD = 0.3, GAPR = spec.rowGap !== undefined ? spec.rowGap : 0.015, BGAP = spec.bandGap !== undefined ? spec.bandGap : 0.06;
    const wins = W.map((w, k) => {
      if (!idx.has(w.from) || !idx.has(w.to)) throw new Error(`window ${k} ("${w.content}"): from and to must be boundary keys`);
      const a = idx.get(w.from), b = idx.get(w.to); if (b <= a) throw new Error(`window ${k}: to must come after from`);
      if (!KIND_GROUPED[w.kind]) throw new Error(`window ${k}: kind "${w.kind}" is not one of ${BAND_ORDER.join(', ')}`);
      return Object.assign({}, w, { a, b, mark: !!(DC && a === DC.a && b === DC.b), len: Xb(b) - Xb(a), left: a === 0 && w.kind !== 'followup', follow: w.kind === 'followup', text: Array.isArray(w.content) ? w.content.join('; ') : w.content });
    });
    // bands and rows
    const rows = [];   // { kind, band, wins }
    wins.forEach(w => {   // a window only on day 0 is a marker on the day column with its label to the right; the span below is a safe upper bound for packing
      w.xs = Xb(w.a); w.xe = w.mark ? Xb(w.b) + 0.1 + textWidth(w.text + (w.note ? 'X' : '') + '  ·  ' + w.range, 12) + 0.2 : Xb(w.b);
    });
    for (const kind of BAND_ORDER) {
      wins.filter(w => w.kind === kind).sort((p, q) => q.len - p.len).forEach(w => {
        const r = rows.find(r => r.kind === kind && r.wins.every(o => w.xs >= o.xe - 1e-6 || w.xe <= o.xs + 1e-6));
        if (r) r.wins.push(w); else rows.push({ kind, band: spec.bandNames?.[kind] || labels[kind] || KIND_GROUPED[kind].band, wins: [w] });
      });
    }
    const wrapN = (text, width, pt) => { const words = String(text).split(/\s+/); let n = 1, cur = 0; const sp = textWidth(' ', pt); for (const wd of words) { const ww = textWidth(wd, pt); if (cur === 0) cur = ww; else if (cur + sp + ww <= width) cur += sp + ww; else { n++; cur = ww; } if (ww > width) return Infinity; } return n; };
    const boxW = w => (Xb(w.b) - Xb(w.a)) - 0.16 - (w.left ? HEAD : 0) - (w.follow ? HEAD + 0.3 : 0);
    const info = (w, pt) => {
      if (w.mark) return { form: 1, n: 1 };   // one paragraph "content · range", or content and range on two lines, whichever takes fewer lines
      const tw = boxW(w) * 0.95, c = w.text + (w.note ? 'X' : '');
      const one = wrapN(c + '  ·  ' + w.range, tw, pt), two = wrapN(c, tw, pt) + wrapN(w.range, tw, pt);
      return one <= two ? { form: 1, n: one } : { form: 2, n: two };
    };
    const nBands = new Set(rows.map(r => r.band)).size;
    let ps = null, RH = null;
    for (const pt of [12, 10.5]) {
      const hs = rows.map(r => Math.max(0.24, Math.max(...r.wins.map(w => info(w, pt).n)) * lineHeight(pt) + 0.06));
      const gaps = rows.reduce((a, r, i) => a + (i === 0 ? 0 : (r.band === rows[i - 1].band ? GAPR : BGAP)), 0);
      if (hs.every(Number.isFinite) && hs.reduce((a, b) => a + b, 0) + gaps <= rowsH + 1e-6) { ps = pt; RH = hs; break; }
    }
    if (ps === null) throw new Error('designDiagram boundaries: the rows do not fit the zone at 10.5 pt; shorten the content words, widen the boxes, or give the figure more height');
    { const gaps = rows.reduce((a, r, i) => a + (i === 0 ? 0 : (r.band === rows[i - 1].band ? GAPR : BGAP)), 0), extra = rowsH - gaps - RH.reduce((a, b) => a + b, 0), add = Math.min(extra / rows.length, 0.1); if (add > 0) RH = RH.map(h => h + add); }
    // day-0 cell, boundary lines and anchors (behind the boxes)
    const dayX = DC ? Xb(DC.a) : null;
    const emitted = [];
    B.forEach((b, i) => {
      const x = Xb(i);
      if (DC && i === DC.a) return;   // no guide line for the day before: day 0 is one column (an anchor given on `from` is drawn on the column too)
      if (DC && i === DC.b) { addShape(pres.shapes.DOWN_ARROW, { x: dayX, y: A.y + hdrH + 0.04, w: DC.w, h: axisY + 0.12 - (A.y + hdrH + 0.04), fill: { color: ANCHOR }, line: { color: ANCHOR, width: 0 }, objectName: uniqueName('Anchor') }); return; }
      if (b.anchor) addShape(pres.shapes.DOWN_ARROW, { x: x - 0.06 + (b.anchor.dx || 0), y: A.y + hdrH + 0.04, w: 0.12, h: axisY + 0.12 - (A.y + hdrH + 0.04), fill: { color: ANCHOR }, line: { color: ANCHOR, width: 0 }, objectName: uniqueName('Anchor') });
      else if (i > 0 && i < B.length - 1) seg(x, rowsTop - 0.04, x, axisY, { color: 'BFBFBF', width: 1 });
    });
    // rows
    let y = rowsTop; const bandSpan = [];
    rows.forEach((r, i) => {
      if (i > 0) { const same = r.band === rows[i - 1].band; if (!same) { if (bandW) seg(A.x, y + BGAP / 2, px1 + 0.1, y + BGAP / 2, { color: 'D0D4D9', width: 0.75 }); y += BGAP; } else y += GAPR; }
      const last = bandSpan[bandSpan.length - 1];
      if (last && last.band === r.band) last.y1 = y + RH[i]; else bandSpan.push({ band: r.band, y0: y, y1: y + RH[i] });
      const rh = RH[i];
      r.wins.forEach(w => {
        const xs = Xb(w.a), xe = Xb(w.b), col = KIND_GROUPED[w.kind], ww = xe - xs, inf = info(w, ps);
        const runs = [{ text: w.text, options: { bold: false, breakLine: false } }];
        if (w.note) runs.push({ text: String(w.note), options: { superscript: true, breakLine: false } });
        if (inf.form === 1) runs.push({ text: '  ·  ' + w.range, options: { bold: false, breakLine: false } });
        else { runs[runs.length - 1].options.breakLine = true; runs.push({ text: w.range, options: { bold: false, breakLine: false } }); }
        emitted.push(xs, xe);
        const line = w.kind === 'washout' ? 'A9B0B8' : col.color;
        if (w.mark) {   // day-0 marker: the day column coloured for this row, label to its right
          emitted.length -= 2; emitted.push(Xb(DC.a), Xb(DC.b));
          addShape(pres.shapes.RECTANGLE, { x: Xb(DC.a), y, w: DC.w, h: rh, fill: { color: col.color }, line: { color: line, width: 0.5 }, objectName: uniqueName('Day0Marker') });
          const lw = textWidth(w.text + (w.note ? 'X' : '') + '  ·  ' + w.range, ps) + 0.2, lx = Xb(DC.b) + 0.06;
          if (lx + lw > px1 + 0.1) throw new Error(`designDiagram boundaries: the day-0 label "${w.text}" does not fit to the right of the day column`);
          const mr = [{ text: w.text, options: { bold: false } }]; if (w.note) mr.push({ text: String(w.note), options: { superscript: true } }); mr.push({ text: '  ·  ' + w.range, options: { bold: false } });
          put(s, mr, { x: lx, y, w: lw, h: rh }, 'body', { size: ps, color: COLOR.ink, align: 'left', valign: 'middle' });
          return;
        }
        if (w.follow) {
          const sh = rh * 0.82, sy = y + (rh - sh) / 2, bodyEnd = xe - HEAD, textW = ww - HEAD - 0.3, hw = bodyEnd - xs - textW;
          const nmH = uniqueName('Hatch'), nmA = uniqueName('Arrow');
          addShape(pres.shapes.RECTANGLE, { x: xs, y: sy, w: hw, h: sh, fill: { color: col.color }, line: { color: col.color, width: 0, transparency: 100 }, objectName: nmH });
          patches.push({ kind: 'hatch', name: nmH, color: col.color });
          addShape(pres.shapes.RIGHT_ARROW, { x: xs, y, w: ww, h: rh, fill: { type: 'none' }, line: { color: col.color, width: 1.5 }, objectName: nmA });
          patches.push({ kind: 'adj', name: nmA, adj: { adj1: Math.round(0.82 * 100000), adj2: Math.round(HEAD / Math.min(ww, rh) * 100000) } });
          put(s, runs, { x: xs + hw, y: sy, w: textW, h: sh }, 'body', { size: ps, color: col.ink, align: 'center', valign: 'middle' });
        } else if (w.left) {
          const sh = rh * 0.82, nmA = uniqueName('Arrow');
          addShape(pres.shapes.LEFT_ARROW, { x: xs, y, w: ww, h: rh, fill: { color: col.color }, line: { color: line, width: 0.5 }, objectName: nmA });
          patches.push({ kind: 'adj', name: nmA, adj: { adj1: Math.round(0.82 * 100000), adj2: Math.round(HEAD / Math.min(ww, rh) * 100000) } });
          put(s, runs, { x: xs + HEAD, y: y + (rh - sh) / 2, w: ww - HEAD, h: sh }, 'body', { size: ps, color: col.ink, align: 'center', valign: 'middle' });
        } else {
          put(s, runs, { x: xs, y, w: ww, h: rh }, 'body', { shape: pres.shapes.RECTANGLE, fill: { color: col.color }, line: { color: line, width: 0.5 }, size: ps, color: col.ink, align: 'center', valign: 'middle' });
        }
      });
      y += rh;
    });
    if (bandW) bandSpan.forEach(b => put(s, b.band, { x: A.x, y: b.y0, w: bandW, h: b.y1 - b.y0 }, 'body', { size: 12, bold: true, align: 'left', valign: 'middle', color: COLOR.ink }));
    const bx = B.map((b, i) => Xb(i));
    emitted.forEach(x => { if (!bx.some(v => Math.abs(v - x) < 1e-6)) throw new Error('designDiagram boundaries: a box edge is off the boundary lines'); });
    // time axis, boundary days under the lines
    seg(px0 - 0.1, axisY, px1 + 0.1, axisY, { color: COLOR.ink, width: 4.5, begin: 'oval', end: 'triangle' });
    put(s, time, { x: px1 - 0.9, y: axisY + 0.1, w: 1.0, h: 0.28 }, 'body', { size: 12, bold: true, align: 'right' });
    B.forEach((b, i) => { if (DC && i === DC.a) return; if (b.label) { const lw = Math.max(textWidth(String(b.label), 10.5) + 0.2, 0.4), x = (DC && i === DC.b) ? Xb(i) - DC.w / 2 : Xb(i), timeL = px1 - 0.05 - textWidth(time, 12, { bold: true }), lx0 = x - lw / 2, lxs = (lx0 + lw > timeL && lx0 < px1 + 0.1) ? timeL - lw - 0.08 : lx0; put(s, String(b.label), { x: lxs, y: axisY + 0.1, w: lw, h: 0.24 }, 'body', { size: 10.5, align: 'center', color: COLOR.grey }); } });
    anchors.forEach(a => {
      const wd = Math.max(...a.lines.map(t => textWidth(t, hdrPt, { bold: true }))) / 0.97 + 0.1, cx = (DC && (a.i === DC.b || a.i === DC.a) ? Xb(DC.b) - DC.w / 2 : Xb(a.i)) + a.dx;
      const runs = a.lines.map((t, k) => ({ text: t, options: { bold: true, breakLine: k < a.lines.length - 1 } }));
      put(s, runs, { x: Math.min(Math.max(cx - wd / 2, A.x), A.x + A.w - wd), y: A.y, w: wd, h: hdrH }, 'body', { size: hdrPt, bold: true, align: 'center', valign: 'bottom' });
    });
    return { x: z.x, y: z.y, w: z.w, h: z.h, textPt: ps, colors: Object.fromEntries(Object.entries(KIND_GROUPED).map(([k, v]) => [k, v.color])) };
  }

  function designDiagram(spec) {
    if (spec.footnotes?.length || spec.axisNote) throw new Error('Keep manuscript annotations in the talk points or paper');
    // Each window states its day range in brackets, "Days [−180, −1]". A window on one day may name the day.
    for (const w of spec.windows || []) {
      if (w.range === undefined && spec.layout !== 'boundaries') continue;   // written from the days below
      const oneDay = spec.dayCell ? w.from === spec.dayCell.from && w.to === spec.dayCell.to : w.from !== undefined && w.from === w.to;
      if (!(/[[(][^[\]()]+,[^[\]()]+[\])]/.test(w.range || '') || (oneDay && /\d/.test(w.range || '')))) {
        throw new Error(`window "${w.content || w.name}": give its day range in brackets, for example "Days [−180, −1]" or "Days [Start, −1]", not "${w.range}"`);
      }
    }
    if (spec.layout === 'boundaries') return spec.grouped === false ? boundaryDiagram(spec) : boundaryGrouped(spec);
    const time = spec.axisLabel || labels.time;
    const z = inZone(spec.zone);
    if (!Array.isArray(spec.anchors) || !spec.anchors.length) throw new Error('designDiagram needs anchors: [{ name, sub, day, at }]');
    if (!Array.isArray(spec.windows) || !spec.windows.length) throw new Error('designDiagram needs windows: [{ kind, name, detail, note, from, to, range }]');
    const anchors = spec.anchors.map((a, i) => {
      const pos = typeof a.at === 'number' ? a.at : (typeof a.day === 'number' ? a.day : null);
      if (pos === null) throw new Error(`anchor ${i} ("${a.name}") needs a numeric day position (day or at)`);
      const lab = typeof a.day === 'string' ? a.day : `${labels.day} ${typeof a.day === 'number' ? a.day : pos}`;
      return { name: a.name, sub: a.sub, pos, lab, dx: typeof a.dx === 'number' ? a.dx : 0 };   // dx (optional, inches): moves the grey bar and header sideways, e.g. an anchor with a variable day drawn left of a boundary tick
    });
    const wins = spec.windows.map((w, i) => {
      if (!KIND[w.kind]) throw new Error(`window ${i} ("${w.name}"): kind "${w.kind}" is not one of ${Object.keys(KIND).join(', ')}`);
      const from = w.from === undefined ? 'start' : w.from, to = w.to === undefined ? 'censor' : w.to;
      if (typeof from === 'number' && typeof to === 'number' && to < from) throw new Error(`window ${i} ("${w.name}"): to (${to}) is before from (${from})`);
      if ((typeof from === 'string' && from !== 'start') || (typeof to === 'string' && to !== 'censor')) throw new Error(`window ${i} ("${w.name}"): from and to are days, or 'start' and 'censor'`);
      const rng = w.range !== undefined ? w.range : `${labels.days} [${from === 'start' ? labels.start : from}, ${to === 'censor' ? labels.censor : to}]`;
      return { kind: w.kind, name: w.name, detail: w.detail, note: w.note, extend: w.extend, from, to, range: rng, marker: typeof from === 'number' && from === to && w.kind !== 'followup', arrowL: from === 'start' && w.kind !== 'followup', follow: w.kind === 'followup' };
    });
    const y0 = header(z, spec);
    const A = { x: z.x, y: y0, w: z.w, h: z.y + z.h - y0 };

    // vertical bands, bottom up: axis, rows, anchor headers
    const axisGap = (spec.axisTicks) ? 0.52 : 0.32;   // axisTicks are optional (off by default)
    const axisY = A.y + A.h - axisGap;
    const hdrPt = 12;
    const hdrLines = anchors.map(a => [a.name, a.sub ? (/^\(/.test(a.sub) ? a.sub : `(${a.sub})`) : null, a.lab].filter(Boolean));
    const hdrH = Math.max(...hdrLines.map(l => l.length)) * lineHeight(hdrPt) + 0.06;
    const hdrW = hdrLines.map(l => Math.max(...l.map(x => textWidth(x, hdrPt, { bold: true }))) / 0.97 + 0.1);
    const rowsTop = A.y + hdrH + 0.1, rowsBottom = axisY - 0.08, rowsH = rowsBottom - rowsTop;
    if (rowsH < 1) throw new Error(`the diagram zone leaves ${rowsH.toFixed(2)} in for the windows; give it a taller zone`);
    const px0 = A.x + 0.12, px1 = A.x + A.w - 0.15, PW = px1 - px0;
    const HEAD = 0.3, SHAFT = 0.82; let GAP = 0.05;

    // horizontal scale: knots at every day that matters, piecewise linear, long gaps compressed (width ~ days^0.55)
    const nums = [];
    anchors.forEach(a => nums.push(a.pos));
    wins.forEach(w => { if (typeof w.from === 'number') nums.push(w.from); if (typeof w.to === 'number') nums.push(w.to + 1); if (typeof w.extend === 'number') nums.push(w.extend + 1); });
    (spec.scale && spec.scale.breaks || []).forEach(b => nums.push(b));
    let kmin = Math.min(...nums), kmax = Math.max(...nums);
    const span0 = Math.max(kmax - kmin, 1);
    const hasStart = wins.some(w => w.from === 'start'), hasCens = wins.some(w => w.to === 'censor');
    const sMin = spec.scale && spec.scale.min !== undefined ? spec.scale.min : (hasStart ? kmin - span0 * 0.25 : kmin);
    const sMax = spec.scale && spec.scale.max !== undefined ? spec.scale.max : (hasCens ? kmax + span0 * 0.25 : kmax);
    nums.push(sMin, sMax);
    const knots = [...new Set(nums)].sort((a, b) => a - b);
    if (knots.length < 2) throw new Error('designDiagram: the days give a single point on the scale; give a window an interval');
    const baseW = knots.slice(1).map((k, i) => Math.pow(k - knots[i], 0.55));

    // text of a window. Two-line form: name / (detail) / interval; one-line form: "Name (detail)   Interval". The footnote letter
    // is a superscript before the closing bracket of the interval (or after the detail).
    const rangeRuns = w => {
      const i = w.range.lastIndexOf(']');
      if (w.note && !w.detail) return i >= 0 ? [{ text: w.range.slice(0, i) }, { text: String(w.note), options: { superscript: true } }, { text: w.range.slice(i) }] : [{ text: w.range }, { text: String(w.note), options: { superscript: true } }];
      return [{ text: w.range }];
    };
    const detailRuns = w => (w.detail ? [{ text: `(${w.detail}` }].concat(w.note ? [{ text: String(w.note), options: { superscript: true } }] : [], [{ text: ')' }]) : []);
    const runsFor = (w, one) => {
      if (one) { const r = [{ text: w.name + (w.detail ? ' ' : '') }].concat(detailRuns(w), [{ text: '   ' }], rangeRuns(w)); return r; }
      return [{ text: w.name, options: { breakLine: true } }].concat(w.detail ? detailRuns(w).concat([{ text: '', options: { breakLine: true } }]) : [], rangeRuns(w));
    };
    const plainFor = (w, one) => {
      const nt = w.note || '', rg = w.range + (w.note && !w.detail ? nt : '');
      if (one) return [`${w.name}${w.detail ? ` (${w.detail}${nt})` : ''}   ${rg}`];
      return [w.name].concat(w.detail ? [`(${w.detail}${nt})`] : [], [rg]);
    };

    // horizontal scale: windows are drawn at exactly their days (the right edge is the start of the day after "to")
    const cum = [0]; baseW.forEach(b => cum.push(cum[cum.length - 1] + b));
    const tot = cum[cum.length - 1];
    const Xd = d => {
      d = Math.max(knots[0], Math.min(knots[knots.length - 1], d));
      const i = knots.findIndex(k => k >= d);
      if (i <= 0) return px0;
      const f = (d - knots[i - 1]) / (knots[i] - knots[i - 1]);
      return px0 + ((cum[i - 1] + f * (cum[i] - cum[i - 1])) / tot) * PW;
    };
    const edge = wins.map(w => ({ xs: w.from === 'start' ? px0 : Xd(w.from), xe: w.to === 'censor' ? px1 : Xd(w.to + 1) }));
    GAP = spec.dense ? 0.02 : 0.03;   // dense (optional): tighter rows

    // largest text size at which every label fits (inside its box, else beside it) and the rows fit the zone;
    // two-line labels are preferred to one-line labels at each size
    let ps = 12, lay = null, rows = null;
    const tries = []; for (const p of [12, 10.5]) { tries.push([p, false]); tries.push([p, true]); }
    for (const [pp, one] of tries) {
      const lw = t => textWidth(t, pp, { bold: true });
      let ok = true;
      const info = wins.map((w, i) => {
        const e = edge[i], pl = plainFor(w, one), tw = Math.max(...pl.map(lw)) / 0.97 + 0.12, bw = e.xe - e.xs;
        const head = w.follow || w.arrowL ? HEAD : 0;
        const nLines = pl.length;
        if (w.marker) {
          const left = e.xs - 0.1 - tw >= A.x - 0.02;
          if (!left && e.xe + 0.1 + tw > A.x + A.w + 0.02) ok = false;
          return { pl, nLines, tw, inside: false, left, xs: e.xs, xe: Math.max(e.xe, e.xs + 0.14) };
        }
        const inside = bw >= tw + 0.2 + head;
        let left = false;
        if (!inside) {
          const canL = !w.arrowL && e.xs - 0.1 - tw >= A.x - 0.02, canR = !w.follow && e.xe + 0.1 + tw <= A.x + A.w + 0.02;
          if (canL && (w.follow || e.xs - px0 >= tw || !canR)) left = true; else if (canR) left = false; else if (canL) left = true; else ok = false;
        }
        return { pl, nLines, tw, inside, left, xs: e.xs, xe: e.xe };
      });
      if (!ok) continue;
      const rh = info.map((q, i) => { const w = wins[i], th = q.nLines * lineHeight(pp); const PD = spec.dense ? [0.04, 0.02, 0.05] : [0.06, 0.03, 0.07]; return w.marker ? th + PD[0] : (w.arrowL || w.follow ? th / SHAFT + PD[1] : th + PD[2]); });
      const total = rh.reduce((a, b) => a + b, 0) + GAP * (wins.length - 1);
      if (total <= rowsH + 1e-6) { ps = pp; lay = { info, Xd, one }; rows = rh.map(h => ({ h })); break; }
    }
    if (!lay) throw new Error(`designDiagram: ${wins.length} windows do not fit ${PW.toFixed(1)} x ${rowsH.toFixed(2)} in even at 10.5 pt. Use fewer or shorter windows or give the diagram a taller zone.`);
    { const spare = rowsH - rows.reduce((a, b) => a + b.h, 0) - GAP * (wins.length - 1), add = Math.max(0, Math.min(0.16, spare / wins.length)); rows.forEach(r => { r.h += add; }); }   // spare height makes the windows taller
    // anchor headers must not collide
    const hx = anchors.map((a, i) => { const cx = lay.Xd(a.pos) + a.dx + 0.06, wd = Math.max(...hdrLines[i].map(t => textWidth(t, hdrPt, { bold: true }))) / 0.97 + 0.1; return { cx, wd, i }; }).sort((a, b) => a.cx - b.cx);
    const hdrShift = anchors.map(() => 0);   // headers that would touch are moved apart; the bars stay on their days
    for (let i = 1; i < hx.length; i++) { const need = hx[i - 1].cx + hdrShift[hx[i - 1].i] + hx[i - 1].wd / 2 + 0.08 - (hx[i].cx - hx[i].wd / 2); if (need > 0) hdrShift[hx[i].i] = need; }
    if (hx.length && hx[hx.length - 1].cx + hdrShift[hx[hx.length - 1].i] + hx[hx.length - 1].wd / 2 > A.x + A.w) throw new Error('designDiagram: the anchor headers do not fit the zone side by side; shorten their names');

    // ---- draw: anchors, windows, axis and headers ----
    for (const a of anchors) {
      const ax = lay.Xd(a.pos) + a.dx, nm = uniqueName('Anchor');
      addShape(pres.shapes.DOWN_ARROW, { x: ax - 0.06, y: A.y + hdrH + 0.04, w: 0.24, h: axisY + 0.14 - (A.y + hdrH + 0.04), fill: { color: ANCHOR }, line: { color: ANCHOR, width: 0 }, objectName: nm });
    }
    let y = rowsTop;
    wins.forEach((w, i) => {
      const q = lay.info[i], rh = rows[i].h, col = KIND[w.kind], runs = runsFor(w, lay.one);
      const xs = q.xs, xe = q.xe, ww = xe - xs;
      const side = (color, align) => { const x = q.left ? xs - 0.1 - q.tw : xe + 0.1; put(s, runs, { x, y, w: q.tw, h: rh }, 'body', { size: ps, bold: true, color, align: q.left ? 'right' : 'left', valign: 'middle' }); };
      if (w.marker) {
        const bh = Math.min(rh, 0.5), by = y + (rh - bh) / 2;
        addShape(pres.shapes.RECTANGLE, { x: xs, y: by, w: ww, h: bh, fill: { color: col.color }, line: { color: col.color, width: 0.5 } });
        side(col.text);
      } else if (w.follow) {
        const sh = rh * SHAFT, sy = y + (rh - sh) / 2, bodyEnd = xe - HEAD, textW = q.tw + 0.2, hatchW = (bodyEnd - xs) - textW;
        const nmH = uniqueName('Hatch'), nmA = uniqueName('Arrow');
        const hw = q.inside && hatchW >= 0.5 ? hatchW : bodyEnd - xs;
        addShape(pres.shapes.RECTANGLE, { x: xs, y: sy, w: hw, h: sh, fill: { color: col.color }, line: { color: col.color, width: 0, transparency: 100 }, objectName: nmH });
        patches.push({ kind: 'hatch', name: nmH, color: col.color });
        addShape(pres.shapes.RIGHT_ARROW, { x: xs, y, w: ww, h: rh, fill: { type: 'none' }, line: { color: col.color, width: 1.5 }, objectName: nmA });
        patches.push({ kind: 'adj', name: nmA, adj: { adj1: Math.round(SHAFT * 100000), adj2: Math.round(HEAD / Math.min(ww, rh) * 100000) } });
        if (q.inside) {
          if (hatchW >= 0.5) put(s, runs, { x: xs + hatchW, y: sy, w: textW, h: sh }, 'body', { size: ps, bold: true, color: col.text, align: 'center', valign: 'middle' });
          else { const bw = Math.min(textW, bodyEnd - xs - 0.1), bx = xs + (bodyEnd - xs - bw) / 2; put(s, runs, { x: bx, y: sy + 0.04, w: bw, h: sh - 0.08 }, 'body', { size: ps, bold: true, color: col.text, align: 'center', valign: 'middle', fill: { color: COLOR.white } }); }
        } else side(col.text);
      } else if (w.arrowL) {
        const sh = rh * SHAFT, nmA = uniqueName('Arrow');
        addShape(pres.shapes.LEFT_ARROW, { x: xs, y, w: ww, h: rh, fill: { color: col.color }, line: { color: col.color, width: 0.5 }, objectName: nmA });
        patches.push({ kind: 'adj', name: nmA, adj: { adj1: Math.round(SHAFT * 100000), adj2: Math.round(HEAD / Math.min(ww, rh) * 100000) } });
        if (q.inside) put(s, runs, { x: xs + HEAD, y: y + (rh - sh) / 2, w: ww - HEAD, h: sh }, 'body', { size: ps, bold: true, color: COLOR.white, align: 'center', valign: 'middle' });
        else side(col.text);
      } else if (q.inside) {
        put(s, runs, { x: xs, y, w: ww, h: rh }, 'body', { shape: pres.shapes.RECTANGLE, fill: { color: col.color }, line: { color: col.color, width: 0.5 }, size: ps, bold: true, color: COLOR.white, align: 'center', valign: 'middle', margin: 3 });
      } else {
        addShape(pres.shapes.RECTANGLE, { x: xs, y, w: ww, h: rh, fill: { color: col.color }, line: { color: col.color, width: 0.5 } });
        side(col.text);
      }
      if (w.extend !== undefined && typeof w.to === 'number' && w.extend > w.to) {   // optional second right edge: a paler extension to day w.extend
        const x2 = lay.Xd(w.extend + 1);
        if (x2 > xe + 0.02) addShape(pres.shapes.RECTANGLE, { x: xe, y: y + rh * 0.18, w: x2 - xe, h: rh * 0.64, fill: { color: 'FFFFFF' }, line: { color: col.color, width: 1.25, dashType: 'dash' } });
      }
      y += rh + GAP;
    });
    // axis: black line, round start, arrow end, "Time" under the right end
    seg(px0 - 0.1, axisY, px1 + 0.1, axisY, { color: COLOR.ink, width: 4.5, begin: 'oval', end: 'triangle' });
    put(s, time, { x: px1 - 0.9, y: axisY + 0.1, w: 1.0, h: 0.28 }, 'body', { size: 12, bold: true, align: 'right' });
    for (const tk of (spec.axisTicks || [])) {   // optional day ticks under the axis: [{ at: day, label }]
      const tx = lay.Xd(tk.at) + (tk.edge === 'end' ? 0 : 0), lw = Math.max(textWidth(String(tk.label), 10.5) + 0.12, 0.3);
      seg(tx, axisY - 0.06, tx, axisY + 0.1, { color: COLOR.ink, width: 1.5 });
      put(s, String(tk.label), { x: tx - lw / 2, y: axisY + 0.1, w: lw, h: 0.22 }, 'body', { size: 10.5, align: 'center', color: COLOR.grey });
    }
    anchors.forEach((a, i) => {
      const cx = lay.Xd(a.pos) + a.dx + 0.06, wd = Math.max(...hdrLines[i].map(t => textWidth(t, hdrPt, { bold: true }))) / 0.97 + 0.1;
      const runs = hdrLines[i].map((t, k) => ({ text: t, options: { bold: true, breakLine: k < hdrLines[i].length - 1 } }));
      put(s, runs, { x: cx + hdrShift[i] - wd / 2, y: A.y, w: wd, h: hdrH }, 'body', { size: hdrPt, bold: true, align: 'center', valign: 'bottom' });
    });
    return { x: z.x, y: z.y, w: z.w, h: z.h, textPt: ps, colors: Object.fromEntries(Object.entries(KIND).map(([k, v]) => [k, v.color])) };
  }

  // ---- empty exhibits: the frame of a paper figure drawn natively in grey, with no data ----
  function mockFigure(spec) {
    const z = inZone(spec.zone), kind = spec.kind;
    const y0 = header(z, spec, true);
    const c = makeCanvas({ x: z.x, y: y0 + 0.05, w: z.w, h: z.y + z.h - y0 - 0.05 });
    const G1 = COLOR.ghost, TXT = COLOR.grey;
    const hline = (y, x1 = 0, x2 = 1, k = {}) => c.line(Object.assign({ x1, y1: y, x2, y2: y, style: 'ghost' }, k));
    if (kind === 'forest') {
      const rowsL = spec.rows || [], n = rowsL.length;
      if (!n) throw new Error('mockFigure forest needs rows: [label, ...]');
      const { ticks, leftHead, rightHead, refIndex } = spec;
      if (!leftHead || !rightHead || !Array.isArray(ticks) || !ticks.length ||
          (refIndex !== null && (!Number.isInteger(refIndex) || refIndex < 0 || refIndex >= ticks.length))) {
        throw new Error('Mock forest needs column labels, ticks and an explicit reference index (or null)');
      }
      const top = 0.1, bot = 0.8, step = (bot - top) / n, px = [0.4, 0.72], rx = 0.77;
      if (leftHead) c.label({ x: 0, y: 0.03, text: leftHead, size: 14, bold: true, color: TXT });
      if (rightHead) c.label({ x: rx, y: 0.03, text: rightHead, size: 14, bold: true, color: TXT });
      hline(top - 0.02, 0, 1, { style: 'plain' });
      rowsL.forEach((r, i) => { c.label({ x: 0, y: top + step * (i + 0.5), text: r, size: 14, color: TXT }); if (i) hline(top + step * i, 0, 1, { style: 'ghost' }); });
      const tx = k => px[0] + (px[1] - px[0]) * (ticks.length === 1 ? 0.5 : k / (ticks.length - 1));
      if (refIndex !== null) c.line({ x1: tx(refIndex), y1: top - 0.02, x2: tx(refIndex), y2: bot, style: 'dash' });
      c.axis({ x1: px[0] - 0.02, x2: px[1] + 0.02, y: bot, ticks: ticks.map((t, k) => ({ at: tx(k), label: t })), arrow: false, label: spec.xlabel });
      if (spec.favours) { c.label({ x: px[0], y: 0.97, text: '< ' + spec.favours[0], size: 12, color: TXT }); c.label({ x: px[1], y: 0.97, text: spec.favours[1] + ' >', size: 12, align: 'right', color: TXT }); }
    } else if (kind === 'curve') {
      const { riskLabel: riskHead, groups = [], xticks: xt, yticks: yt, xlabel, ylabel } = spec;
      if (!xlabel || !ylabel || !Array.isArray(xt) || !xt.length || !Array.isArray(yt) || !yt.length ||
          (groups.length && !riskHead)) throw new Error('Mock curve needs axis labels, ticks and a label for any group rows');
      const L0 = 0.1, R0 = 0.98, T0 = 0.1, B0 = groups.length ? 0.6 : 0.82;
      if (ylabel) c.label({ x: 0, y: 0.02, text: ylabel, size: 14, bold: true, color: TXT });
      c.line({ x1: L0, y1: T0, x2: L0, y2: B0, style: 'plain' });
      yt.forEach((t, k) => { const yy = B0 - (B0 - T0) * (yt.length === 1 ? 0 : k / (yt.length - 1)); c.line({ x1: L0 - 0.008, y1: yy, x2: L0, y2: yy, style: 'plain' }); c.label({ x: L0 - 0.012, y: yy, text: t, size: 12, align: 'right', color: TXT }); });
      const tx = k => L0 + (R0 - L0) * 0.04 + (R0 - L0) * 0.9 * (xt.length === 1 ? 0 : k / (xt.length - 1));
      c.axis({ x1: L0, x2: R0, y: B0, ticks: xt.map((t, k) => ({ at: tx(k), label: t })), arrow: false, label: xlabel });
      if (groups.length) {
        const t0 = B0 + 0.17, rs = (0.98 - t0) / (groups.length + 1);
        if (riskHead) c.label({ x: 0, y: t0, text: riskHead, size: 12, bold: true, color: TXT });
        groups.forEach((g, i) => { const yy = t0 + rs * (i + 1); c.label({ x: 0, y: yy, text: g, size: 12, color: TXT }); hline(yy + rs * 0.45, L0, R0, { style: 'ghost' }); });
      }
    } else if (kind === 'flow') {
      const main = spec.main || [], excl = spec.excluded || [], fin = spec.groups || [];
      if (!main.length) throw new Error('mockFigure flow needs main: [label, ...]');
      const rowsN = main.length + (fin.length ? 1 : 0), step = 1 / rowsN, bh = step * 0.6, mw = 0.4, mx = 0.04, cx0 = mx + mw / 2;
      main.forEach((t, i) => {
        const yy = step * i + (step - bh) / 2, nextTop = step * (i + 1) + (step - bh) / 2, mid = (yy + bh + nextTop) / 2;
        c.box({ x: mx, y: yy, w: mw, h: bh, text: `${t}\nn =`, style: 'mock', size: 14 });
        if (i === main.length - 1 && fin.length > 1) {   // the last box splits into the groups
          const cxs = fin.map((_, k) => (mx + (k / fin.length) * 0.92) + Math.min(0.4, 0.92 / fin.length - 0.04) / 2);
          c.line({ x1: cx0, y1: yy + bh, x2: cx0, y2: mid, style: 'ghost' }); c.line({ x1: Math.min(...cxs), y1: mid, x2: Math.max(...cxs), y2: mid, style: 'ghost' });
          cxs.forEach(x => c.arrow({ x1: x, y1: mid, x2: x, y2: nextTop, style: 'ghost' }));
        } else if (i < rowsN - 1) c.arrow({ x1: cx0, y1: yy + bh, x2: cx0, y2: nextTop, style: 'ghost' });
        if (excl[i]) { c.arrow({ x1: cx0, y1: mid, x2: 0.56, y2: mid, style: 'ghost' }); c.box({ x: 0.56, y: mid - bh / 2, w: 0.4, h: bh, text: `${excl[i]}\nn =`, style: 'mock', size: 14 }); }
      });
      if (fin.length) {
        const yy = step * main.length + (step - bh) / 2, fw = 0.4;
        fin.forEach((t, i) => { const fx = mx + (i / Math.max(fin.length, 1)) * 0.92; c.box({ x: fx, y: yy, w: Math.min(fw, 0.92 / fin.length - 0.04), h: bh, text: `${t}\nn =`, style: 'mock', size: 14 }); });
      }
    } else throw new Error(`mockFigure kind "${kind}" is not forest, curve or flow`);
    return { x: z.x, y: z.y, w: z.w, h: z.h };
  }

  return { canvas, designDiagram, mockFigure, looseBoxes };
};
module.exports.KIND = KIND;
module.exports.KIND_GROUPED = KIND_GROUPED;
