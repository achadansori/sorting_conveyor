// Builds the protection board in the open EasyEDA Pro PCB from build/layout.json.
// Load layout.json into window.__gl, then: await __guard.rules(); await __guard.place(); await
// __guard.copper(); await __guard.texts(); await __guard.verify()
// window.__gid.pcb holds the uuid of the board; every step refuses to work on another document.
window.__guard = (() => {
  const E = window.E || window._EXTAPI_ROOT_, zz = (ms) => new Promise((r) => setTimeout(r, ms));
  const guard = async () => {
    const i = await E.dmt_Pcb.getCurrentPcbInfo();
    if (i.uuid !== window.__gid.pcb) throw new Error("wrong document " + i.name);
  };
  const poly = (pts) => E.pcb_MathPolygon.createPolygon(
    [pts[0][0], pts[0][1], "L", ...pts.slice(1).flat(), pts[0][0], pts[0][1]]
  );
  const pinsOf = async () => {
    const m = {};
    for (const c of await E.pcb_PrimitiveComponent.getAll())
      for (const p of await E.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId))
        m[`${c.designator}.${p.padNumber}`] = p;
    return m;
  };
  const holes = async () => (
    await E.pcb_PrimitivePad.getAll()
  ).filter((p) => /^M\d$/.test(p.padNumber));
  const compare = async () => {
    const L = window.__gl, m = await pinsOf(), bad = [];
    for (const h of await holes()) m[h.padNumber + ".1"] = h;
    for (const [k, [x, y, n]] of Object.entries(L.pads)) {
      const p = m[k];
      if (!p) bad.push(k + " missing");
      else if (Math.hypot(p.x - x, p.y - y) > 1.5 || p.net !== n)
        bad.push(`${k} ${p.x.toFixed(0)},${p.y.toFixed(0)} ${p.net} / ${x},${y} ${n}`);
    }
    return bad;
  };
  return {
    // 0.4 mm between nets, 0.5 mm around copper areas, 1 mm around protective earth, 1.2 mm thermal
    // spokes that carry the current and can still be soldered by hand
    async rules() {
      await guard();
      const cur = await E.pcb_Drc.getCurrentRuleConfiguration(),
        c = JSON.parse(JSON.stringify(cur.config || cur)),
        S = c.Spacing["Safe Spacing"],
        base = S.copperThickness1oz;
      const wide = (v, i, a, b) => (i === 7 ? Math.max(v, b) : i < 7 ? Math.max(v, a) : v);
      for (const t of Object.values(base.tables))
        t.content = t.content.map((r, i) => r.map((v) => wide(v, i, 0.4, 0.5)));
      const pe = JSON.parse(JSON.stringify(base));
      Object.assign(pe, { editName: "PE_surge", isSetDefault: false });
      for (const t of Object.values(pe.tables))
        t.content = t.content.map((r, i) => r.map((v) => wide(v, i, 0.99, 0.99)));
      S.PE_surge = pe;
      const f = c.Plane["Copper Zone"].copperRegion.form;
      Object.assign(f.multiLayerPadModel.data["1"], { lineClearance: 0.4, lineWidth: 1.2 });
      Object.assign(f.singleLayerPadModel.data["1"], { lineClearance: 0.3, lineWidth: 0.6 });
      for (const t of Object.values(c.Physics.Track))
        for (const d of Object.values(t.form.data)) d.maxValue = 10;
      const ok = await E.pcb_Drc.overwriteCurrentRuleConfiguration(c),
        rules = await E.pcb_Drc.getNetRules();
      for (const r of rules)
        if (r.type === "net" && r.name === "PE") r["Safe Spacing"] = "PE_surge";
      const ok2 = await E.pcb_Drc.overwriteNetRules(rules),
        now = await E.pcb_Drc.getCurrentRuleConfiguration(),
        n = now.config || now;
      return [
        ok,
        ok2,
        now.name,
        Object.keys(n.Spacing["Safe Spacing"]).join(),
        JSON.stringify(n.Plane["Copper Zone"].copperRegion.form.multiLayerPadModel.data["1"]),
        JSON.stringify((await E.pcb_Drc.getNetRules()).find((r) => r.name === "PE")),
      ];
    },
    async place() {
      await guard();
      const L = window.__gl, log = [], W = L.size, R = L.corner;
      for (const c of await E.pcb_PrimitiveComponent.getAll()) {
        const [x, y, r, l] = L.place[c.designator];
        if (l !== c.layer) await E.pcb_PrimitiveComponent.modify(c.primitiveId, { layer: l });
        await E.pcb_PrimitiveComponent.modify(c.primitiveId, { x, y, rotation: r });
      }
      await zz(500);
      for (const [r, [, , , l]] of Object.entries(L.place)) if (l === 2) {
        // the editor may count the angle of the solder side the other way
        const c = (await E.pcb_PrimitiveComponent.getAll()).find((c) => c.designator === r),
          p = (
            await E.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)
          ).find((p) => p.padNumber === "1");
        if (Math.hypot(p.x - L.pads[r + ".1"][0], p.y - L.pads[r + ".1"][1]) > 1.5) {
          log.push(r);
          await E.pcb_PrimitiveComponent.modify(
            c.primitiveId,
            { rotation: (L.place[r][2] + 180) % 360 }
          );
        }
      }
      if (!(await E.pcb_PrimitivePolyline.getAll()).some((p) => p.layer === 11)) {
        const p = E.pcb_MathPolygon.createPolygon(
          [
            R, 0, "L", W - R, 0, "ARC", 90, W, R, "L", W, W - R, "ARC", 90, W - R, W, "L", R, W,
            "ARC", 90, 0, W - R, "L", 0, R, "ARC", 90, R, 0,
          ]
        );
        const o = await E
          .pcb_PrimitivePolyline
          .create("", 11, p, 10, true)
          .catch((e) => "ERR " + e.message);
        log.push("outline " + (o && o.primitiveId ? "ok" : o));
      }
      if (!(await holes()).length) for (const [i, [x, y]] of L.holes.entries()) {
        const d = await E.pcb_PrimitivePad.create(
          12,
          "M" + (i + 1),
          x,
          y,
          0,
          ["ELLIPSE", L.hole_pad, L.hole_pad],
          "PE",
          ["ROUND", L.hole_d],
          0,
          0,
          0,
          true
        ).catch((e) => "ERR " + e.message);
        if (!d || typeof d === "string") log.push("hole " + d);
      }
      return [log, await compare()];
    },
    async copper() {
      await guard();
      const L = window.__gl, log = [], P = (window.__GP = { done: false, step: "clear", log });
      for (const t of ["pcb_PrimitivePour", "pcb_PrimitiveLine", "pcb_PrimitiveVia"])
        for (const o of await E[t].getAll()) await E[t].delete(o.primitiveId);
      // a rerun starts from bare parts
      P.step = "tracks";
      for (const [n, l, pts, w, lock] of L.tracks) for (let i = 1; i < pts.length; i++) {
        const t = await E.pcb_PrimitiveLine.create(
          n,
          l,
          ...pts[i - 1],
          ...pts[i],
          w,
          lock
        ).catch((e) => "ERR " + e.message);
        if (!t || typeof t === "string") log.push(`${n} ${t}`);
      }
      P.step = "vias";
      for (const [n, x, y] of L.vias) {
        const v = await E
          .pcb_PrimitiveVia
          .create(n, x, y, ...L.via)
          .catch((e) => "ERR " + e.message);
        if (!v || typeof v === "string") log.push(`via ${n} ${v}`);
      }
      P.step = "areas";
      let k = 1;
      for (const [n, l, pts] of L.zones) {
        const z = await E.pcb_PrimitivePour.create(
          n, l, poly(pts), "solid", false, `P_${n}`, k++, 8, true
        ).catch((e) => "ERR " + e.message);
        if (!z || typeof z === "string") log.push(`${n} ${z}`);
      }
      for (const g of L.gnd) for (const l of [1, 2]) {
        const z = await E.pcb_PrimitivePour.create(
          "0V", l, poly(g), "solid", false, `P_0V_${l}`, k++, 8, true
        ).catch((e) => "ERR " + e.message);
        if (!z || typeof z === "string") log.push(`0V ${z}`);
      }
      P.step = "pour";
      await E.pcb_PrimitivePour.rebuildAllCopperRegions();
      await zz(1500);
      P.done = true;
      return log;
    },
    async texts() {
      await guard();
      const log = [],
        comps = Object.fromEntries(
          (await E.pcb_PrimitiveComponent.getAll()).map((c) => [c.primitiveId, c.designator])
        );
      for (const a of await E.pcb_PrimitiveAttribute.getAll())
        if (a.key === "Designator" && window.__gl.names[comps[a.parentPrimitiveId]]) {
          const [x, y, s, r] = window.__gl.names[comps[a.parentPrimitiveId]];
          await E.pcb_PrimitiveAttribute.modify(
            a.primitiveId,
            { x, y, fontSize: s, lineWidth: Math.max(5, s / 7), rotation: r, alignMode: 5 }
          ).catch((e) => log.push(a.value + " " + e.message));
        }
      for (const t of await E.pcb_PrimitiveString.getAll())
        if (t.primitiveLock) await E.pcb_PrimitiveString.delete(t.primitiveId);
      for (const [l, x, y, t, s, r] of window.__gl.texts) {
        const z = await E.pcb_PrimitiveString.create(
          l === 1 ? 3 : 4, x, y, t, "default", s, Math.max(5, s / 7), 5, r, false, 0, l === 2, true
        ).catch((e) => "ERR " + e.message);
        if (!z || typeof z === "string") log.push(`${t} ${z}`);
      }
      return log;
    },
    async verify() {
      await guard();
      const bad = await compare(),
        pours = await E.pcb_PrimitivePour.getAll(),
        drc = await E.pcb_Drc.check(true, false, true);
      return {
        bad,
        pours: pours.length,
        lines: (await E.pcb_PrimitiveLine.getAll()).length,
        vias: (await E.pcb_PrimitiveVia.getAll()).length,
        drc: JSON.stringify(drc).slice(0, 700),
      };
    },
  };
})();
