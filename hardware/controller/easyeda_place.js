// Draws build/design.json as a multi-page schematic in EasyEDA Pro.
// Runs inside the editor page; `design` is the parsed JSON. Progress is in window.__P.
window.__placer = function (design, opts) {
  const E = window._EXTAPI_ROOT_;
  const P = (window.__P = { step: "start", n: 0, total: 0, log: [], done: false });
  const TOP = 1140, LEFT = 30, RIGHT = 1620, STUB = 20;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const idOf = (p) => (p.getState_PrimitiveId ? p.getState_PrimitiveId() : p.primitiveId);
  const pool = async (items, n, fn) => {
    let i = 0;
    await Promise.all(
      Array.from({ length: n }, async () => {
        while (i < items.length) {
          const k = i++;
          await fn(items[k], k);
        }
      })
    );
  };
  const retry = async (fn, what) => {
    for (let k = 0; k < 3; k++) {
      try {
        const r = await fn();
        if (r !== undefined) return r;
      } catch (e) { if (k === 2) P.log.push(what + ": " + e.message); }
      await sleep(300);
    }
  };
  const len = (net) => Math.max(STUB, Math.ceil((net.length * 6 + 8) / 5) * 5);

  async function devices() {
    P.step = "devices";
    const lib = await E.lib_LibrariesList.getSystemLibraryUuid();
    const codes = [...new Set(Object.values(design.parts).map((p) => p.code))];
    const dev = (window.__dev = window.__dev || {});
    for (let i = 0; i < codes.length; i += 30) {
      const miss = codes.slice(i, i + 30).filter((c) => !dev[c]);
      if (!miss.length) continue;
      const f = await E.lib_Device.getByLcscIds(miss, lib);
      (Array.isArray(f) ? f : Object.values(f || {})).forEach((d) => {
        const k = (d.otherProperty && d.otherProperty["Supplier Part"]) || d.supplierId;
        if (!dev[k]) dev[k] = d;
      });
    }
    for (const c of codes.filter((c) => !dev[c])) {
      const s = await E.lib_Device.search(c, lib);
      const d = (s || []).find((x) => x.supplierId === c);
      if (d) dev[c] = d; else P.log.push("no device " + c);
    }
    return codes;
  }

  // Pin offsets per symbol, read once from a temporary copy that is deleted again.
  async function geometry(codes) {
    P.step = "geometry";
    const geo = (window.__geo = window.__geo || {});
    const todo = codes.filter((c) => !geo[c] && window.__dev[c]);
    P.total = todo.length;
    P.n = 0;
    await pool(todo, 6, async (c, k) => {
      const x = 3000 + (k % 12) * 400, y = 3000 + Math.floor(k / 12) * 400, d = window.__dev[c];
      const p = await retry(
        () => E.sch_PrimitiveComponent.create({ libraryUuid: d.libraryUuid, uuid: d.uuid }, x, y),
        "geo " + c
      );
      if (!p) return;
      const pins = await E.sch_PrimitiveComponent.getAllPinsByPrimitiveId(idOf(p));
      geo[c] = pins.map(
        (q) => ({ n: String(q.pinNumber), name: q.pinName, x: q.x - x, y: q.y - y, r: q.rotation })
      );
      await E.sch_PrimitiveComponent.delete([idOf(p)]);
      P.n++;
    });
  }

  // Pins on the top/bottom edge turn right after a riser; the leftmost pin gets the longest riser.
  function riser(p, g, q) {
    const row = g.filter((o) => o.r === q.r && p.pins[o.n]).sort((a, b) => a.x - b.x);
    return row.length > 4 ? 0 : 10 * (row.length - row.indexOf(q));
    // 0 = straight stub with a rotated label
  }

  function cell(ref) {
    const p = design.parts[ref], g = window.__geo[p.code];
    let l = 0, r = 0, t = 0, b = 0;
    for (const q of g) {
      const net = p.pins[q.n], s = net ? len(net) : 10;
      if (q.r === 180) l = Math.max(l, -q.x + s);
      else if (q.r === 0) r = Math.max(r, q.x + s);
      else {
        let h = net ? riser(p, g, q) : 10;
        if (h) r = Math.max(r, q.x + s);
        else {
          h = s;
          r = Math.max(r, q.x + 10);
        }
        l = Math.max(l, -q.x);
        if (q.r === 90) t = Math.max(t, q.y + h); else b = Math.max(b, -q.y + h);
      }
      t = Math.max(t, q.y);
      b = Math.max(b, -q.y);
    }
    const up = (v) => Math.ceil(v / 10) * 10;
    l = up(l + 5);
    r = up(r + 5);
    t = up(t + 20);
    b = up(b + 15);
    return { ref, l, r, t, b, w: l + r, h: t + b };
  }

  // Shelf packing: tall parts open a shelf, small parts are stacked in columns inside it.
  function layoutBlock(refs, maxW) {
    const cells = refs.map(cell);
    const tall = cells.filter((c) => c.h > 80), small = cells.filter((c) => c.h <= 80);
    const out = [], order = tall.concat(small);
    let x = 0, y = 0, shelfH = 0, colX = 0, colW = 0, colY = 0, used = 0, deep = 0;
    const minShelf = tall.length ? 0 : Math.max(120, Math.ceil(small.length / 10) * 45);
    for (const c of order) {
      if (!shelfH) shelfH = Math.max(c.h, minShelf);
      if (colY + c.h > shelfH) {
        colX += colW;
        colY = 0;
        colW = 0;
      }
      if (colX + c.w > maxW) {
        y += deep + 5;
        deep = 0;
        colX = 0;
        colY = 0;
        colW = 0;
        shelfH = Math.max(c.h, c.h > 80 ? 0 : 120);
      }
      out.push({ ref: c.ref, x: colX + c.l, y: y + colY + c.t });
      colY += c.h;
      deep = Math.max(deep, colY);
      colW = Math.max(colW, c.w);
      used = Math.max(used, colX + colW);
    }
    return { items: out, w: used, h: y + deep };
  }

  // Symbol pins and design pins must match one to one, otherwise a net would be lost silently.
  function comparePins() {
    const bad = {};
    for (const [ref, p] of Object.entries(design.parts)) {
      const g = window.__geo[p.code];
      if (!g) {
        bad[p.code] = ref + " no symbol";
        continue;
      }
      const sym = g.map((q) => q.n), des = Object.keys(p.pins);
      const a = sym.filter((n) => !des.includes(n)), b = des.filter((n) => !sym.includes(n));
      if (a.length || b.length || new Set(sym).size !== sym.length)
        bad[p.code] = `${ref} ${p.value} symbol-only[${a}] design-only[${b}] symbol[${g.map((q) => q.n + ":" + q.name)}]`;
    }
    P.pins = bad;
    return Object.keys(bad).length;
  }

  // Each block goes into the highest free rectangle it fits; the title block corner stays empty.
  function planPage(name) {
    let free = [
      { x: LEFT, y: TOP, w: RIGHT - LEFT, h: TOP - 195 },
      { x: LEFT, y: 180, w: 900, h: 155 },
    ];
    const jobs = [], frames = [];
    design.blocks.forEach(([page, title], bi) => {
      if (page !== name) return;
      const refs = Object.keys(design.parts).filter(
        (r) => design.parts[r].block === bi
        && window.__geo[design.parts[r].code]
      );
      free.sort((a, b) => b.y - a.y || a.x - b.x);
      const widest = Math.max(...refs.map((r) => cell(r).w));
      for (const f of free) {
        if (f.w < widest + 20) continue;
        const b = layoutBlock(refs, f.w - 20),
          w = Math.ceil(Math.max(b.w + 20, title.length * 8 + 16) / 10) * 10,
          h = b.h + 30;
        if (h > f.h || w > f.w) continue;
        frames.push([f.x, f.y, w, h, title]);
        b.items.forEach((i) => jobs.push({ ref: i.ref, x: f.x + 10 + i.x, y: f.y - 25 - i.y }));
        free = free.filter((g) => g !== f);
        free.push(
          { x: f.x + w + 15, y: f.y, w: f.w - w - 15, h },
          { x: f.x, y: f.y - h - 15, w: f.w, h: f.h - h - 15 }
        );
        return;
      }
      P.log.push(`NO ROOM ${name}: ${title}`);
    });
    P.log.push(
      `${name}: ${frames.map((f) => `${f[4].slice(0, 14)} ${f[0]},${f[1]} ${f[2]}x${f[3]}`).join(" | ")}`
    );
    return { jobs, frames };
  }

  // x and y are passed explicitly: PrimitivePin.modify flips the sign of y when it is left out.
  async function markNC(jobs) {
    for (const j of jobs) {
      const pins = design.parts[j.ref].pins, open = Object.keys(pins).filter((n) => !pins[n]);
      if (!open.length) continue;
      for (const q of await E.sch_PrimitiveComponent.getAllPinsByPrimitiveId(j.id))
        if (open.includes(String(q.pinNumber)) && !q.noConnected)
          await E.sch_PrimitivePin.modify(q.primitiveId, { x: q.x, y: q.y, noConnected: true });
    }
  }

  async function drawPage(name, pageUuid) {
    P.step = "page " + name;
    await E.dmt_EditorControl.openDocument(pageUuid);
    await sleep(2500);
    const old = (
      await E.sch_PrimitiveComponent.getAll()
    ).filter((c) => c.componentType !== "sheet");
    const oldW = await E.sch_PrimitiveWire.getAll();
    if (old.length || oldW.length) {
      if (!opts.clear) {
        P.log.push(name + " is not empty, skipped");
        return;
      }
      if (oldW.length) await E.sch_PrimitiveWire.delete(oldW.map((w) => w.primitiveId));
      if (old.length) await E.sch_PrimitiveComponent.delete(old.map((c) => c.primitiveId));
      for (const k of ["sch_PrimitiveText", "sch_PrimitiveRectangle"]) {
        const a = await E[k].getAll().catch(() => []);
        if (a && a.length) await E[k].delete(a.map((t) => t.primitiveId));
      }
    }
    const { jobs, frames } = planPage(name);
    P.total = jobs.length;
    P.n = 0;
    await pool(jobs, 6, async (j) => {
      const p = design.parts[j.ref], d = window.__dev[p.code];
      const c = await retry(
        () => E.sch_PrimitiveComponent.create(
          { libraryUuid: d.libraryUuid, uuid: d.uuid },
          j.x,
          j.y
        ),
        "create " + j.ref
      );
      if (!c) return;
      j.id = idOf(c);
      await retry(
        () => E.sch_PrimitiveComponent.modify(j.id, { designator: j.ref, uniqueId: "gge" + j.ref }),
        "designator " + j.ref
      );
      P.n++;
    });
    P.step = "wires " + name;
    await E.sch_SelectControl.clearSelected();
    for (const j of jobs) {
      const p = design.parts[j.ref];
      for (const q of window.__geo[p.code]) {
        const net = p.pins[q.n], px = j.x + q.x, py = j.y + q.y;
        if (!net) continue;
        const s = len(net);
        const dir = q.r === 90 ? 1 : -1,
          vert = q.r === 90 || q.r === 270,
          h = vert ? riser(p, window.__geo[p.code], q) : 0,
          up = dir * h;
        const line = q.r === 180 ? [px - s, py, px, py] : q.r === 0 ? [px, py, px + s, py] : h ? [
          px,
          py,
          px,
          py + up,
          px + s,
          py + up,
        ] : [px, py, px, py + dir * s];
        const w = await retry(
          () => E.sch_PrimitiveWire.create(line, ""),
          `wire ${j.ref}.${q.n} ${net}`
        );
        const at = vert && !h ? [px, dir > 0 ? py + 5 : py - s] : [
          q.r === 180 ? px - s : px + 5,
          py + up,
        ];
        await E.sch_PrimitiveAttribute.createNetLabel(at[0], at[1], net);
        const l = w && (
          await E.sch_PrimitiveAttribute.getAll(idOf(w))
        ).find((a) => a.key === "Name" && a.value === net);
        if (!l) P.log.push(`MISSING ${j.ref}.${q.n} ${net}`);
        else if (vert && !h) await E.sch_PrimitiveAttribute.modify(l.primitiveId, { rotation: 90 });
        P.wires = (P.wires || 0) + 1;
      }
    }
    for (const [fx, fy, fw, fh, title] of frames) {
      await retry(
        async () => (await E.sch_PrimitiveRectangle.create(fx, fy, fw, fh)) || true,
        "frame " + title
      );
      await retry(
        async () => (
          await E.sch_PrimitiveText.create(fx + 8, fy - 14, title, 0, "#0000AA", null, 12, true)
        ) || true,
        "text " + title
      );
    }
    (window.__jobs = window.__jobs || {})[name] = jobs;
    await markNC(jobs);
    await E.sch_SelectControl.clearSelected();
    await E.sch_Document.save();
  }

  window.__markNC = async () => {
    for (const [name, uuid] of opts.pages) {
      P.step = "nc " + name;
      await E.dmt_EditorControl.openDocument(uuid);
      await sleep(1500);
      await markNC(window.__jobs[name]);
      await E.sch_Document.save();
    }
    P.step = "nc finished";
    P.done = true;
  };
  if (opts.none) return;

  (async () => {
    try {
      await geometry(await devices());
      const bad = comparePins();
      if (opts.dry || (bad && !opts.force)) opts.pages.forEach(([name]) => planPage(name));
      else for (const [name, uuid] of opts.pages) await drawPage(name, uuid);
      P.step = "finished";
      P.done = true;
    } catch (e) {
      P.step = "FAILED " + e.message;
      P.done = true;
    }
  })();
};
