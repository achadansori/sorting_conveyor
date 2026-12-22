// Places the parts of design.json on the PCB according to layout.json (simulated annealing), inside
// EasyEDA Pro.
// window.__geoPcb holds one line per LCSC code: code#footprint#rotation#bbox#pads, read from the
// live footprints.
window.__annealer = function (design, L, geoText, seconds, seed) {
  const GAP = 9; // extra room around every body, mil
  const geo = {};
  for (const line of geoText.split("\n")) {
    const [code, , , bb, pads] = line.split("#");
    geo[code] = {
      bb: bb.split(",").map(Number),
      pads: Object.fromEntries(
        pads.split(";").map((p) => {
          const a = p.split(",");
          return [a[0], [+a[1], +a[2]]];
        })
      ),
    };
  }
  let s = seed || 1;
  const rnd = () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
  const refs = Object.keys(design.parts),
    N = refs.length,
    idx = Object.fromEntries(refs.map((r, i) => [r, i]));
  const turn = ([x, y], r) => (
    r === 0 ? [x, y] : r === 90 ? [-y, x] : r === 180 ? [-x, -y] : [y, -x]
  );
  const X = new Float64Array(N), Y = new Float64Array(N), R = new Int16Array(N), movable = [];
  const box = [], pins = [], rects = [];
  const netId = {}, nets = [], weight = [];
  refs.forEach((ref, i) => {
    const p = design.parts[ref], g = geo[p.code];
    box[i] = {};
    pins[i] = {};
    for (const r of [0, 90, 180, 270]) {
      const a = turn([g.bb[0], g.bb[1]], r), b = turn([g.bb[2], g.bb[3]], r);
      box[i][r] = [
        Math.min(a[0], b[0]) - GAP,
        Math.min(a[1], b[1]) - GAP,
        Math.max(a[0], b[0]) + GAP,
        Math.max(a[1], b[1]) + GAP,
      ];
      pins[i][r] = [];
    }
    for (const [n, net] of Object.entries(p.pins)) {
      if (!net) continue;
      const w = net in L.weights ? L.weights[net] : 1;
      if (!w || !g.pads[n]) continue;
      if (!(net in netId)) {
        netId[net] = nets.length;
        nets.push([]);
        weight.push(w);
      }
      const k = pins[i][0].length;
      for (const r of [0, 90, 180, 270]) pins[i][r].push(turn(g.pads[n], r));
      nets[netId[net]].push([i, k]);
    }
    if (L.fixed[ref]) {
      [X[i], Y[i], R[i]] = L.fixed[ref];
    } else {
      movable.push(i);
      rects[i] = L.zones[L.zoned[ref]];
    }
  });
  for (const [a, pa, b, pb, w] of L.anchors) {
    const i = idx[a], j = idx[b], id = nets.length;
    nets.push([]);
    weight.push(w);
    for (const [k, pin] of [[i, pa], [j, pb]]) {
      const at = pins[k][0].length;
      for (const r of [0, 90, 180, 270])
        pins[k][r].push(turn(geo[design.parts[refs[k]].code].pads[pin], r));
      nets[id].push([k, at]);
    }
  }
  const netsOf = refs.map(() => []);
  nets.forEach((n, id) => new Set(n.map((q) => q[0])).forEach((i) => netsOf[i].push(id)));
  const fits = (i, r, q) => {
    const b = box[i][r];
    return q[2] - q[0] >= b[2] - b[0] && q[3] - q[1] >= b[3] - b[1];
  };
  const clamp = (i, x, y, r, q) => {
    const b = box[i][r];
    return [
      Math.min(Math.max(x, q[0] - b[0]), q[2] - b[2]),
      Math.min(Math.max(y, q[1] - b[1]), q[3] - b[3]),
    ];
  };
  const nearest = (i, x, y, r) => {
    let best = null, bd = 1e18;
    for (const q of rects[i]) {
      if (!fits(i, r, q)) continue;
      const c = clamp(i, x, y, r, q), d = Math.abs(c[0] - x) + Math.abs(c[1] - y);
      if (d < bd) {
        bd = d;
        best = c;
      }
    }
    return best;
  };
  // spatial hash
  const G = 250,
    cols = Math.ceil(L.w / G) + 4,
    rows = Math.ceil(L.h / G) + 4,
    cellsOf = refs.map(() => []);
  const grid = Array.from({ length: cols * rows }, () => new Set());
  const put = (i) => {
    const b = box[i][R[i]], a = [];
    for (
      let c = Math.max(0, Math.floor((X[i] + b[0]) / G) + 1);
      c <= Math.min(cols - 1, Math.floor((X[i] + b[2]) / G) + 1);
      c++
    ) for (
      let r = Math.max(0, Math.floor((Y[i] + b[1]) / G) + 1);
      r <= Math.min(rows - 1, Math.floor((Y[i] + b[3]) / G) + 1);
      r++
    ) {
      grid[c * rows + r].add(i);
      a.push(c * rows + r);
    }
    cellsOf[i] = a;
  };
  const take = (i) => { for (const c of cellsOf[i]) grid[c].delete(i); };
  const stamp = new Int32Array(N);
  let tick = 0;
  const overlap = (i, skip) => {
    const b = box[i][R[i]], x0 = X[i] + b[0], y0 = Y[i] + b[1], x1 = X[i] + b[2], y1 = Y[i] + b[3];
    let o = 0;
    tick++;
    stamp[i] = tick;
    for (const c of cellsOf[i]) for (const j of grid[c]) {
      if (stamp[j] === tick || j === skip) continue;
      stamp[j] = tick;
      const e = box[j][R[j]],
        w = Math.min(x1, X[j] + e[2]) - Math.max(x0, X[j] + e[0]),
        h = Math.min(y1, Y[j] + e[3]) - Math.max(y0, Y[j] + e[1]);
      if (w > 0 && h > 0) o += 40 * Math.min(w, h) + w * h / 20;
    }
    for (const [hx, hy] of L.holes) {
      const w = Math.min(x1, hx + 135) - Math.max(x0, hx - 135),
        h = Math.min(y1, hy + 135) - Math.max(y0, hy - 135);
      if (w > 0 && h > 0) o += 40 * Math.min(w, h) + w * h / 20;
    }
    return o;
  };
  const wire = (id) => {
    let a = 1e9, b = -1e9, c = 1e9, d = -1e9;
    for (const [i, k] of nets[id]) {
      const q = pins[i][R[i]][k], x = X[i] + q[0], y = Y[i] + q[1];
      if (x < a) a = x;
      if (x > b) b = x;
      if (y < c) c = y;
      if (y > d) d = y;
    }
    return weight[id] * (b - a + d - c);
  };
  const local = (i) => {
    let t = 0;
    for (const id of netsOf[i]) t += wire(id);
    return t;
  };
  // start: centre of the zone
  refs.forEach((_, i) => { if (!rects[i]) put(i); });
  for (const i of movable) {
    const q = rects[i][0];
    [X[i], Y[i]] = nearest(i, q[0] + rnd() * (q[2] - q[0]), q[1] + rnd() * (q[3] - q[1]), 0)
      || [q[0], q[1]];
    put(i);
  }

  const state = { done: false, t: 0, wire: 0, overlap: 0, bad: [] };
  const total = () => {
    let t = 0;
    for (let id = 0; id < nets.length; id++) t += wire(id);
    return t;
  };
  const start = Date.now(), T0 = 900, T1 = 1.5;
  const step = (T, lambda, range) => {
    const i = movable[(rnd() * movable.length) | 0], ox = X[i], oy = Y[i], or = R[i];
    const kind = rnd();
    if (kind < 0.12) {
      // swap two parts that may live in the same zone
      const j = movable[(rnd() * movable.length) | 0];
      if (i === j || rects[i] !== rects[j]) return;
      const jx = X[j], jy = Y[j];
      const before = local(i) + local(j) + lambda * (overlap(i) + overlap(j, i));
      const a = nearest(i, jx, jy, or), b = nearest(j, ox, oy, R[j]);
      if (!a || !b) return;
      take(i);
      take(j);
      [X[i], Y[i]] = a;
      [X[j], Y[j]] = b;
      put(i);
      put(j);
      const dE = local(i) + local(j) + lambda * (overlap(i) + overlap(j, i)) - before;
      if (dE > 0 && rnd() >= Math.exp(-dE / T)) {
        take(i);
        take(j);
        X[i] = ox;
        Y[i] = oy;
        X[j] = jx;
        Y[j] = jy;
        put(i);
        put(j);
      }
      return;
    }
    const before = local(i) + lambda * overlap(i);
    let nr = or, nx = ox, ny = oy;
    if (kind < 0.3) nr = [0, 90, 180, 270][(rnd() * 4) | 0];
    if (kind > 0.2) {
      nx += (rnd() - 0.5) * 2 * range;
      ny += (rnd() - 0.5) * 2 * range;
    }
    if (kind > 0.95) {
      // jump next to a connected pin
      const n = nets[netsOf[i][(rnd() * netsOf[i].length) | 0]];
      if (n) {
        const [j, k] = n[(rnd() * n.length) | 0], q = pins[j][R[j]][k];
        nx = X[j] + q[0] + (rnd() - 0.5) * 300;
        ny = Y[j] + q[1] + (rnd() - 0.5) * 300;
      }
    }
    nx = Math.round(nx / 5) * 5;
    ny = Math.round(ny / 5) * 5;
    const c = nearest(i, nx, ny, nr);
    if (!c) return;
    take(i);
    X[i] = c[0];
    Y[i] = c[1];
    R[i] = nr;
    put(i);
    const dE = local(i) + lambda * overlap(i) - before;
    if (dE > 0 && rnd() >= Math.exp(-dE / T)) {
      take(i);
      X[i] = ox;
      Y[i] = oy;
      R[i] = or;
      put(i);
    }
  };
  const run = () => {
    const f = Math.min(1, (Date.now() - start) / 1000 / seconds);
    if (f < 1) {
      const T = T0 * Math.pow(T1 / T0, f),
        lambda = 0.05 * Math.pow(200, f),
        range = 1200 * Math.pow(0.02, f) + 10;
      for (let n = 0; n < 6000; n++) step(T, lambda, range);
      state.t = f;
      state.steps = (state.steps || 0) + 6000;
      setTimeout(run, 0);
      return;
    }
    // final clean-up: only moves that reduce the cost
    for (let n = 0; n < 200000; n++) step(1e-6, 50, 200);
    for (let round = 0; round < 60; round++) {
      const hit = movable.filter((i) => overlap(i) > 0);
      if (!hit.length) break;
      for (const i of hit) for (let n = 0; n < 500; n++) {
        const reach = 60 + 25 * round,
          r = [0, 90, 180, 270][(rnd() * 4) | 0],
          ox = X[i],
          oy = Y[i],
          or = R[i];
        const c = nearest(
          i,
          Math.round((ox + (rnd() - 0.5) * 2 * reach) / 5) * 5,
          Math.round((oy + (rnd() - 0.5) * 2 * reach) / 5) * 5,
          r
        );
        if (!c) continue;
        const before = local(i) + 50 * overlap(i);
        take(i);
        X[i] = c[0];
        Y[i] = c[1];
        R[i] = r;
        put(i);
        if (local(i) + 50 * overlap(i) >= before) {
          take(i);
          X[i] = ox;
          Y[i] = oy;
          R[i] = or;
          put(i);
        }
      }
      for (let n = 0; n < 20000; n++) step(1e-6, 50, 100);
    }
    for (let n = 0; n < 200000; n++) step(1e-6, 50, 30);
    state.wire = total();
    state.bad = refs.map((r, i) => [r, overlap(i)]).filter((q) => q[1] > 0);
    state.done = true;
    state.pos = Object.fromEntries(
      refs.map((r, i) => [r, [Math.round(X[i] * 10) / 10, Math.round(Y[i] * 10) / 10, R[i]]])
    );
  };
  setTimeout(run, 0);
  return state;
};

window.__applyPlacement = async function (pos, state) {
  const E = window._EXTAPI_ROOT_, all = await E.pcb_PrimitiveComponent.getAll();
  state.n = 0;
  state.total = all.length;
  state.err = [];
  for (const c of all) {
    const p = pos[c.designator];
    if (!p) {
      state.err.push("no position " + c.designator);
      continue;
    }
    if (Math.abs(c.x - p[0]) > 0.05 || Math.abs(c.y - p[1]) > 0.05 || c.rotation !== p[2]) try {
      await E.pcb_PrimitiveComponent.modify(c.primitiveId, { x: p[0], y: p[1], rotation: p[2] });
    } catch (e) { state.err.push(c.designator + " " + e.message); }
    state.n++;
  }
  state.done = true;
};
