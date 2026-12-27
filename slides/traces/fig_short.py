"""fig_short.py — builders for the short deck (deck/short/*.html, page deck/short.html).

Traces are prefixed Q so they never collide with the main deck's:

  Q00  the short deck's roadmap (sections, slide ranges, minutes)
  Q01  a 3-qubit GHZ circuit becomes a tensor network, then an index graph
  Q02  an elimination order becomes a pairwise plan (QXTools order_to_contraction_plan) on the 4-tensor ring
  Q03  Jdrasil-style randomised greedy runs on a 6×8 grid: the best of several orders is kept
  Q04  MinFill with random ties on a 14-vertex graph       Q05  minfill_mrs on the same graph (traces/mrs.py)
  Q06  minfillbg_mrs on the 7×7 grid: bags built top-down, one component at a time
  Q07  how XGBoost ranks: a toy model on three groups of plans, one tree per click (needs xgboost: root .venv)
  Q08  MinFill on Q01's index graph, written down as a tree decomposition; the plan it gives and its ranks
  Q09  the NDCG@3 worked example, with labels turned into grades as the authors' code does

The circuit-to-network conversion follows the reproduction's `qctn.tn.build` (QXTools `convert_to_tnc`
conventions): one tensor per one-qubit gate, a two-qubit gate split by SVD into two tensors joined by a
virtual bond of dimension equal to the operator Schmidt rank, then one input tensor per qubit and one output
tensor per qubit. It is re-implemented here so the slides' venv needs no `qctn`; tests/test_short.py checks it
against `qctn` when that package is importable. Registered into figures.BUILDERS.
"""
from __future__ import annotations

import math

import numpy as np


def _fig():
    from . import figures
    return figures


# ---------------------------------------------------------------------------------------------------------
# Q00: roadmap of the short deck

SECTIONS = [  # (title, first slide, last slide, minutes)
    ("Why order matters", 2, 5, 5),
    ("Graph concepts", 7, 9, 5),
    ("Seven plan generators", 10, 17, 9),
    ("Features and the ranker", 18, 20, 5),
    ("Results and next steps", 21, 24, 6),
]


def Q00():
    rows = [{"title": t, "first": f, "last": l, "slides": l - f + 1, "minutes": m, "group": i + 1}
            for i, (t, f, l, m) in enumerate(SECTIONS)]
    return _fig().write_doc("Q00", "static", {"title": "Roadmap of the short deck"},
                            {"sections": rows, "total_minutes": sum(r["minutes"] for r in rows)})


# ---------------------------------------------------------------------------------------------------------
# Q01: GHZ_3 → tensor network → index graph

H = np.array([[1, 1], [1, -1]]) / math.sqrt(2)
CX = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]])  # basis |c t>, control first


def ghz_gates(n: int = 3):
    """QXTools `create_ghz_circuit(n)`: H on qubit 0, then CX(i → i+1). (name, control, target) per gate."""
    gates = [("H", None, 0)]
    gates += [("CX", i, i + 1) for i in range(n - 1)]
    return gates


def _prime(q: int, p: int) -> str:
    return f"q{q + 1}" + "′" * p


def split_two_qubit(u: np.ndarray):
    """U[(oc, ot), (ic, it)] → A[ot, it, v] · B[v, oc, ic] by SVD, keeping singular values > 1e-15
    (QXTools `decompose_gate`). Returns (A, B, chi)."""
    t = u.reshape(2, 2, 2, 2)                          # oc, ot, ic, it
    m = t.transpose(1, 3, 0, 2).reshape(4, 4)          # (ot, it) × (oc, ic)
    U, s, Vh = np.linalg.svd(m)
    chi = int(np.sum(s > 1e-15))
    r = np.sqrt(s[:chi])
    A = (U[:, :chi] * r).reshape(2, 2, chi)
    B = (r[:, None] * Vh[:chi]).reshape(chi, 2, 2)
    return A, B, chi


def ghz_network(n: int = 3):
    """Tensors in qctn order (t1, t2, ...): gates, then inputs, then outputs. Each tensor: indices (labels),
    data, the gate it comes from, and its position (column, qubit) in the circuit drawing."""
    plev = [0] * n
    tensors, nv = [], 0
    for col, (name, c, tq) in enumerate(ghz_gates(n), start=1):
        if name == "H":
            i, o = _prime(tq, plev[tq]), _prime(tq, plev[tq] + 1)
            plev[tq] += 1
            tensors.append({"indices": [o, i], "data": H, "gate": "H", "col": col, "qubit": tq})
        else:
            assert c is not None
            A, B, chi = split_two_qubit(CX)
            it, ic = _prime(tq, plev[tq]), _prime(c, plev[c])
            plev[tq] += 1
            plev[c] += 1
            ot, oc = _prime(tq, plev[tq]), _prime(c, plev[c])
            nv += 1
            v = f"v{nv}"
            tensors.append({"indices": [ot, it, v], "data": A, "gate": "CX target", "col": col, "qubit": tq, "chi": chi})
            tensors.append({"indices": [v, oc, ic], "data": B, "gate": "CX control", "col": col, "qubit": c, "chi": chi})
    zero = np.array([1.0, 0.0])
    last = len(ghz_gates(n)) + 1
    for q in range(n):
        tensors.append({"indices": [_prime(q, 0)], "data": zero, "gate": "input |0⟩", "col": 0, "qubit": q})
    for q in range(n):
        tensors.append({"indices": [_prime(q, plev[q])], "data": zero, "gate": "output ⟨0|", "col": last, "qubit": q})
    for k, t in enumerate(tensors, start=1):
        t["id"] = f"t{k}"
    return tensors


def contract_all(tensors) -> complex:
    """Dense contraction of the closed network with one einsum (every index appears on exactly two tensors)."""
    labels = sorted({i for t in tensors for i in t["indices"]})
    letter = {ix: chr(ord("a") + k) for k, ix in enumerate(labels)}
    spec = ",".join("".join(letter[i] for i in t["indices"]) for t in tensors) + "->"
    return complex(np.einsum(spec, *[t["data"] for t in tensors]))


def statevector_amplitude(n: int = 3) -> complex:
    """⟨0…0|C|0…0⟩ by direct simulation, as an independent check of `contract_all`."""
    psi = np.zeros(2 ** n)
    psi[0] = 1.0
    psi = psi.reshape([2] * n)
    for name, c, tq in ghz_gates(n):
        if name == "H":
            psi = np.moveaxis(np.tensordot(H, psi, axes=([1], [tq])), 0, tq)
        else:
            assert c is not None
            g = CX.reshape(2, 2, 2, 2)
            psi = np.moveaxis(np.tensordot(g, psi, axes=([2, 3], [c, tq])), [0, 1], [c, tq])
    return complex(psi.reshape(-1)[0])


def Q01(n: int = 3):
    tensors = ghz_network(n)
    dx, dy = 130.0, 110.0
    pos = {t["id"]: [t["col"] * dx, t["qubit"] * dy] for t in tensors}
    holders: dict[str, list[str]] = {}
    for t in tensors:
        for ix in t["indices"]:
            holders.setdefault(ix, []).append(t["id"])
    bonds = [[a, b, ix] for ix, (a, b) in holders.items()]
    ig_nodes = {ix: [(pos[a][0] + pos[b][0]) / 2, (pos[a][1] + pos[b][1]) / 2] for ix, (a, b) in holders.items()}
    ig_edges = sorted({tuple(sorted((x, y))) for t in tensors for i, x in enumerate(t["indices"])
                       for y in t["indices"][i + 1:]})
    gates = [{"name": name, "control": c, "target": tq, "col": col}
             for col, (name, c, tq) in enumerate(ghz_gates(n), start=1)]
    amp = contract_all(tensors)
    gate_tensors = [t for t in tensors if t["gate"].startswith(("H", "CX"))]
    steps = [
        "a circuit: H, then two CNOTs, applied to |000⟩",
        "each gate becomes a tensor; a CNOT is split into two tensors joined by a bond v",
        "the input |0⟩ and output ⟨0| on each wire become rank-1 tensors",
        "each wire segment becomes an index shared by the two tensors it joins",
        "index graph: one vertex per index, adjacent when a tensor carries both",
    ]
    body = {
        "n_qubits": n, "gates": gates, "last_col": len(gates) + 1,
        "tensors": {t["id"]: {"indices": t["indices"], "gate": t["gate"], "rank": len(t["indices"])} for t in tensors},
        "bonds": bonds, "virtual": sorted(ix for ix in holders if ix.startswith("v")),
        "index_graph": {"nodes": ig_nodes, "edges": [list(e) for e in ig_edges]},
        "steps": steps,
        "counts": {"tensors": len(tensors), "gate_tensors": len(gate_tensors), "boundary_tensors": 2 * n,
                   "indices": len(holders), "virtual": nv_count(holders), "ig_edges": len(ig_edges),
                   "chi": tensors[1]["chi"]},
        "amplitude": {"re": round(amp.real, 12), "im": round(amp.imag, 12), "abs2": round(abs(amp) ** 2, 12),
                      "re_txt": f"{amp.real:.4f}"},
    }
    return _fig().write_doc("Q01", "static", {"title": "GHZ_3 as a tensor network"}, body, nodes=pos)


def nv_count(holders) -> int:
    return sum(1 for ix in holders if ix.startswith("v"))


# ---------------------------------------------------------------------------------------------------------
# Q08: an elimination order is a tree decomposition; the plan it gives has max rank ≤ width


def ghz_index_graph(n: int = 3):
    import networkx as nx

    tensors = ghz_network(n)
    G = nx.Graph()
    for t in tensors:
        G.add_nodes_from(t["indices"])
        G.add_edges_from((x, y) for i, x in enumerate(t["indices"]) for y in t["indices"][i + 1:])
    return G, tensors


def bags_from_elimination(steps):
    """Bag t = {v_t} ∪ N_t(v_t); its parent is the bag of the first-eliminated vertex of N_t(v_t)."""
    when = {s["elim"]: t for t, s in enumerate(steps)}
    bags = []
    for t, s in enumerate(steps):
        later = [when[u] for u in s["nbrs"]]
        bags.append({"id": f"B{t + 1}", "elim": s["elim"], "vertices": [s["elim"], *s["nbrs"]],
                     "parent": f"B{min(later) + 1}" if later else None})
    return bags


def tree_layout(bags, dx=128.0, dy=74.0):
    """Root (no parent) on top, children below, leaves spread left to right in DFS order."""
    kids = {b["id"]: [] for b in bags}
    for b in bags:
        if b["parent"]:
            kids[b["parent"]].append(b["id"])
    roots = [b["id"] for b in bags if not b["parent"]]
    pos, slot = {}, [0]

    def place(v, depth):
        if not kids[v]:
            x = slot[0] * dx
            slot[0] += 1
        else:
            xs = [place(c, depth + 1) for c in kids[v]]
            x = sum(xs) / len(xs)
        pos[v] = [x, depth * dy]
        return x

    for r in roots:
        place(r, 0)
    return pos


def plan_from_order(order, tensors):
    """QXTools `order_to_contraction_plan` for plain bonds: for each index in the order, contract the two
    intermediates holding its tensors unless they are already one; result ranks counted on open indices."""
    holders = {}
    for t in tensors:
        for ix in t["indices"]:
            holders.setdefault(ix, []).append(t["id"])
    parent: dict[str, str] = {}
    members = {t["id"]: {t["id"]} for t in tensors}

    def find(x):
        while x in parent:
            x = parent[x]
        return x

    steps = []
    for i, ix in enumerate(order, start=1):
        a, b = (find(x) for x in holders[ix])
        if a == b:
            steps.append({"index": ix, "skipped": True})
            continue
        c = f"I{i}"
        parent[a] = parent[b] = c
        members[c] = members.pop(a) | members.pop(b)
        rank = sum(1 for j, hs in holders.items() if sum(h in members[c] for h in hs) == 1)
        steps.append({"index": ix, "skipped": False, "a": a, "b": b, "c": c, "rank": rank})
    return steps


def Q08(n: int = 3):
    from .core import eliminate

    G, tensors = ghz_index_graph(n)
    pos = Q01_positions(n)
    tr = eliminate(G, rule="minfill", seed=0)
    bags = bags_from_elimination(tr["steps"])
    order = [s["elim"] for s in tr["steps"]]
    plan = plan_from_order(order, tensors)
    made = [s for s in plan if not s["skipped"]]
    body = {**tr, "order": order, "bags": bags, "bag_pos": tree_layout(bags),
            "plan": {"steps": plan, "n_steps": len(made), "n_skipped": len(plan) - len(made),
                     "max_rank": max(s["rank"] for s in made),
                     "ranks": [s["rank"] for s in made]}}
    edges = [[a, b] for a, b in sorted(sorted(e) for e in G.edges())]
    return _fig().write_doc("Q08", "elimination",
                            {"title": "MinFill on the GHZ index graph as a tree decomposition", "rule": "minfill",
                             "seed": 0, "label_mode": "name"}, body, nodes=pos, edges=edges)


def Q01_positions(n: int = 3):
    """Index-graph positions of Q01 (bond midpoints), recomputed so Q08 doesn't depend on reading Q01's file."""
    tensors = ghz_network(n)
    dx, dy = 130.0, 110.0
    pos = {t["id"]: (t["col"] * dx, t["qubit"] * dy) for t in tensors}
    holders: dict[str, list[str]] = {}
    for t in tensors:
        for ix in t["indices"]:
            holders.setdefault(ix, []).append(t["id"])
    return {ix: [(pos[a][0] + pos[b][0]) / 2, (pos[a][1] + pos[b][1]) / 2] for ix, (a, b) in holders.items()}


# ---------------------------------------------------------------------------------------------------------
# Q02: order → pairwise plan on the ring (the shared last step of all seven generators)


def Q02():
    from . import graphs as gr

    T = gr.ring_tn()
    tensors = [{"id": t, "indices": sorted(T[t])} for t in sorted(T)]
    order = ["i", "j", "k", "l"]
    plan = plan_from_order(order, tensors)
    steps = []
    members = {t: [t] for t in T}
    for s in plan:
        if not s["skipped"]:
            members[s["c"]] = sorted(members.pop(s["a"]) + members.pop(s["b"]))
        steps.append({**s, "groups": {k: v for k, v in members.items()}})
    tg = {"nodes": {k: list(map(float, v)) for k, v in gr.RING_TENSOR_POS.items()},
          "bonds": [[a, b, lab] for a, b, lab in gr.RING_BONDS]}
    made = [s for s in plan if not s["skipped"]]
    return _fig().write_doc("Q02", "static", {"title": "From an elimination order to a pairwise plan"},
                            {"tensor_graph": tg, "order": order, "steps": steps,
                             "names": [s["c"] for s in made], "n_steps": len(made),
                             "skipped": [s["index"] for s in plan if s["skipped"]]})


# ---------------------------------------------------------------------------------------------------------
# Q03: randomised greedy runs (Jdrasil's upper-bound phase), best kept


JD_RUNS = [("minfill", s) for s in range(4)] + [("mindeg", s) for s in range(4, 8)]   # ties: seeded random


def Q03(rows: int = 6, cols: int = 8):
    import networkx as nx

    from .core import eliminate

    G = nx.convert_node_labels_to_integers(nx.grid_2d_graph(rows, cols), ordering="sorted", label_attribute="rc")
    pos = {v: [40.0 + 60 * G.nodes[v]["rc"][1], 40.0 + 60 * G.nodes[v]["rc"][0]] for v in G}
    runs, best = [], None
    for rule, seed in JD_RUNS:
        tr = eliminate(G, rule=rule, seed=seed)
        fills = [f for s in tr["steps"] for f in s["fill"]]
        r = {"rule": rule, "seed": seed, "width": tr["width"], "log2cost": round(tr["log2cost"], 3),
             "n_fill": len(fills), "fill": fills}
        runs.append(r)
        if best is None or (r["width"], r["log2cost"]) < (runs[best]["width"], runs[best]["log2cost"]):
            best = len(runs) - 1
    widths = [r["width"] for r in runs]
    return _fig().write_doc("Q03", "static", {"title": "Randomised greedy orders, best kept", "seeds": [s for _, s in JD_RUNS]},
                            {"runs": runs, "best": best, "best_width": runs[best]["width"],
                             "width_range": [min(widths), max(widths)], "grid": [rows, cols]},
                            nodes={str(v): p for v, p in pos.items()}, edges=[[str(a), str(b)] for a, b in G.edges()])


# ---------------------------------------------------------------------------------------------------------
# Q04 / Q05: MinFill with random ties against minfill_mrs's tie rule, on one 14-vertex graph

TIE_GRAPH = (14, 26, 24)       # networkx gnm_random_graph(n, m, seed): the first small graph where the rule helps
TIE_SEED = 1                   # the MinFill seed (of 0–9) with the widest result


def tie_graph():
    import networkx as nx

    n, m, s = TIE_GRAPH
    G = nx.gnm_random_graph(n, m, seed=s)
    pos = nx.kamada_kawai_layout(G)
    xy = {v: [round(220 + 190 * float(p[0]), 1), round(220 + 190 * float(p[1]), 1)] for v, p in pos.items()}
    return G, xy


def _elim_doc(fid, title, G, xy, tr, meta):
    edges = [[str(a), str(b)] for a, b in sorted(sorted(e) for e in G.edges())]
    steps = [{**st, "elim": str(st["elim"]), "nbrs": [str(u) for u in st["nbrs"]],
              "fill": [[str(a), str(b)] for a, b in st["fill"]]} for st in tr["steps"]]
    return _fig().write_doc(fid, "elimination", {"title": title, **meta}, {**tr, "steps": steps},
                            nodes={str(v): p for v, p in xy.items()}, edges=edges)


def Q04():
    from .core import eliminate

    G, xy = tie_graph()
    tr = eliminate(G, rule="minfill", seed=TIE_SEED)
    widths = [eliminate(G, rule="minfill", seed=k)["width"] for k in range(10)]
    tr = {**tr, "seed_widths": widths, "seed_range": [min(widths), max(widths)]}
    return _elim_doc("Q04", "MinFill, random ties", G, xy, tr,
                     {"rule": "minfill", "seed": TIE_SEED, "graph": list(TIE_GRAPH), "label_mode": "fill"})


def Q05():
    from . import mrs
    from .core import eliminate

    G, xy = tie_graph()
    order = mrs.minfill_mrs_order(G, sorted(G))
    tr = eliminate(G, order=order)
    return _elim_doc("Q05", "minfill_mrs: neighbour-future-degree ties", G, xy, tr,
                     {"rule": "minfill_mrs", "graph": list(TIE_GRAPH), "label_mode": "fill"})


# ---------------------------------------------------------------------------------------------------------
# Q06: minfillbg_mrs on the 7×7 grid

BG_STOP = 12   # bags built before a simulated SIGTERM, for the "stopped early" readout


def Q06(L: int = 7):
    import networkx as nx

    from . import mrs
    from .core import eliminate

    G = nx.convert_node_labels_to_integers(nx.grid_2d_graph(L, L), ordering="sorted", label_attribute="rc")
    nodes = sorted(G)
    pos = {str(v): [40.0 + 60 * G.nodes[v]["rc"][1], 40.0 + 60 * G.nodes[v]["rc"][0]] for v in G}
    ev = mrs.minfillbg_bags(G, nodes)
    stopped = mrs.minfillbg_bags(G, nodes, stop_after=BG_STOP)
    events = [{**e, "vertices": [str(v) for v in e["vertices"]], "separator": [str(v) for v in e["separator"]],
               "component": [str(v) for v in e["component"]]} for e in ev]
    widths = []
    for k in range(1, len(events) + 1):
        widths.append(mrs.bg_width(ev[:k]))
    minfill = min(eliminate(G, rule="minfill", seed=s)["width"] for s in range(10))
    dumped = [e for e in stopped if e["dumped"]]
    return _fig().write_doc("Q06", "static", {"title": "minfillbg_mrs on the 7×7 grid", "stop_after": BG_STOP},
                            {"events": events, "width_after": widths, "width": mrs.bg_width(ev),
                             "n_bags": len({e["bag"] for e in ev}), "minfill_width": minfill,
                             "stopped": {"after": BG_STOP, "width": mrs.bg_width(stopped),
                                         "largest_dump": max(len(e["vertices"]) for e in dumped) if dumped else 0,
                                         "n_dumped": len(dumped)}},
                            nodes=pos, edges=[[str(a), str(b)] for a, b in G.edges()])


# ---------------------------------------------------------------------------------------------------------
# Q07: XGBoost on toy ranking groups; Q09: NDCG@3 worked example

FEATURES2 = ["max_out_rank", "avg_asym"]   # two of the paper's feature names; the values below are toy data
BOOST = {"objective": "rank:ndcg", "eta": 0.3, "max_depth": 2, "min_child_weight": 0, "eval_metric": "ndcg@3",
         "seed": 0, "base_score": 0.0}
BOOST_ROUNDS = 4


def grades(labels) -> list[int]:
    """Integer grade per group, 0 for the worst label up to n−1 for the best: the authors'
    `invperm(sortperm(bloc)) .- 1` (Preliminar_getting_results.jl l. 238), as qctn.rank.train.relevance."""
    order = np.argsort(np.asarray(labels, dtype="float32"), kind="stable")
    return [int(x) for x in np.argsort(order, kind="stable")]


def ndcg_at(grades_in_rank_order, k: int = 3) -> float:
    """NDCG@k with gain 2^g − 1 and discount log2(r + 1), as XGBoost's ndcg@k."""
    def dcg(g):
        return sum((2 ** x - 1) / math.log2(r + 2) for r, x in enumerate(g[:k]))
    ideal = dcg(sorted(grades_in_rank_order, reverse=True))
    return dcg(list(grades_in_rank_order)) / ideal if ideal else 1.0


def toy_groups(n_groups: int = 3, n_plans: int = 5, seed: int = 3):
    rng = np.random.default_rng(seed)
    rank = rng.integers(8, 15, size=(n_groups, n_plans)).astype(float)
    asym = np.round(rng.uniform(0, 1, size=(n_groups, n_plans)), 2)
    speed = -0.6 * rank + 2.5 * asym + rng.normal(0, 0.3, size=(n_groups, n_plans))
    return rank, asym, speed


def _tree(node):
    if "leaf" in node:
        return {"leaf": round(node["leaf"], 4)}
    yes = next(c for c in node["children"] if c["nodeid"] == node["yes"])
    no = next(c for c in node["children"] if c["nodeid"] == node["no"])
    return {"feature": node["split"], "threshold": round(float(node["split_condition"]), 3),
            "yes": _tree(yes), "no": _tree(no)}


def _apply(tree, x):
    while "leaf" not in tree:
        tree = tree["yes"] if x[tree["feature"]] < tree["threshold"] else tree["no"]
    return tree["leaf"]


def Q07():
    import json as _json

    import xgboost as xgb

    rank, asym, speed = toy_groups()
    G, n = rank.shape
    gr_ = [grades(speed[g]) for g in range(G)]
    X = np.stack([rank.ravel(), asym.ravel()], 1)
    dm = xgb.DMatrix(X, label=np.array(gr_).ravel(), feature_names=FEATURES2)
    dm.set_group([n] * G)
    log: dict = {}
    model = xgb.train(BOOST, dm, BOOST_ROUNDS, evals=[(dm, "train")], evals_result=log, verbose_eval=False)
    trees = [_tree(_json.loads(t)) for t in model.get_dump(dump_format="json")]
    plans = [{"group": g, "name": f"P{i + 1}", "max_out_rank": rank[g, i], "avg_asym": float(asym[g, i]), "grade": gr_[g][i]}
             for g in range(G) for i in range(n)]
    rounds = []
    for t in range(BOOST_ROUNDS + 1):
        sc = [round(sum(_apply(tr, p) for tr in trees[:t]), 4) for p in plans]
        per = []
        for g in range(G):
            idx = sorted(range(g * n, (g + 1) * n), key=lambda j: (-sc[j], j))
            per.append(round(ndcg_at([plans[j]["grade"] for j in idx]), 4))
        rounds.append({"scores": sc, "ndcg3": per, "mean_ndcg3": round(float(np.mean(per)), 4)})
    return _fig().write_doc("Q07", "static", {"title": "XGBoost on toy ranking groups", "params": BOOST, "toy": True},
                            {"features": FEATURES2, "plans": plans, "trees": trees, "rounds": rounds,
                             "xgb_ndcg3": [round(v, 4) for v in log["train"]["ndcg@3"]], "n_groups": G, "n_plans": n,
                             "n_rounds": BOOST_ROUNDS})


def Q09():
    """Slide 20: seven plans with grades 0–6; the model's top three have grades 6, 4, 5."""
    picked = [6, 4, 5]
    rest = [g for g in range(6, -1, -1) if g not in picked]
    ranked = picked + rest
    dcg = [(2 ** g - 1) / math.log2(r + 2) for r, g in enumerate(ranked[:3])]
    ideal = [(2 ** g - 1) / math.log2(r + 2) for r, g in enumerate(sorted(ranked, reverse=True)[:3])]
    example_labels = [0.69, 0.81, 0.52, 1.10, 0.93, 0.74, 0.88]     # log(1 + Sp) of seven plans (illustrative)
    return _fig().write_doc("Q09", "static", {"title": "NDCG@3 worked example"},
                            {"grades_ranked": ranked, "top3": picked, "ideal_top3": sorted(ranked, reverse=True)[:3],
                             "dcg_terms": [round(x, 2) for x in dcg], "dcg": round(sum(dcg), 2),
                             "idcg_terms": [round(x, 2) for x in ideal], "idcg": round(sum(ideal), 2),
                             "ndcg3": round(sum(dcg) / sum(ideal), 3),
                             "labels": example_labels, "label_grades": grades(example_labels)})


NEEDS = {"Q07": "xgboost"}   # builders that need a module the slides' own venv doesn't have


BUILDERS = {f.__name__: f for f in [Q00, Q01, Q02, Q03, Q04, Q05, Q06, Q07, Q08, Q09]}
