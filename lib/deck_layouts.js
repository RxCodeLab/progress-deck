// Layout functions fill only the slots supplied by the plan. A visual is a kit drawing callback.
function installLayouts(deck, journalCover, { G, SIZE, floor, imageInfo }) {
  const build = (form, o, draw) => {
    if (o.part && !deck.parts.enabled(o.part)) return null;
    for (const field of ['title', 'viewerTask', 'readingOrder', 'evidence']) {
      if (!(typeof o[field] === 'string' ? o[field].trim() : o[field])) throw new Error(`${form} needs ${field}`);
    }
    const slide = deck.slide({ ...o, form });
    draw(slide);
    return slide;
  };
  const visual = (s, draw, box, name) => s.visual(name, box, draw);
  const slots = (s, list, group) => {
    for (const item of list || []) s.slot({ ...item, parent: item.parent || group });
  };
  const full = (form, o) => build(form, o, s => {
    visual(s, o.visual, s.body(), 'main');
    slots(s, o.slots, 'main');
  });

  // Try each arrangement of the exhibits and their facts, and keep the one where the worst-off exhibit is most readable. Each
  // exhibit is judged against the readable size, or against its own largest possible size if it cannot reach that alone.
  // Sizes are worked out as "text size on the slide": an exhibit takes unit.w x unit.h inches for every point of it.
  function arrange(body, exhibits, facts, factsHeight) {
    const unit = exhibits.map(pieces => {
      const textPt = Math.min(...pieces.map(piece => piece.textPt));
      const sizes = pieces.map(({ path }) => { const { w, h, dpi } = imageInfo(path); return { w: w / dpi / textPt, h: h / dpi / textPt }; });
      return { w: Math.max(...sizes.map(size => size.w)), h: sizes.reduce((a, size) => a + size.h, 0), sizes };
    });
    const cap = SIZE.body, side = 3.3, plans = [];
    const goal = unit.map(u => Math.min(floor, body.w / u.w, body.h / u.h));
    const add = (name, pts, place) => {
      if (pts.every(pt => pt > 0)) plans.push({ name, least: Math.min(...pts.map((pt, i) => Math.min(1, pt / goal[i]))), total: pts.reduce((a, b) => a + b, 0), place: () => place(pts) });
    };
    const box = (i, pt, x, y) => ({ x, y, w: unit[i].w * pt, h: unit[i].h * pt });
    // Share a length among the exhibits: every one gets the same part of its goal, then each grows into what is left.
    const share = (length, gap, along, limits) => {
      const spare = length - gap * (unit.length - 1);
      const part = Math.min(...limits.map((limit, i) => Math.min(cap, limit) / goal[i]), spare / unit.reduce((a, u, i) => a + u[along] * goal[i], 0));
      const pts = goal.map(pt => pt * part);
      unit.forEach((u, i) => {
        const used = unit.reduce((a, v, k) => a + v[along] * pts[k], 0);
        pts[i] = Math.min(cap, limits[i], pts[i] + (spare - used) / u[along]);
      });
      return pts;
    };
    const down = (w, h) => share(h, G, 'h', unit.map(u => w / u.w));
    const sideways = (w, h) => share(w, 2 * G, 'w', unit.map(u => h / u.h));
    const stackAt = (pts, x, y, w, centre) => {
      const zones = [];
      unit.forEach((u, i) => {
        const zone = box(i, pts[i], x, y);
        if (centre) zone.x = x + (w - zone.w) / 2;
        zones.push(zone);
        y += zone.h + G;
      });
      return zones;
    };
    if (!facts) {
      add('stacked', down(body.w, body.h), pts => ({ zones: stackAt(pts, body.x, body.y, body.w, true) }));
    } else {
      // facts across the top of the stack
      const across = { ...body, h: 1.6 }, fh = factsHeight(across, 'across');
      if (fh) {
        const h = body.h - fh - 1.4 * G;
        add('facts above', down(body.w, h), pts => ({ facts: { ...across, h: fh }, direction: 'across',
          zones: stackAt(pts, body.x, body.y + fh + 1.4 * G, body.w, true) }));
      }
      // facts beside everything
      const w = body.w - side - 2 * G, panel = { ...body, x: body.x + w + 2 * G, w: side };
      if (factsHeight(panel, 'down')) {
        add('facts beside', down(w, body.h), pts => {
          const zones = stackAt(pts, body.x, body.y, w), right = Math.max(...zones.map(zone => zone.x + zone.w));
          const edge = right + Math.max(2 * G, Math.min(1, (body.x + body.w - right - 5) / 4));
          return { facts: { ...body, x: edge, w: Math.min(body.x + body.w - edge, 5) }, direction: 'down', zones };
        });
      }
      // facts beside the narrow exhibit, the wide one at full width
      if (unit.length > 1) {
        const pts = down(body.w, body.h);
        const narrow = unit.reduce((best, u, i) => (u.w * pts[i] < unit[best].w * pts[best] ? i : best), 0);
        const limit = body.w - side - 2 * G;
        pts[narrow] = Math.min(pts[narrow], limit / unit[narrow].w);
        const zoneH = unit[narrow].h * pts[narrow], left = unit[narrow].w * pts[narrow] + 2 * G;
        const need = factsHeight({ ...body, h: zoneH, w: Math.min(body.w - left, 5) }, 'down');
        if (need && need <= zoneH) {
          add('facts beside the narrow exhibit', pts, sizes => {
            const zones = stackAt(sizes, body.x, body.y, body.w);
            return { facts: { ...zones[narrow], x: body.x + left, w: Math.min(body.w - left, 5) }, direction: 'down', zones };
          });
        }
      }
    }
    // exhibits side by side, with facts across the top
    if (unit.length > 1) {
      const fh = facts ? factsHeight({ ...body, h: 1.6 }, 'across') : 0;
      if (!facts || fh) {
        const top = fh ? fh + 1.4 * G : 0, gap = 2 * G;
        add('side by side', sideways(body.w, body.h - top), pts => {
          const used = unit.reduce((a, u, i) => a + u.w * pts[i], 0) + gap * (unit.length - 1);
          let x = body.x + (body.w - used) / 2;
          return { ...(fh && { facts: { ...body, h: fh }, direction: 'across' }), zones: unit.map((u, i) => {
            const zone = box(i, pts[i], x, body.y + top);
            x += zone.w + gap;
            return zone;
          }) };
        });
      }
    }
    if (!plans.length) throw new Error('exhibits: no arrangement leaves room for the facts. Use fewer facts.');
    const best = Math.max(...plans.map(plan => plan.least));
    const chosen = plans.filter(plan => plan.least > best - 0.03).sort((a, b) => b.total - a.total)[0];
    const placed = chosen.place();
    // the pieces of one table, such as its header and the rows under discussion, sit flush
    placed.zones = placed.zones.map((zone, i) => {
      const scale = zone.w / unit[i].w;
      let y = zone.y;
      return unit[i].sizes.map(size => {
        const box = { x: zone.x, y, w: size.w * scale, h: size.h * scale };
        y += box.h;
        return box;
      });
    });
    return { name: chosen.name, ...placed };
  }

  return {
    titleWithPage1: journalCover,
    fullExhibit: o => full('fullExhibit', o),
    // An exhibit is one picture or { pieces: [header, rows] }: crops of one table at one scale, set flush.
    // One to three original exhibits, with the few facts the presenter reads off them. The kit picks stacked, side by side or
    // facts-beside from the exhibits' own proportions: a wide flat table gets the full width, a tall figure sits beside text.
    exhibits: o => build('exhibits', o, s => {
      const { facts } = o;
      if (!Array.isArray(o.exhibits) || !o.exhibits.length || o.exhibits.length > 3) throw new Error('exhibits needs one to three pictures');
      const exhibits = o.exhibits.map(item => item.pieces || [item]);
      for (const { path, textPt } of exhibits.flat()) if (!(textPt > 0)) throw new Error(`exhibits: ${path} needs textPt, the size of its smallest ordinary text. deck.sh crop measures it.`);
      for (const { marks, callouts, status, mock } of exhibits.flat()) {
        if (callouts?.length || marks?.some(mark => mark.label)) throw new Error('exhibits: the pictures fill their places, so a label would cover them. Use an outline without a label and name it in facts.');
        if (status || mock) throw new Error('exhibits: show an exhibit with a status line or a mock label in fullExhibit.');
      }
      const list = facts?.length ? facts : null;
      const body = s.body();
      const factsHeight = (zone, direction) => {
        try { return s.facts(list, zone, { direction, measure: true }); } catch (error) { if (/accent one/.test(error.message)) throw error; return 0; }
      };
      const plan = arrange(body, exhibits, list, factsHeight);
      s.arrangement = plan.name;
      plan.zones.flatMap((boxes, i) => boxes.map((box, k) => [box, exhibits[i][k]])).forEach(([box, exhibit], i) =>
        visual(s, (slide, zone) => slide.figure({ ...exhibit, zone, align: 'left', scaleUp: true }),
          { ...box, w: box.w + 0.001, h: box.h + 0.001 }, i ? `exhibit-${i + 1}` : 'main'));
      if (list) s.facts(list, s.group('facts', plan.facts), { direction: plan.direction });
      slots(s, o.slots, 'main');
    }),
    exhibitWithSidePanel: o => build('exhibitWithSidePanel', o, s => {
      const panel = o.panel?.text?.trim();
      const { left, right } = panel ? s.split(0.74) : { left: s.body() };
      visual(s, o.visual, left, 'main');
      slots(s, o.slots, 'main');
      if (panel) {
        s.group('side', right);
        s.slot({ name: 'side-panel', ...o.panel, box: right, parent: 'side' });
      }
    }),
    conceptDiagram: o => full('conceptDiagram', o),
    workedExample: o => full('workedExample', o),
    comparison: o => build('comparison', o, s => {
      const { left, right } = s.split();
      visual(s, o.left, left, 'left');
      visual(s, o.right, right, 'right');
      if (o.shared) o.shared(s, s.body());
      slots(s, o.slots);
    }),
    // Two to four peer columns under one line: phases with their results, or strengths beside limitations.
    // An optional visual(slide, zone) of visualHeight inches sits above them.
    columns: o => build('columns', o, s => {
      let zone = s.body();
      if (o.visual) {
        const h = o.visualHeight || 1.6;
        visual(s, o.visual, { ...zone, h }, 'main');
        zone = { ...zone, y: zone.y + h + 1.4 * G, h: zone.h - h - 1.4 * G };
      }
      visual(s, (slide, box) => slide.textColumns(o.columns, box), zone, o.visual ? 'columns' : 'main');
      slots(s, o.slots, 'main');
    }),
    // What others did against what this study does, one dimension a row: rows [{ label, before: [...], here: [...] }]
    earlierWork: o => build('earlierWork', o, s => visual(s, (slide, zone) => slide.table({
      zone, stretch: true, columns: [{ header: '' }, { header: o.before || 'Earlier work' }, { header: o.here || 'This study', accent: true }],
      rows: o.rows.map(({ label, before, here }) => [{ text: label, bold: true }, [].concat(before).join('\n'), [].concat(here).join('\n')]),
    }), s.body(), 'main')),
  };
}

module.exports = { installLayouts };
