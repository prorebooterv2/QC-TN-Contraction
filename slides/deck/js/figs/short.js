/* short.js — renderers used only by the short deck (deck/short.html). All values come from traces.
 *
 *   <div data-fig="roadmap" data-trace="Q00"></div>     sections in a row; step k lights section k
 *   <div data-fig="circuit" data-trace="Q01"></div>     circuit → tensors → bonds → index graph, one change per click
 *   <div data-fig="tdtree" data-trace="Q08" data-shared-steps></div>   bags of an elimination, growing into a tree
 *   <div data-fig="planorder" data-trace="Q02"></div>   an order over bonds becomes pairwise steps; internal bonds are skipped
 *   <div data-fig="runs" data-trace="Q03"></div>        one randomised greedy run per click: its fill on the graph, its width in the bars
 *   <div data-fig="bggrow" data-trace="Q06" data-stride="6"></div>   minfillbg_mrs: bags built top-down, component by component
 *   <div data-fig="boost" data-trace="Q07"></div>       XGBoost: tree k on the left, every group re-ranked by the summed scores
 */
(function (global) {
  "use strict";
  const { el, text, svgFor } = global.SVG;
  global.Figs = global.Figs || {};

  function wrap(g, str, x, y, w, cls, px) {
    const words = str.split(" ");
    let line = "", yy = y;
    words.forEach((wd) => {
      const t = line ? `${line} ${wd}` : wd;
      if (t.length * px > w && line) { text(g, x, yy, line, cls); line = wd; yy += px * 2.1; } else line = t;
    });
    if (line) text(g, x, yy, line, cls);
  }

  /* Q00: one box per section, arrows between; lit like the main deck's arc. */
  global.Figs.roadmap = (box, trace, d) => {
    const S = trace.sections, W = 1500, H = 300, gap = 46;
    const bw = (W - 20 - gap * (S.length - 1)) / S.length;
    const svg = svgFor(box, 0, 0, W, H, "roadmap of the talk");
    svg.classList.add("arc-svg");
    const defs = el("defs", {}, svg);
    const mid = `qarrow-${Math.random().toString(36).slice(2, 8)}`;
    const mk = el("marker", { id: mid, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto" }, defs);
    el("path", { d: "M0,0 L10,5 L0,10 z", fill: "var(--muted-2)" }, mk);
    S.forEach((s, i) => {
      const x = 10 + i * (bw + gap);
      const g = el("g", { "data-lit": s.group }, svg);
      el("rect", { x, y: 40, width: bw, height: 220, rx: 12, class: "s-box" }, g);
      text(g, x + 16, 78, `PART ${i + 1}`, "act-num");
      wrap(g, s.title, x + 16, 118, bw - 30, "act-title", 12.5);
      text(g, x + 16, 238, `slides ${s.first}–${s.last} · ${s.minutes} min`, "act-meta");
      if (i < S.length - 1) el("line", { x1: x + bw + 6, y1: 150, x2: x + bw + gap - 6, y2: 150, class: "arrow", "marker-end": `url(#${mid})` }, svg);
    });
    return global.Figs.lit(box, null, d);
  };

  /* Q01: the GHZ circuit and its network, from the positions stored in the trace. */
  global.Figs.circuit = (box, trace, d) => {
    const P = trace.nodes, T = trace.tensors, n = trace.n_qubits, last = trace.last_col;
    const xs = Object.values(P).map((p) => p[0]), ys = Object.values(P).map((p) => p[1]);
    const dx = (Math.max(...xs) - Math.min(...xs)) / last;
    const x0 = Math.min(...xs) - 70, x1 = Math.max(...xs) + 70, y0 = Math.min(...ys) - 50, y1 = Math.max(...ys) + 50;
    const svg = svgFor(box, x0, y0, x1 - x0, y1 - y0 + 60, trace.meta.title);
    const r = +(d.r || 19), ri = +(d.ri || 19);
    const isGate = (t) => T[t].gate.startsWith("H") || T[t].gate.startsWith("CX");
    const rowY = (q) => Math.min(...ys) + q * ((Math.max(...ys) - Math.min(...ys)) / Math.max(1, n - 1));
    const colX = (c) => Math.min(...xs) + c * dx;
    const virtual = new Set(trace.virtual);

    function render(k) {
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      const gW = el("g", {}, svg), gE = el("g", {}, svg), gN = el("g", {}, svg), gI = el("g", {}, svg), gL = el("g", {}, svg);
      // wires: the circuit drawing until wire segments become indices (step 3)
      if (k < 3) for (let q = 0; q < n; q++)
        el("line", { x1: colX(0), y1: rowY(q), x2: colX(last), y2: rowY(q), class: "qc-wire" + (k > 0 ? " is-faded" : "") }, gW);
      if (k < 2) for (let q = 0; q < n; q++) {
        text(gL, colX(0) - 8, rowY(q), "|0⟩", "qc-ket", { "text-anchor": "end" });
        text(gL, colX(last) + 8, rowY(q), "⟨0|", "qc-ket", { "text-anchor": "start" });
      }
      if (k === 0) {
        trace.gates.forEach((g) => {
          const x = colX(g.col);
          if (g.name === "H") {
            el("rect", { x: x - 20, y: rowY(g.target) - 20, width: 40, height: 40, rx: 4, class: "qc-gate" }, gN);
            text(gN, x, rowY(g.target), "H", "qc-glabel");
          } else {
            el("line", { x1: x, y1: rowY(g.control), x2: x, y2: rowY(g.target), class: "qc-cx" }, gN);
            el("circle", { cx: x, cy: rowY(g.control), r: 7, class: "qc-dot" }, gN);
            el("circle", { cx: x, cy: rowY(g.target), r: 15, class: "qc-plus" }, gN);
            el("line", { x1: x - 15, y1: rowY(g.target), x2: x + 15, y2: rowY(g.target), class: "qc-cx" }, gN);
            el("line", { x1: x, y1: rowY(g.target) - 15, x2: x, y2: rowY(g.target) + 15, class: "qc-cx" }, gN);
          }
        });
      }
      if (k >= 1) {
        // bonds: virtual ones from step 1, wire indices from step 3
        trace.bonds.forEach(([a, b, lab]) => {
          const v = virtual.has(lab);
          if (!v && k < 3) return;
          if (v && k < 1) return;
          const fresh = (v && k === 1) || (!v && k === 3);
          const cls = ["g-edge"];
          if (fresh) cls.push("is-accent");
          if (k >= 4) cls.push("is-faded");
          el("line", { x1: P[a][0], y1: P[a][1], x2: P[b][0], y2: P[b][1], class: cls.join(" ") }, gE);
          if (k < 4) {
            const mx = (P[a][0] + P[b][0]) / 2, my = (P[a][1] + P[b][1]) / 2;
            const vert = Math.abs(P[a][0] - P[b][0]) < 1;
            text(gL, vert ? mx + 16 : mx, vert ? my : my - 15, lab, "g-elabel" + (fresh ? " is-accent" : ""),
                 vert ? { style: "text-anchor: start" } : {});
          }
        });
        Object.keys(T).forEach((t) => {
          if (!isGate(t) && k < 2) return;
          const cls = ["g-node"];
          if ((isGate(t) && k === 1) || (!isGate(t) && k === 2)) cls.push("is-accent");
          if (k >= 4) cls.push("is-faded");
          const g = el("g", { class: cls.join(" ") }, gN);
          el("rect", { x: P[t][0] - r, y: P[t][1] - r, width: 2 * r, height: 2 * r, rx: 4 }, g);
          text(g, P[t][0], P[t][1], t, "g-nlabel qc-tlabel");
        });
      }
      if (k >= 4) {
        const I = trace.index_graph;
        I.edges.forEach(([a, b]) => el("line", { x1: I.nodes[a][0], y1: I.nodes[a][1], x2: I.nodes[b][0], y2: I.nodes[b][1], class: "g-edge is-derived" }, gE));
        Object.entries(I.nodes).forEach(([v, [x, y]]) => {
          const g = el("g", { class: "g-node is-derived" }, gI);
          el("circle", { cx: x, cy: y, r: ri }, g);
          text(g, x, y, v, "g-nlabel qc-ilabel");
        });
      }
      text(svg, (x0 + x1) / 2, y1 + 34, trace.steps[k], "qc-caption", { "text-anchor": "middle" });
    }
    render(0);
    return { length: trace.steps.length - 1, render };
  };

  /* Q08: step k adds bag B_k = {v_k} ∪ N(v_k); a bag is joined to its parent once the parent exists. */
  global.Figs.tdtree = (box, trace, d) => {
    const B = trace.bags, P = trace.bag_pos, W = 118, Hh = 34;
    const pts = Object.values(P);
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    const x0 = Math.min(...xs) - W / 2 - 10, y0 = Math.min(...ys) - Hh / 2 - 10;
    const svg = svgFor(box, x0, y0, Math.max(...xs) - Math.min(...xs) + W + 20, Math.max(...ys) - Math.min(...ys) + Hh + 20,
                       "tree decomposition built from the elimination");
    const idx = Object.fromEntries(B.map((b, i) => [b.id, i]));
    const mx = Math.max(...B.map((b) => b.vertices.length));
    function render(k) {
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      const gE = el("g", {}, svg), gN = el("g", {}, svg);
      B.forEach((b, i) => {
        if (i >= k || !b.parent || idx[b.parent] >= k) return;
        const [ax, ay] = P[b.id], [bx, by] = P[b.parent];
        el("line", { x1: ax, y1: ay - Hh / 2, x2: bx, y2: by + Hh / 2, class: "g-edge" }, gE);
      });
      B.forEach((b, i) => {
        if (i >= k) return;
        const [x, y] = P[b.id];
        const cls = ["s-box"];
        if (i === k - 1) cls.push("is-accent");
        else if (b.vertices.length === mx) cls.push("is-derived");
        el("rect", { x: x - W / 2, y: y - Hh / 2, width: W, height: Hh, rx: 6, class: cls.join(" ") }, gN);
        const t = el("text", { x, y, class: "td-chip" }, gN);
        const head = el("tspan", { class: "td-elim" }, t);
        head.textContent = b.vertices[0];
        const rest = el("tspan", {}, t);
        rest.textContent = b.vertices.length > 1 ? " · " + b.vertices.slice(1).join(" ") : "";
      });
    }
    render(0);
    return { length: B.length, render };
  };

  /* Q02: step k handles the k-th index of the order. */
  global.Figs.planorder = (box, trace, d) => {
    const G = trace.tensor_graph, P = G.nodes, steps = trace.steps, r = 24;
    const [x0, y0, w, h] = global.SVG.extent(Object.values(P), 70);
    const svg = svgFor(box, x0, y0, w, h + 40, trace.meta.title);
    function render(k) {
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      const groups = k > 0 ? steps[k - 1].groups : Object.fromEntries(Object.keys(P).map((t) => [t, [t]]));
      const owner = {};
      Object.entries(groups).forEach(([g, mem]) => mem.forEach((t) => (owner[t] = g)));
      const cur = k > 0 ? steps[k - 1] : null;
      const gE = el("g", {}, svg), gN = el("g", {}, svg), gL = el("g", {}, svg);
      G.bonds.forEach(([a, b, lab]) => {
        const done = steps.slice(0, k).some((s) => s.index === lab);
        const now = cur && cur.index === lab;
        const cls = ["g-edge"];
        if (now) cls.push("is-accent");
        else if (done || owner[a] === owner[b]) cls.push("is-faded");
        const ln = el("line", { x1: P[a][0], y1: P[a][1], x2: P[b][0], y2: P[b][1], class: cls.join(" ") }, gE);
        if (now && cur.skipped) ln.setAttribute("stroke-dasharray", "8 6");
        const mx = (P[a][0] + P[b][0]) / 2, my = (P[a][1] + P[b][1]) / 2;
        const vert = Math.abs(P[a][0] - P[b][0]) < 1;
        text(gL, vert ? mx + (mx > 100 ? 18 : -18) : mx, vert ? my : my + (my > 100 ? 22 : -16), lab + (now && cur.skipped ? " (skipped)" : ""),
             "g-elabel" + (now ? " is-accent" : ""), vert ? { style: `text-anchor: ${mx > 100 ? "start" : "end"}` } : {});
      });
      Object.entries(P).forEach(([t, [x, y]]) => {
        const g0 = owner[t], merged = g0 !== t;
        const fresh = cur && !cur.skipped && g0 === cur.c;
        const g = el("g", { class: "g-node" + (fresh ? " is-accent" : merged ? " is-derived" : "") }, gN);
        el("rect", { x: x - r, y: y - r, width: 2 * r, height: 2 * r, rx: 4 }, g);
        text(g, x, y, t, "g-nlabel");
        if (merged) text(gL, x, y + (y > 100 ? r + 20 : -r - 12), `in ${g0}`, "qc-tag" + (fresh ? " is-accent" : ""), { "text-anchor": "middle" });
      });
    }
    render(0);
    return { length: steps.length, render };
  };

  /* Q03: run k's fill edges on the grid, and the widths of runs 1..k. */
  global.Figs.runs = (box, trace, d) => {
    const P = trace.nodes, R = trace.runs;
    const pts = Object.values(P), xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    const gw = Math.max(...xs) + 40, gh = Math.max(...ys) + 40, bw = 360, W = gw + 60 + bw;
    const svg = svgFor(box, 0, 0, W, gh + 50, trace.meta.title);
    const wmax = Math.max(...R.map((r) => r.width));
    function render(k) {
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      const run = k > 0 ? R[k - 1] : null;
      const gE = el("g", {}, svg), gF = el("g", {}, svg), gN = el("g", {}, svg);
      trace.edges.forEach(([a, b]) => el("line", { x1: P[a][0], y1: P[a][1], x2: P[b][0], y2: P[b][1], class: "g-edge" }, gE));
      if (run) run.fill.forEach(([a, b]) => el("line", { x1: P[a][0], y1: P[a][1], x2: P[b][0], y2: P[b][1], class: "tsv-fill" }, gF));
      Object.values(P).forEach(([x, y]) => el("circle", { cx: x, cy: y, r: 8, class: "run-dot" }, gN));
      const bx = gw + 60, H = gh - 40, bwid = bw / R.length, top = 70;
      const best = R.slice(0, k).reduce((b, r, i) => (b < 0 || r.width < R[b].width ? i : b), -1);
      el("line", { x1: bx, y1: H + 20, x2: bx + bw, y2: H + 20, class: "spark-axis" }, svg);
      R.slice(0, k).forEach((r, i) => {
        const hh = (H + 20 - top) * r.width / wmax;
        el("rect", { x: bx + i * bwid + 6, y: H + 20 - hh, width: bwid - 12, height: hh, class: "bar" + (i === best ? " is-accent" : "") }, svg);
        text(svg, bx + i * bwid + bwid / 2, H + 12 - hh, String(r.width), "c-tick", { "text-anchor": "middle" });
        text(svg, bx + i * bwid + bwid / 2, H + 44, r.rule === "minfill" ? "MF" : "MD", "c-tick", { "text-anchor": "middle" });
      });
      text(svg, bx + bw / 2, 26, "width of each run", "c-label", { "text-anchor": "middle" });
      text(svg, gw / 2, gh + 34, run ? `run ${k}: ${run.rule === "minfill" ? "MinFill" : "MinDegree"}, seed ${run.seed} · width ${run.width} · ${run.n_fill} fill edges`
                                     : "6×8 grid", "qc-caption", { "text-anchor": "middle" });
    }
    render(0);
    return { length: R.length, render };
  };

  /* Q06: after event k, bags so far; the newest bag in coral, its separator ringed, its component in teal. */
  global.Figs.bggrow = (box, trace, d) => {
    const P = trace.nodes, E = trace.events, stride = +(d.stride || 1), r = 13;
    const pts = Object.values(P), xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    const svg = svgFor(box, 0, 0, Math.max(...xs) + 40, Math.max(...ys) + 40, trace.meta.title);
    const readout = box.closest("section").querySelector(".bg-readout");
    const n = Math.ceil(E.length / stride);
    function render(k) {
      const m = Math.min(E.length, k * stride);
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      const inBag = new Set(), cur = m > 0 ? E[m - 1] : null;
      E.slice(0, m).forEach((e) => e.vertices.forEach((v) => inBag.add(v)));
      const curB = new Set(cur ? cur.vertices : []), sep = new Set(cur ? cur.separator : []);
      const comp = new Set(cur ? cur.component.filter((v) => !curB.has(v)) : []);
      const gE = el("g", {}, svg), gN = el("g", {}, svg);
      trace.edges.forEach(([a, b]) => el("line", { x1: P[a][0], y1: P[a][1], x2: P[b][0], y2: P[b][1], class: "g-edge" }, gE));
      Object.entries(P).forEach(([v, [x, y]]) => {
        let cls = "g-node";
        if (curB.has(v)) cls += sep.has(v) ? " is-derived" : " is-accent";
        else if (comp.has(v)) cls += " is-side-b";
        else if (inBag.has(v)) cls += " is-done";
        const g = el("g", { class: cls }, gN);
        el("circle", { cx: x, cy: y, r }, g);
      });
      if (readout) readout.innerHTML = m === 0 ? "&nbsp;"
        : `bags built: <b>${m}</b> of ${E.length} · newest bag: ${cur.vertices.length} vertices, ${cur.separator.length} of them its separator · width so far <b>${trace.width_after[m - 1]}</b>`;
    }
    render(0);
    return { length: n, render };
  };

  /* Q07: step k adds tree k; scores are the sums of the trees so far (computed in Python). */
  global.Figs.boost = (box, trace, d) => {
    const W = 1500, H = 470, T = trace.trees, R = trace.rounds, plans = trace.plans, G = trace.n_groups;
    const svg = svgFor(box, 0, 0, W, H, trace.meta.title);
    const smax = Math.max(...R.flatMap((r) => r.scores.map(Math.abs)), 1e-9);
    const gmax = Math.max(...plans.map((p) => p.grade));
    const fmt = (x) => (x >= 0 ? "+" : "−") + Math.abs(x).toFixed(3);
    function drawTree(t, x, y, dx, depth, g) {
      if ("leaf" in t) {
        el("rect", { x: x - 52, y: y - 20, width: 104, height: 40, rx: 6, class: "s-box is-derived" }, g);
        text(g, x, y, fmt(t.leaf), "bt-leaf", { "text-anchor": "middle" });
        return;
      }
      const yc = y + 105;
      [[t.yes, x - dx, "yes"], [t.no, x + dx, "no"]].forEach(([c, cx, lab]) => {
        el("line", { x1: x, y1: y + 22, x2: cx, y2: yc - 22, class: "g-edge" }, g);
        text(g, (x + cx) / 2 + (lab === "yes" ? -14 : 14), (y + yc) / 2, lab, "bt-yn", { style: `text-anchor: ${lab === "yes" ? "end" : "start"}` });
        drawTree(c, cx, yc, dx / 2, depth + 1, g);
      });
      el("rect", { x: x - 105, y: y - 22, width: 210, height: 44, rx: 6, class: "s-box" }, g);
      text(g, x, y, `${t.feature} < ${t.threshold}`, "bt-split", { "text-anchor": "middle" });
    }
    function render(k) {
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      const gT = el("g", {}, svg);
      if (k === 0) text(gT, 280, 200, "no trees yet: every plan scores 0", "qc-caption", { "text-anchor": "middle" });
      else {
        text(gT, 280, 22, `tree ${k} of ${T.length}`, "c-label", { "text-anchor": "middle" });
        drawTree(T[k - 1], 280, 80, 140, 0, gT);
      }
      const sc = R[k].scores, colW = 290, x0 = 610;
      for (let g = 0; g < G; g++) {
        const gx = x0 + g * (colW + 10);
        const rows = plans.map((p, j) => ({ p, j })).filter((o) => o.p.group === g)
          .sort((a, b) => sc[b.j] - sc[a.j] || a.j - b.j);
        text(svg, gx, 22, `circuit ${g + 1}`, "bt-head");
        text(svg, gx + colW - 8, 22, `NDCG@3 ${R[k].ndcg3[g].toFixed(2)}`, "bt-head", { style: "text-anchor: end" });
        rows.forEach(({ p, j }, r) => {
          const y = 50 + r * 74, mid = gx + 150;
          if (r < 3) el("rect", { x: gx - 6, y: y - 4, width: colW, height: 66, rx: 6, class: "bt-top" }, svg);
          text(svg, gx, y + 20, p.name, "bt-name");
          text(svg, gx, y + 46, `grade ${p.grade}`, "bt-grade" + (p.grade === gmax - 0 && p.grade === Math.max(...plans.filter((q) => q.group === g).map((q) => q.grade)) ? " is-best" : ""));
          const w = 120 * sc[j] / smax;
          el("rect", { x: w >= 0 ? mid : mid + w, y: y + 12, width: Math.max(1, Math.abs(w)), height: 22,
                       class: "bar" + (p.grade === Math.max(...plans.filter((q) => q.group === g).map((q) => q.grade)) ? " is-accent" : "") }, svg);
          el("line", { x1: mid, y1: y + 6, x2: mid, y2: y + 40, class: "spark-axis" }, svg);
          text(svg, mid, y + 56, sc[j].toFixed(3), "c-tick", { "text-anchor": "middle" });
        });
      }
      text(svg, x0 + (3 * colW + 20) / 2, H - 6, `after ${k} tree${k === 1 ? "" : "s"}: mean NDCG@3 = ${R[k].mean_ndcg3.toFixed(3)}  (shaded: the first three places)`,
           "qc-caption", { "text-anchor": "middle" });
    }
    render(0);
    return { length: T.length, render };
  };
})(window);
