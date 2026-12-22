// Copper work on the PCB inside EasyEDA Pro: isolation check, planes, barriers, routing and the
// final verification.
window.__router = {
  inside: (x, y, r) => x > r[0] && x < r[2] && y > r[1] && y < r[3],
  areaOf(x, y) {
    for (const [name, r] of Object.entries(window.__route.areas))
      if (this.inside(x, y, r)) return name;
    return "LOGIC";
  },
  // every pad of the board with its real position, copper box and domain
  async pads() {
    const out = [];
    for (const c of await window.E.pcb_PrimitiveComponent.getAll())
      for (const p of await window.E.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) {
        const s = p.pad || [],
          a = ((p.rotation || 0) * Math.PI) / 180,
          w = +s[1] || 40,
          h = +s[2] || w;
        const hw = (Math.abs(w * Math.cos(a)) + Math.abs(h * Math.sin(a))) / 2,
          hh = (Math.abs(w * Math.sin(a)) + Math.abs(h * Math.cos(a))) / 2;
        out.push({
          ref: c.designator, n: p.padNumber, net: p.net
            || "", x: p.x, y: p.y, layer: p.layer, hw, hh, dom: window.__route.domains[p.net]
            || (p.net === "PE" ? "PE" : "")
        });
      }
    return out;
  },
};
// pads that lie in the wrong area, and the smallest copper distance between two domains
window.__router.isolation = async function () {
  const P = (await this.pads()).filter((p) => p.dom), wrong = [], gap = {};
  for (const p of P) {
    const a = this.areaOf(p.x, p.y);
    if (p.dom !== "PE" && p.dom !== "RLY" && a !== p.dom)
      wrong.push(`${p.ref}.${p.n}(${p.net}) at ${Math.round(p.x)},${Math.round(p.y)} is in ${a}`);
  }
  for (let i = 0; i < P.length; i++) for (let j = i + 1; j < P.length; j++) {
    const a = P[i], b = P[j];
    if (a.dom === b.dom) continue;
    const dx = Math.max(0, Math.abs(a.x - b.x) - a.hw - b.hw),
      dy = Math.max(0, Math.abs(a.y - b.y) - a.hh - b.hh),
      g = Math.hypot(dx, dy),
      k = [a.dom, b.dom].sort().join("-");
    if (g < 400) {
      (gap[k] = gap[k] || []).push([Math.round(g), `${a.ref}.${a.n}/${b.ref}.${b.n}`]);
    }
  }
  for (const k in gap)
    gap[k] = gap[k].sort((p, q) => p[0] - q[0]).slice(0, 5).map((v) => v.join(" "));
  return { wrong, gap };
};
// bounding box of the pads of each net in `names`
window.__router.boxes = async function (names) {
  const P = await this.pads();
  return names.map((n) => {
    const q = P.filter((p) => p.net === n);
    return `${n} ${q.length}: ${[Math.min(...q.map((p) => p.x - p.hw)), Math.min(...q.map((p) => p.y - p.hh)), Math.max(...q.map((p) => p.x + p.hw)), Math.max(...q.map((p) => p.y + p.hh))].map(Math.round)}`;
  });
};
// rules, barriers, PE ring and copper areas; removes only what an earlier run made (locked regions,
// pours named P_...)
window.__router.prepare = async function () {
  const E = window.E,
    R = window.__route,
    log = [],
    poly = (pts) => E.pcb_MathPolygon.createPolygon(
      [pts[0][0], pts[0][1], "L", ...pts.slice(1).flat(), pts[0][0], pts[0][1]]
    );
  const old = [
    ...(await E.pcb_PrimitiveRegion.getAll()).filter((r) => r.primitiveLock),
    ...(await E.pcb_PrimitivePour.getAll()).filter((p) => /^P_/.test(p.pourName || ""))
  ];
  for (const o of old)
    await (o.pourName ? E.pcb_PrimitivePour : E.pcb_PrimitiveRegion).delete(o.primitiveId);
  log.push(`removed ${old.length}`);
  for (const [name, [x0, y0, x1, y1]] of Object.entries(R.barriers)) for (const layer of [1, 2]) {
    const lo = layer === 2 && y0 === 0 ? R.edge : y0,
      hi = layer === 2 && x1 === R.w ? R.w - R.edge : x1,
      le = layer === 2 && x0 === 0 ? R.edge : x0;
    const r = await E.pcb_PrimitiveRegion.create(
      layer,
      poly([[le, lo], [hi, lo], [hi, y1], [le, y1]]),
      [5],
      `BAR_${name}_${layer}`,
      1,
      true
    ).catch((e) => "ERR " + e.message);
    if (!r || typeof r === "string") log.push(`${name} ${r}`);
  }
  const q = (await this.pads()).filter((p) => /^RLY_[AB]$/.test(p.net)),
    b = [
      Math.min(...q.map((p) => p.x - p.hw)) - 30,
      Math.min(...q.map((p) => p.y - p.hh)) - 30,
      Math.max(...q.map((p) => p.x + p.hw)) + 30,
      Math.max(...q.map((p) => p.y + p.hh)) + 30,
    ];
  for (const layer of [1, 2, 15, 16]) {
    const r = await E.pcb_PrimitiveRegion.create(
      layer,
      poly([[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]]]),
      [7],
      `RLY_${layer}`,
      1,
      true
    ).catch((e) => "ERR " + e.message);
    if (!r || typeof r === "string") log.push(`relay ${r}`);
  }
  const ring = R.pe_ring,
    lines = (
      await E.pcb_PrimitiveLine.getAll("PE", ring.layer).catch(() => [])
    ).filter((l) => l.lineWidth === ring.width && l.primitiveLock);
  if (!lines.length) for (let i = 1; i < ring.points.length; i++)
    await E.pcb_PrimitiveLine.create(
      "PE",
      ring.layer,
      ...ring.points[i - 1],
      ...ring.points[i],
      ring.width,
      true
    );
  for (const [i, p] of R.pours.entries()) {
    const r = await E.pcb_PrimitivePour.create(
      p.net,
      p.layer,
      poly(p.poly),
      "solid",
      false,
      `P_${p.net}_${p.layer}`,
      p.prio + i / 1000 > 5 ? 10 + i : p.prio,
      8,
      false
    ).catch((e) => "ERR " + e.message);
    if (!r || typeof r === "string") log.push(`pour ${p.net} ${p.layer} ${r}`);
  }
  const pad = Object.fromEntries((await this.pads()).map((p) => [`${p.ref}.${p.n}`, p]));
  for (const [i, [net, refs, m]] of (R.local || []).entries()) {
    const q = refs.map((k) => pad[k]);
    if (q.some((k) => !k || k.net !== net)) {
      log.push(`local ${net} ${refs} wrong pads`);
      continue;
    }
    const x0 = Math.min(...q.map((k) => k.x - k.hw)) - m[0],
      y0 = Math.min(...q.map((k) => k.y - k.hh)) - m[1],
      x1 = Math.max(...q.map((k) => k.x + k.hw)) + m[2],
      y1 = Math.max(...q.map((k) => k.y + k.hh)) + m[3];
    await E.pcb_PrimitivePour.create(
      net,
      1,
      poly([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]),
      "solid",
      false,
      `P_LOCAL${i}_${net}`,
      1,
      8,
      false
    );
  }
  log.push((await this.order()).join(" "));
  for (const [name, [a, c]] of Object.entries(R.pairs))
    if (!(await E.pcb_Drc.getAllDifferentialPairs()).some((d) => d.name === name))
      await E.pcb_Drc.createDifferentialPair(name, a, c);
  log.push(
    `regions ${(await E.pcb_PrimitiveRegion.getAll()).length} pours ${(await E.pcb_PrimitivePour.getAll()).length} PE lines ${(await E.pcb_PrimitiveLine.getAll("PE")).length} relay ${b.map(Math.round)}`
  );
  return log;
};
// what is still open: counts tracks and vias, runs the DRC and groups its findings
window.__router.check = async function () {
  const E = window.E, res = await E.pcb_Drc.check(true, false, true), groups = {};
  const walk = (o, path) => {
    if (Array.isArray(o)) return o.forEach((v) => walk(v, path));
    if (o && typeof o === "object") {
      if (Array.isArray(o.list))
        return walk(o.list, [...path, o.name || o.title || o.type || ""].filter(Boolean));
      const k = [
        ...path,
        o.errorType || o.ruleTypeName || o.ruleName || o.type || o.rule || "",
      ].filter(Boolean).join(" / ");
      (groups[k] = groups[k] || []).push(o);
    }
  };
  walk(res, []);
  window.__drcRaw = res;
  window.__drcGroups = groups;
  return {
    lines: (await E.pcb_PrimitiveLine.getAll()).length,
    vias: (await E.pcb_PrimitiveVia.getAll()).length,
    groups: Object.fromEntries(Object.entries(groups).map(([k, v]) => [k, v.length])),
  };
};
// independent of the DRC: copper of one domain inside another area, distance between domains, and
// the width of the power tracks
window.__router.audit = async function () {
  const E = window.E,
    R = window.__route,
    dom = (n) => (n === "PE" ? "PE" : R.domains[n] || ""),
    stray = [],
    near = {},
    width = {},
    items = [];
  const add = (net, layer, x1, y1, x2, y2, hw, what) => {
    if (net) items.push({ net, d: dom(net), layer, x1, y1, x2, y2, hw, what });
  };
  for (const l of await E.pcb_PrimitiveLine.getAll()) {
    if (![1, 2, 15, 16].includes(l.layer)) continue;
    add(l.net, l.layer, l.startX, l.startY, l.endX, l.endY, l.lineWidth / 2, "track");
    const len = Math.hypot(l.endX - l.startX, l.endY - l.startY),
      w = (width[l.net] = width[l.net] || {}),
      k = Math.round(l.lineWidth);
    w[k] = (w[k] || 0) + len;
  }
  for (const v of await E.pcb_PrimitiveVia.getAll())
    add(v.net, 0, v.x, v.y, v.x, v.y, v.diameter / 2, "via");
  for (const p of await this.pads())
    add(
      p.net,
      p.layer === 12 ? 0 : p.layer,
      p.x,
      p.y,
      p.x,
      p.y,
      Math.min(p.hw, p.hh),
      `${p.ref}.${p.n}`
    );
  for (const i of items) {
    if (["PE", "RLY", ""].includes(i.d)) continue;
    for (const [x, y] of [[i.x1, i.y1], [i.x2, i.y2], [(i.x1 + i.x2) / 2, (i.y1 + i.y2) / 2]])
      if (this.areaOf(x, y) !== i.d) {
        stray.push(`${i.net} ${i.what} ${Math.round(x)},${Math.round(y)}`);
        break;
      }
  }
  const pt = (px, py, s) => {
    const dx = s.x2 - s.x1,
      dy = s.y2 - s.y1,
      q = dx * dx + dy * dy,
      t = q ? Math.max(0, Math.min(1, ((px - s.x1) * dx + (py - s.y1) * dy) / q)) : 0;
    return Math.hypot(s.x1 + t * dx - px, s.y1 + t * dy - py);
  };
  const cell = 200, grid = new Map();
  const cells = (i, m) => {
    const o = [];
    for (
      let c = Math.floor((Math.min(i.x1, i.x2) - m) / cell);
      c <= Math.floor((Math.max(i.x1, i.x2) + m) / cell);
      c++
    ) for (
      let r = Math.floor((Math.min(i.y1, i.y2) - m) / cell);
      r <= Math.floor((Math.max(i.y1, i.y2) + m) / cell);
      r++
    ) o.push(c * 1000 + r);
    return o;
  };
  items.forEach(
    (i, n) => cells(i, 0).forEach((c) => {
      if (!grid.has(c)) grid.set(c, []);
      grid.get(c).push(n);
    })
  );
  items.forEach((a, n) => {
    const seen = new Set();
    for (const c of cells(a, 150)) for (const m of grid.get(c) || []) {
      const b = items[m];
      if (
        m <= n
        || seen.has(m)
        || a.d === b.d
        || !a.d
        || !b.d
        || (a.layer && b.layer && a.layer !== b.layer)
      ) continue;
      seen.add(m);
      const g = Math.min(
        pt(a.x1, a.y1, b),
        pt(a.x2, a.y2, b),
        pt(b.x1, b.y1, a),
        pt(b.x2, b.y2, a)
      ) - a.hw - b.hw,
        k = [a.d, b.d].sort().join("-");
      if (!near[k] || g < near[k][0])
        near[k] = [
          Math.round(g),
          `${a.net} ${a.what} / ${b.net} ${b.what} at ${Math.round(a.x1)},${Math.round(a.y1)}`,
        ];
    }
  });
  return { stray, near, width };
};
// Runs the built-in router. The board model it receives is corrected first: layer order
// top-inner-bottom, real plane outlines on the
// inner layers, and protective earth copper (routed before by earth()) shown wider by the extra
// distance it needs.
window.__router.start = async function () {
  const R = window.__route,
    base = R.engine.rules.clearance,
    extra = R.pe_gap - base,
    cfg = JSON.parse(JSON.stringify(R.engine));
  if (!window.__origPost) window.__origPost = Worker.prototype.postMessage;
  Worker.prototype.postMessage = function (m, ...a) {
    if (m && m.type === "run" && m.board && m.config && m.config.classes) {
      const b = m.board, order = [1, 15, 16, 2];
      b.layers.sort((x, y) => order.indexOf(x.id) - order.indexOf(y.id));
      const first = (n) => (/^GND/.test(typeof n === "string" ? n : n.name) ? 0 : 1);
      // ground pins get their via before the other supplies
      b.nets.sort((x, y) => first(x) - first(y));
      for (const l of b.layers) if (l.id === 15 || l.id === 16) l.type = "PLANE";
      b.planes = R.pours.filter((p) => p.layer === 15 || p.layer === 16).map(
        (p) => ({ layer: p.layer, net: p.net, poly: p.poly })
      );
      for (const t of b.tracks) if (t.net === "PE") t.w += 2 * extra;
      // the USB shell sits closer to its own signal pins than pe_gap, so it keeps its real size
      for (const q of b.pads) if (q.net === "PE" && !(q.x > 6600 && q.y < 800)) {
        q.w += 2 * extra;
        q.h += 2 * extra;
      }
      window.__board = b;
      window.__rlog = [];
      for (const v of b.vias)
        if (v.net === "PE") for (const k of ["d", "diameter"]) if (v[k]) v[k] += 2 * extra;
      this.addEventListener(
        "message",
        (e) => { if (e.data && e.data.type === "log") window.__rlog.push(...e.data.lines); }
      );
      Worker.prototype.postMessage = window.__origPost;
    }
    return window.__origPost.call(this, m, ...a);
  };
  window.__t0 = Date.now();
  window.__extra = 2 * extra;
  window.__job = await window.E.pcb_Document.startUltraFastAutoRouting(
    { existingPrimitiveMode: "keep", engineConfig: cfg }
  );
  return window.__job;
};
window.__router.state = async function (seconds) {
  const end = Date.now() + seconds * 1000;
  let s;
  do {
    s = await Promise.race(
      [
        window.E.pcb_Document.getAutoJobStatus(window.__job.jobId),
        window.zz(4000).then(() => ({ state: "running", progress: "?" })),
      ]
    );
    if (!/running|pending|queued/.test(s.state)) break;
    await window.zz(1500);
  } while (Date.now() < end);
  return `${Math.round((Date.now() - window.__t0) / 1000)} s ${s.state} ${s.progress} ${s.error ? s.error.message : ""}`;
};
// after routing: more vias at the high current pins, fresh copper areas
window.__router.finish = async function () {
  const E = window.E, R = window.__route, log = [], items = [];
  for (const l of await E.pcb_PrimitiveLine.getAll())
    items.push([l.net, l.layer, l.startX, l.startY, l.endX, l.endY, l.lineWidth / 2]);
  for (const v of await E.pcb_PrimitiveVia.getAll())
    items.push([v.net, 0, v.x, v.y, v.x, v.y, v.diameter / 2, 1]);
  const pads = await this.pads(), pad = Object.fromEntries(pads.map((p) => [`${p.ref}.${p.n}`, p]));
  const seg = (px, py, s) => {
    const dx = s[4] - s[2],
      dy = s[5] - s[3],
      q = dx * dx + dy * dy,
      t = q ? Math.max(0, Math.min(1, ((px - s[2]) * dx + (py - s[3]) * dy) / q)) : 0;
    return Math.hypot(s[2] + t * dx - px, s[3] + t * dy - py) - s[6];
  };
  const toPad = (x, y, p) => Math.hypot(
    Math.max(0, Math.abs(x - p.x) - p.hw),
    Math.max(0, Math.abs(y - p.y) - p.hh)
  );
  const inBar = (x, y) => Object.values(R.barriers).some(
    (b) => x > b[0] - 14
    && x < b[2] + 14
    && y > b[1] - 14
    && y < b[3] + 14
  );
  const free = (x, y, net) => !inBar(x, y) && items.every(
    (s) => (
      s[0] === net ? !s[7]
      || Math.hypot(x - s[2], y - s[3]) >= 32 : seg(x, y, s) >= 12 + (s[0] === "PE" ? R.pe_gap : 8)
    )
  ) && pads.every(
    (p) => toPad(x, y, p) >= (p.net === net ? 14 : 12 + (p.net === "PE" ? R.pe_gap : 8))
  );
  const clear = (a, b, net, hw) => {
    for (let t = 0; t <= 1; t += 0.05) {
      const x = a[0] + t * (b[0] - a[0]), y = a[1] + t * (b[1] - a[1]);
      if (
        !items.every((s) => s[0] === net || s[1] === 2 || seg(x, y, s) >= hw + 8)
        || !pads.every((p) => p.net === net || toPad(x, y, p) >= hw + 8)
      ) return false;
    }
    return true;
  };
  for (const [net, key, count, radius] of R.stitch) {
    const p = pad[key], found = [], hw = Math.max(5, Math.min(12, Math.min(p.hw, p.hh)));
    const spots = [];
    for (let x = -radius; x <= radius; x += 8) for (let y = -radius; y <= radius; y += 8)
      spots.push(
        [Math.max(0, Math.abs(x) - p.hw) + Math.max(0, Math.abs(y) - p.hh), p.x + x, p.y + y]
      );
    spots.sort((a, b) => a[0] - b[0]);
    for (const [, x, y] of spots) {
      if (found.length >= count) break;
      if (!free(x, y, net) || !clear([p.x, p.y], [x, y], net, hw)) continue;
      const via = await E.pcb_PrimitiveVia.create(net, x, y, 12, 24).catch(
        (e) => { log.push(`via ${key} ${e.message}`); }
      );
      if (!via) break;
      await E.pcb_PrimitiveLine.create(net, 1, p.x, p.y, x, y, 2 * hw, false);
      items.push([net, 0, x, y, x, y, 12, 1], [net, 1, p.x, p.y, x, y, hw]);
      found.push(1);
    }
    log.push(`${key} +${found.length}/${count}`);
  }
  for (const [key, count] of Object.entries(R.thermal)) {
    const p = pad[key];
    let n = items.filter(
      (s) => s[7]
      && s[0] === p.net
      && Math.abs(s[2] - p.x) < p.hw
      && Math.abs(s[3] - p.y) < p.hh
    ).length;
    const had = n;
    for (let y = p.y - p.hh + 14; y <= p.y + p.hh - 14 && n < count; y += 4)
      for (let x = p.x - p.hw + 14; x <= p.x + p.hw - 14 && n < count; x += 4) {
        if (
          !items.every(
            (s) => (
              s[0] === p.net ? !s[7]
              || Math.hypot(x - s[2], y - s[3]) >= 34 : seg(x, y, s) >= 20
            )
          )
        ) continue;
        await E.pcb_PrimitiveVia.create(p.net, x, y, 12, 24);
        items.push([p.net, 0, x, y, x, y, 12, 1]);
        n++;
      }
    log.push(`${key} thermal ${had}->${n}`);
  }
  await E.pcb_PrimitivePour.rebuildAllCopperRegions();
  return log;
};
// rules used by the DRC: wide spacing around protective earth, length tolerance that 100BASE-TX and
// full speed USB really need
window.__router.rules = async function () {
  const E = window.E,
    cur = await E.pcb_Drc.getCurrentRuleConfiguration(),
    c = JSON.parse(JSON.stringify(cur.config || cur)),
    gap = window.__route.pe_gap * 0.0254;
  c.Physics["Differential Pair"].differentialPair.form.differentailPairLenTolerMax = 5.08;
  const pe = JSON.parse(JSON.stringify(c.Spacing["Safe Spacing"].copperThickness1oz));
  Object.assign(pe, { editName: "PE_surge", isSetDefault: false });
  // rows/columns: 0 track, 1 SMD pad, 2 through-hole pad, 3-4 test points, 5 via, 6 fill, 7 copper
  // area, then slot, line, text, outline, hole.
  // Only copper gets the wide distance. Through-hole pads keep the normal one because the USB and
  // RJ45 shells sit close to their own pins;
  // the router and audit() still hold pe_gap around the PE screw terminals.
  for (const t of Object.values(pe.tables))
    t.content = t.content.map(
      (r, i) => r.map(
        (v, j) => (i === 7 || (i < 7 && i !== 2 && j !== 2) ? Math.max(v, gap - 0.002) : v)
      )
    );
  c.Spacing["Safe Spacing"].PE_surge = pe;
  const ok = await E.pcb_Drc.overwriteCurrentRuleConfiguration(c),
    rules = await E.pcb_Drc.getNetRules();
  for (const r of rules) if (r.type === "net" && r.name === "PE") r["Safe Spacing"] = "PE_surge";
  const ok2 = await E.pcb_Drc.overwriteNetRules(rules);
  return `${ok} ${ok2} ${JSON.stringify((await E.pcb_Drc.getNetRules()).find((r) => r.name === "PE")).slice(0, 80)}`;
};
// Protective earth is routed first, on an empty board: shortest path (two layers, 10 mil grid) from
// every PE pad to the ring,
// pe_gap away from all other pads and outside of the barriers. The tracks are locked so that a
// rerun can recognise them.
window.__router.earth = async function () {
  const E = window.E,
    R = window.__route,
    S = 10,
    nx = Math.floor(R.w / S) + 1,
    ny = Math.floor(R.h / S) + 1,
    log = [];
  for (const v of await E.pcb_PrimitiveVia.getAll("PE"))
    await E.pcb_PrimitiveVia.delete(v.primitiveId);
  for (const l of await E.pcb_PrimitiveLine.getAll("PE"))
    if (l.lineWidth !== R.pe_ring.width) await E.pcb_PrimitiveLine.delete(l.primitiveId);
  const pads = await this.pads(),
    own = pads.filter((p) => p.net === "PE"),
    other = pads.filter((p) => p.net !== "PE");
  const shell = (p) => p.x > 5800 && p.y < 800;
  // signal pins of the RJ45 and USB jacks are close to their shells by design
  const block = (half, via) => {
    // cells where a track (or via) of this half width would come too close
    const g = [new Uint8Array(nx * ny), new Uint8Array(nx * ny)];
    const fill = (k, x0, y0, x1, y1) => {
      for (let i = Math.max(0, Math.ceil(x0 / S)); i <= Math.min(nx - 1, Math.floor(x1 / S)); i++)
        for (let j = Math.max(0, Math.ceil(y0 / S)); j <= Math.min(ny - 1, Math.floor(y1 / S)); j++)
          g[k][j * nx + i] = 1;
    };
    for (const p of other) {
      const m = half + (shell(p) ? 8 : R.pe_gap) + 1;
      for (const k of [0, 1]) if (via || p.layer === 12 || p.layer === k + 1)
        fill(k, p.x - p.hw - m, p.y - p.hh - m, p.x + p.hw + m, p.y + p.hh + m);
    }
    for (const [x0, y0, x1, y1] of Object.values(R.barriers)) {
      fill(0, x0 - half, y0 - half, x1 + half, y1 + half);
      fill(
        1,
        x0 - half,
        Math.max(y0, y0 ? 0 : R.edge) - half,
        x1 === R.w ? R.w - R.edge + half : x1 + half,
        y1 + half
      );
    }
    for (const [x, y] of window.__layout.holes)
      for (const k of [0, 1]) fill(k, x - 78 - half, y - 78 - half, x + 78 + half, y + 78 + half);
    return g;
  };
  const vias = block(12, true), done = [new Uint8Array(nx * ny), new Uint8Array(nx * ny)];
  const mark = (k, xa, ya, xb, yb) => {
    const n = Math.max(1, Math.ceil(Math.hypot(xb - xa, yb - ya) / 5));
    for (let t = 0; t <= n; t++)
      done[k][Math.round((ya + ((yb - ya) * t) / n) / S) * nx + Math.round((xa + ((xb - xa) * t) / n) / S)] = 1;
  };
  const ring = R.pe_ring.points;
  for (let i = 1; i < ring.length; i++) mark(1, ...ring[i - 1], ...ring[i]);
  const width = [[40, block(20)], [24, block(12)], [16, block(8)]];
  own.sort((a, b) => Math.min(a.x, a.y, R.w - a.x) - Math.min(b.x, b.y, R.w - b.x));
  for (const p of own) {
    let ok = false;
    for (const [w, g] of width) {
      const n = nx * ny,
        dist = new Float64Array(2 * n).fill(Infinity),
        prev = new Int32Array(2 * n).fill(-1),
        heap = [];
      const push = (d, v) => {
        let i = heap.length;
        heap.push([d, v]);
        while (i && heap[(i - 1) >> 1][0] > d) {
          heap[i] = heap[(i - 1) >> 1];
          i = (i - 1) >> 1;
        }
        heap[i] = [d, v];
      };
      const pop = () => {
        const top = heap[0], last = heap.pop();
        if (heap.length) {
          let i = 0;
          for (;;) {
            let c = 2 * i + 1;
            if (c >= heap.length) break;
            if (c + 1 < heap.length && heap[c + 1][0] < heap[c][0]) c++;
            if (heap[c][0] >= last[0]) break;
            heap[i] = heap[c];
            i = c;
          }
          heap[i] = last;
        }
        return top;
      };
      const inPad = (x, y) => Math.abs(x - p.x) <= p.hw && Math.abs(y - p.y) <= p.hh;
      for (const k of p.layer === 12 ? [0, 1] : [0]) {
        const v = k * n + Math.round(p.y / S) * nx + Math.round(p.x / S);
        dist[v] = 0;
        push(0, v);
      }
      let end = -1;
      while (heap.length) {
        const [d, v] = pop();
        if (d > dist[v]) continue;
        const k = v >= n ? 1 : 0, c = v - k * n, i = c % nx, j = (c / nx) | 0;
        if (done[k][c]) {
          end = v;
          break;
        }
        for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
          const x = i + a, y = j + b;
          if (x < 2 || y < 2 || x >= nx - 2 || y >= ny - 2) continue;
          const u = y * nx + x;
          if (g[k][u] && !done[k][u] && !inPad(x * S, y * S)) continue;
          const e = d + S * Math.hypot(a, b) * (k ? 1 : 1.3);
          if (e < dist[k * n + u]) {
            dist[k * n + u] = e;
            prev[k * n + u] = v;
            push(e, k * n + u);
          }
        }
        const o = (1 - k) * n + c;
        if (
          !vias[0][c]
          && !vias[1][c]
          && !own.some(
            (q) => Math.abs(i * S - q.x) < q.hw + 14
            && Math.abs(j * S - q.y) < q.hh + 14
          )
          && d + 150 < dist[o]
        ) {
          dist[o] = d + 150;
          prev[o] = v;
          push(d + 150, o);
        }
      }
      if (end < 0) continue;
      const path = [];
      for (let v = end; v >= 0; v = prev[v])
        path.push([v >= n ? 1 : 0, ((v % n) % nx) * S, (((v % n) / nx) | 0) * S]);
      const last = path[path.length - 1];
      last[1] = p.x;
      last[2] = p.y;
      let from = path[0];
      for (let q = 1; q < path.length; q++) {
        const a = path[q], z = path[q + 1];
        if (a[0] !== path[q - 1][0]) {
          await E.pcb_PrimitiveVia.create("PE", a[1], a[2], 12, 24);
          from = a;
          continue;
        }
        const straight = z && z[0] === a[0] && q
          + 1 < path.length - 1
            && Math.sign(z[1] - a[1]) === Math.sign(a[1] - path[q - 1][1])
            && Math.sign(z[2] - a[2]) === Math.sign(a[2] - path[q - 1][2])
            && q > 1;
        if (straight) continue;
        await E.pcb_PrimitiveLine.create("PE", a[0] + 1, from[1], from[2], a[1], a[2], w, true);
        mark(a[0], from[1], from[2], a[1], a[2]);
        from = a;
      }
      log.push(`${p.ref}.${p.n} ${w}mil ${Math.round(dist[end])}`);
      ok = true;
      break;
    }
    if (!ok) log.push(`${p.ref}.${p.n} NO PATH`);
  }
  return log;
};
// silkscreen: terminal names on the bottom side, board name on the top side (locked, so that a
// rerun replaces them)
window.__router.silk = async function (font) {
  const E = window.E, R = window.__route, pads = await this.pads(), log = [];
  for (const t of await E.pcb_PrimitiveString.getAll())
    if (t.primitiveLock) await E.pcb_PrimitiveString.delete(t.primitiveId);
  const put = async (layer, x, y, text, size, rot) => {
    const r = await E.pcb_PrimitiveString.create(
      layer, x, y, text, font || "default", size, size / 7, 5, rot, false, 0, layer === 4, true
    ).catch((e) => "ERR " + e.message);
    if (!r || typeof r === "string") log.push(`${text} ${r}`);
  };
  for (const [ref, text] of Object.entries(R.labels)) {
    const names = text.split(" "),
      q = names.map((_, i) => pads.find((p) => p.ref === ref && p.n === String(i + 1))),
      up = q[0].y > R.h / 2,
      s = up ? 1 : -1;
    for (const [i, p] of q.entries()) await put(4, p.x, p.y - s * (p.hh + 85), names[i], 45, 90);
    await put(
      4,
      (q[0].x + q[q.length - 1].x) / 2,
      q[0].y - s * (q[0].hh + 200),
      R.groups[ref],
      50,
      0
    );
  }
  for (const [i, t] of R.title.lines.entries())
    await put(3, R.title.x, R.title.y - i * 95, t, i ? 55 : 75, 0);
  return log;
};
// removes the routing of some nets, or all routing except protective earth
window.__router.clear = async function (nets) {
  const E = window.E;
  const vias = (await E.pcb_PrimitiveVia.getAll()).filter(
    (v) => (nets ? nets.includes(v.net) : v.net !== "PE")
  ).map((v) => v.primitiveId);
  for (let i = 0; i < vias.length; i += 300)
    await E.pcb_PrimitiveVia.delete(vias.slice(i, i + 300));
  for (let k = 0; k < 30; k++) {
    const ids = (await E.pcb_PrimitiveLine.getAll()).filter(
      (l) => (nets ? nets.includes(l.net) : l.net && l.net !== "PE")
    ).map((l) => l.primitiveId);
    if (!ids.length) break;
    for (let i = 0; i < ids.length; i += 400)
      await E.pcb_PrimitiveLine.delete(ids.slice(i, i + 400));
    await window.zz(500);
  }
  return `${(await E.pcb_PrimitiveLine.getAll()).length} lines, ${(await E.pcb_PrimitiveVia.getAll()).length} vias left`;
};
// EasyEDA renumbers priorities while areas are created; the big ground area has to be filled after
// the small high current areas.
window.__router.order = async function () {
  const E = window.E,
    all = (await E.pcb_PrimitivePour.getAll()).filter((p) => p.layer === 1),
    log = [];
  const local = all.filter((p) => /^P_LOCAL/.test(p.pourName || "")),
    big = all.filter((p) => !/^P_LOCAL/.test(p.pourName || ""));
  for (const [i, p] of [...local, ...big].entries())
    await E.pcb_PrimitivePour.modify(p.primitiveId, { pourPriority: i + 1 }).catch(
      (e) => log.push(`${p.pourName} ${e.message}`)
    );
  for (const p of (await E.pcb_PrimitivePour.getAll()).filter((q) => q.layer === 1))
    log.push(`${p.pourName}:${p.pourPriority}`);
  return log;
};
// Empty pockets of the GND area on the outer layers: places where copper is allowed but the fill
// was dropped because nothing ties it to
// ground. Works on a picture of the real fill (4 mil per pixel). apply = true puts vias there. The
// surroundings of the RJ45 and USB
// shells stay empty on purpose.
window.__router.pockets = async function (apply, keepOut = [[5717, 0, 7110, 660]]) {
  const E = window.E,
    R = window.__route,
    S = 4,
    W = Math.ceil(R.w / S),
    H = Math.ceil(R.h / S),
    N = W * H,
    net = "GND",
    log = [];
  const lines = await E.pcb_PrimitiveLine.getAll(),
    vias = await E.pcb_PrimitiveVia.getAll(),
    pads = await this.pads();
  const pours = await E.pcb_PrimitivePour.getAll(), poured = await E.pcb_PrimitivePoured.getAll();
  const draw = (f) => {
    const c = document.createElement("canvas");
    c.width = W;
    c.height = H;
    const g = c.getContext("2d", { willReadFrequently: true });
    g.scale(1 / S, 1 / S);
    g.lineCap = "round";
    g.lineJoin = "round";
    f(g);
    const d = g.getImageData(0, 0, W, H).data, o = new Uint8Array(N);
    for (let i = 0; i < N; i++) o[i] = d[4 * i + 3] > 127 ? 1 : 0;
    return o;
  };
  const disc = (g, x, y, r) => {
    g.beginPath();
    g.arc(x, y, r, 0, 7);
    g.fill();
  };
  const outline = (g, a) => {
    // EasyEDA contour in 10 mil units: x y L x y ... ARC sweep x y ...
    let x = a[0] * 10, y = a[1] * 10, m = "L";
    g.moveTo(x, y);
    for (let i = 2; i < a.length;) {
      if (typeof a[i] === "string") {
        m = a[i++];
        continue;
      }
      if (m === "L") {
        x = a[i] * 10;
        y = a[i + 1] * 10;
        i += 2;
        g.lineTo(x, y);
        continue;
      }
      const t = (a[i] * Math.PI) / 180, ex = a[i + 1] * 10, ey = a[i + 2] * 10;
      i += 3;
      const k = Math.tan(t / 2),
        cx = (x + ex) / 2 - (ey - y) / (2 * k),
        cy = (y + ey) / 2 + (ex - x) / (2 * k),
        r = Math.hypot(x - cx, y - cy),
        s = Math.atan2(y - cy, x - cx),
        n = Math.max(2, Math.ceil(Math.abs(t) / 0.3));
      if (isFinite(cx) && r < 1e5) for (let q = 1; q < n; q++)
        g.lineTo(cx + r * Math.cos(s + (t * q) / n), cy + r * Math.sin(s + (t * q) / n));
      x = ex;
      y = ey;
      g.lineTo(x, y);
    }
    g.closePath();
  };
  const relay = pads.filter((p) => /^RLY_[AB]$/.test(p.net)),
    rb = [
      Math.min(...relay.map((p) => p.x - p.hw)) - 30,
      Math.min(...relay.map((p) => p.y - p.hh)) - 30,
      Math.max(...relay.map((p) => p.x + p.hw)) + 30,
      Math.max(...relay.map((p) => p.y + p.hh)) + 30,
    ];
  const local = pours.filter((p) => /^P_LOCAL/.test(p.pourName || "")).map((p) => p.primitiveId);
  // copper of other nets, wider by m (m + 17 around protective earth); own ground items only when a
  // via must keep away from them
  const others = (g, layer, m, own) => {
    for (const l of lines)
      if ([1, 2].includes(l.layer) && l.net !== net && (!layer || l.layer === layer)) {
        g.lineWidth = l.lineWidth + 2 * (m + (l.net === "PE" ? 17 : 0));
        g.beginPath();
        g.moveTo(l.startX, l.startY);
        g.lineTo(l.endX, l.endY);
        g.stroke();
      }
    for (const v of vias)
      if (v.net !== net) disc(g, v.x, v.y, v.diameter / 2 + m + (v.net === "PE" ? 17 : 0));
    else if (own) disc(g, v.x, v.y, 40);
    for (const p of pads) if (!layer || p.layer === 12 || p.layer === layer) {
      const q = p.net === net ? (own ? 18 : -1) : m + (p.net === "PE" ? 17 : 0);
      if (q >= 0) g.fillRect(p.x - p.hw - q, p.y - p.hh - q, 2 * (p.hw + q), 2 * (p.hh + q));
    }
    for (const [x, y] of window.__layout.holes) disc(g, x, y, 78 + m);
  };
  const banned = (m) => (g) => {
    for (const b of [...Object.values(R.barriers), rb, ...keepOut])
      g.fillRect(b[0] - m, b[1] - m, b[2] - b[0] + 2 * m, b[3] - b[1] + 2 * m);
  };
  const ban = draw(banned(0)),
    banVia = draw(banned(14)),
    viaBad = draw((g) => others(g, 0, 20, true));
  const res = {}, comps = [];
  const label = [new Int32Array(N), new Int32Array(N)];
  for (const layer of [1, 2]) {
    const area = draw((g) => {
      const p = R.pours.find((q) => q.layer === layer && q.net === net).poly;
      g.beginPath();
      p.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
      g.closePath();
      g.fill();
    });
    const fill = draw((g) => {
      for (const p of poured) if (p.layer === layer) for (const f of p.pourFills) {
        g.beginPath();
        for (
          const c of Array.isArray(f.path.complexPolygon[0])
          ? f.path.complexPolygon
          : [f.path.complexPolygon]
        ) if (typeof c[0] === "number") outline(g, c);
        g.fill("evenodd");
        if (f.lineWidth) {
          g.lineWidth = f.lineWidth * 10;
          g.stroke();
        }
      }
    });
    const bad = draw((g) => others(g, layer, 10, false)),
      raw = new Uint8Array(N),
      core = new Uint8Array(N);
    let legal = 0, full = 0, empty = 0;
    for (let i = 0; i < N; i++) if (area[i] && !ban[i] && !bad[i]) {
      legal++;
      if (fill[i]) full++;
      else {
        raw[i] = 1;
        empty++;
      }
    }
    for (let y = 2; y < H - 2; y++) for (let x = 2; x < W - 2; x++) {
      let ok = 1;
      for (let b = -2; b <= 2 && ok; b++)
        for (let a = -2; a <= 2; a++) if (!raw[(y + b) * W + x + a]) {
          ok = 0;
          break;
        }
      core[y * W + x] = ok;
    }
    const L = label[layer - 1];
    for (let i = 0; i < N; i++) if (core[i] && !L[i]) {
      const c = { layer, px: [], done: 0 }, st = [i];
      comps.push(c);
      L[i] = comps.length;
      while (st.length) {
        const j = st.pop();
        c.px.push(j);
        for (const k of [j - 1, j + 1, j - W, j + W]) if (core[k] && !L[k]) {
          L[k] = comps.length;
          st.push(k);
        }
      }
      const xs = c.px.map((j) => j % W), ys = c.px.map((j) => (j / W) | 0);
      c.box = [
        Math.min(...[xs.reduce((a, b) => Math.min(a, b))]),
        ys.reduce((a, b) => Math.min(a, b)),
        xs.reduce((a, b) => Math.max(a, b)),
        ys.reduce((a, b) => Math.max(a, b)),
      ].map((v) => v * S);
    }
    res[`L${layer}`] = `filled ${((100 * full) / legal).toFixed(1)}% of the allowed area, empty ${Math.round((empty * S * S) / 1000) / 1000} sq in`;
  }
  // distance (in pixels) to the next place where a via is forbidden
  const dt = new Float32Array(N);
  for (let i = 0; i < N; i++) dt[i] = viaBad[i] || banVia[i] ? 0 : 1e6;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const i = y * W + x;
    if (!x || !y) {
      dt[i] = 0;
      continue;
    }
    dt[i] = Math.min(
      dt[i],
      dt[i - 1] + 1,
      dt[i - W] + 1,
      dt[i - W - 1] + 1.41,
      x < W - 1 ? dt[i - W + 1] + 1.41 : 0
    );
  }
  for (let y = H - 1; y >= 0; y--) for (let x = W - 1; x >= 0; x--) {
    const i = y * W + x;
    if (x === W - 1 || y === H - 1) {
      dt[i] = 0;
      continue;
    }
    dt[i] = Math.min(
      dt[i],
      dt[i + 1] + 1,
      dt[i + W] + 1,
      dt[i + W + 1] + 1.41,
      x ? dt[i + W - 1] + 1.41 : 0
    );
  }
  const big = comps.filter((c) => c.px.length * S * S >= 1200).sort(
    (a, b) => b.px.length - a.px.length
  ),
    spots = [],
    none = [];
  for (const c of big) {
    const want = 1 + Math.floor((c.px.length * S * S) / 60000);
    const cand = c.px.filter((j) => dt[j] > 0).map((j) => {
      const o = comps[label[2 - c.layer][j] - 1];
      return [Math.min(dt[j], 8) + (o && !o.done && o.px.length > 75 ? 6 : 0), j];
    }).sort((a, b) => b[0] - a[0]);
    for (const [, j] of cand) {
      if (c.done >= want) break;
      const x = (j % W) * S + S / 2, y = ((j / W) | 0) * S + S / 2;
      if (spots.some((s) => Math.hypot(s[0] - x, s[1] - y) < 200)) continue;
      spots.push([x, y]);
      c.done++;
      const o = comps[label[2 - c.layer][j] - 1];
      if (o) o.done++;
    }
    if (!c.done) none.push(`L${c.layer} ${c.box} ${Math.round(c.px.length * S * S)}`);
  }
  // exact check of every spot against all copper before anything is created
  const seg = (px, py, s) => {
    const dx = s.endX - s.startX,
      dy = s.endY - s.startY,
      q = dx * dx + dy * dy,
      t = q ? Math.max(0, Math.min(1, ((px - s.startX) * dx + (py - s.startY) * dy) / q)) : 0;
    return Math.hypot(s.startX + t * dx - px, s.startY + t * dy - py) - s.lineWidth / 2;
  };
  const need = (n) => 12 + (n === "PE" ? R.pe_gap : 8);
  const good = spots.filter(
    ([x, y]) => lines.every(
      (l) => ![1, 2].includes(l.layer)
      || l.net === net
      || seg(x, y, l) >= need(l.net)
    )
    && vias.every(
      (v) => (
        v.net === net
        ? Math.hypot(v.x - x, v.y - y) >= 36
        : Math.hypot(v.x - x, v.y - y) - v.diameter / 2 >= need(v.net)
      )
    )
    && pads.every(
      (p) => Math.hypot(
        Math.max(0, Math.abs(x - p.x) - p.hw),
        Math.max(0, Math.abs(y - p.y) - p.hh)
      ) >= (p.net === net ? 14 : need(p.net))
    )
    && this.areaOf(x, y) === "LOGIC"
  );
  if (apply) {
    window.__newVias = window.__newVias || [];
    for (const [x, y] of good) {
      const v = await E.pcb_PrimitiveVia.create(net, x, y, 12, 24).catch(
        (e) => { log.push(e.message); }
      );
      if (v) window.__newVias.push(v.primitiveId);
    }
  }
  return {
    ...res,
    pockets: big.length,
    area: Math.round(big.reduce((a, c) => a + c.px.length * S * S, 0) / 1000) / 1000 + " sq in",
    largest: big.slice(0, 6).map(
      (c) => `L${c.layer} ${c.box} = ${Math.round(c.px.length * S * S)}`
    ),
    vias: `${good.length} of ${spots.length} spots`,
    noRoom: none.length,
    noRoomList: none.slice(0, 8),
    log,
  };
};
