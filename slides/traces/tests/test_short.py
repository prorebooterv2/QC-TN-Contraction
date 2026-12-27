"""Numbers shown in the short deck (deck/short/*.html → deck/short.html). Data freshness for the Q traces is
covered by test_figures.test_data_file_is_current, which runs every builder."""
import json
import math
import re
from pathlib import Path

import networkx as nx
import pytest

from traces import fig_short, figures

DATA = figures.DATA
SHORT = Path(__file__).resolve().parents[2] / "deck" / "short"


def load(fid):
    return json.loads((DATA / f"{fid}.json").read_text())


def short_sections():
    """Top-level slide ids of the short deck, in build order."""
    from export.build_deck import SHORT_ORDER  # noqa: PLC0415

    ids = []
    for part in SHORT_ORDER:
        f = SHORT / f"{part}.html"
        if f.exists():
            ids += re.findall(r'<section[^>]*\bid="(q\d+)"', f.read_text())
    return ids


def test_Q00_roadmap_matches_the_deck():                  # slide 6
    d = load("Q00")
    secs = d["sections"]
    assert [s["group"] for s in secs] == list(range(1, len(secs) + 1))
    assert all(a["last"] < b["first"] for a, b in zip(secs, secs[1:]))
    assert d["total_minutes"] == 30
    ids = short_sections()
    built = len(ids)
    # every section's slides exist once the deck is complete; until then only check what is built
    for s in secs:
        if s["last"] <= built:
            assert all(ids[i - 1].startswith("q") for i in range(s["first"], s["last"] + 1))


def test_Q01_ghz_network():                                # slide 5
    d = load("Q01")
    c = d["counts"]
    assert c == {"tensors": 11, "gate_tensors": 5, "boundary_tensors": 6, "indices": 10, "virtual": 2,
                 "ig_edges": 13, "chi": 2}
    assert len(d["bonds"]) == c["indices"]                 # closed network: every index on exactly two tensors
    assert abs(d["amplitude"]["re"] - 1 / math.sqrt(2)) < 1e-12 and d["amplitude"]["im"] == 0
    assert d["amplitude"]["re_txt"] == "0.7071"
    assert len(d["steps"]) == 5


def test_Q01_contraction_equals_statevector():
    t = fig_short.ghz_network(3)
    assert abs(fig_short.contract_all(t) - fig_short.statevector_amplitude(3)) < 1e-12
    for n in (2, 4):
        assert abs(fig_short.contract_all(fig_short.ghz_network(n)) - fig_short.statevector_amplitude(n)) < 1e-12


def test_Q01_index_graph_is_the_line_graph():
    d = load("Q01")
    TG = nx.MultiGraph()
    TG.add_edges_from((a, b, lab) for a, b, lab in d["bonds"])
    L = nx.Graph()
    L.add_nodes_from(lab for _, _, lab in d["bonds"])
    for v in TG:
        labs = [k for _, _, k in TG.edges(v, keys=True)]
        L.add_edges_from((x, y) for i, x in enumerate(labs) for y in labs[i + 1:])
    assert sorted(sorted(e) for e in L.edges()) == sorted(sorted(e) for e in d["index_graph"]["edges"])


def test_Q01_matches_qctn():
    """Same tensors, in the same order, as the reproduction's qctn.tn.build (QXTools convert_to_tnc)."""
    qb = pytest.importorskip("qctn.builders")
    qt = pytest.importorskip("qctn.tn")
    tn = qt.build(qb.ghz(3))

    def name(ix):
        tag, p = ix
        return f"v{p}" if tag == "v" else "q" + tag.removeprefix("Qubit") + "′" * p

    ours = {t["id"]: t["indices"] for t in fig_short.ghz_network(3)}
    assert {k: [name(i) for i in v] for k, v in tn.tensors.items()} == ours


def test_Q08_tree_decomposition():                         # slide 9
    d = load("Q08")
    G = nx.Graph()
    G.add_edges_from(d["edges"])
    bags = {b["id"]: set(b["vertices"]) for b in d["bags"]}
    T = nx.Graph()
    T.add_nodes_from(bags)
    T.add_edges_from((b["id"], b["parent"]) for b in d["bags"] if b["parent"])
    assert nx.is_tree(T)
    assert set().union(*bags.values()) == set(G)
    assert all(any({u, v} <= B for B in bags.values()) for u, v in G.edges())
    for v in G:
        assert nx.is_connected(T.subgraph([b for b, B in bags.items() if v in B]))
    assert max(len(B) for B in bags.values()) - 1 == d["width"] == 2


def test_Q08_width_bounds_plan_rank():
    d = load("Q08")
    p = d["plan"]
    assert p["max_rank"] == 2 <= d["width"]
    assert p["n_steps"] == 10 and p["n_skipped"] == 0       # the GHZ tensor graph is a tree: no bond is skipped
    for s, step in zip(d["steps"], p["steps"]):
        assert step["index"] == s["elim"]
        assert step["rank"] <= len(s["nbrs"])


# ---------------------------------------------------------------------------------------------- generators

SOLVERS = Path(__file__).resolve().parents[3] / "external" / "solvers"


def binary_width(name, G, nodes):
    """Width printed by the PACE binary built by scripts/setup_solvers.sh (skip if it isn't built)."""
    import subprocess

    exe = SOLVERS / name / name
    if not exe.exists():
        pytest.skip(f"{name} not built (scripts/setup_solvers.sh)")
    idx = {v: i + 1 for i, v in enumerate(nodes)}
    es = sorted(sorted((idx[a], idx[b])) for a, b in G.edges())
    gr = f"p tw {len(nodes)} {len(es)}\n" + "".join(f"{a} {b}\n" for a, b in es)
    out = subprocess.run([str(exe)], input=gr, capture_output=True, text=True, timeout=120).stdout
    s = next(line for line in out.splitlines() if line.startswith("s ")).split()
    return int(s[3]) - 1


def test_Q02_order_to_plan_on_the_ring():                  # slide 17
    d = load("Q02")
    assert d["order"] == ["i", "j", "k", "l"] and d["names"] == ["I1", "I2", "I3"] and d["skipped"] == ["l"]
    made = [s for s in d["steps"] if not s["skipped"]]
    assert [(s["a"], s["b"]) for s in made] == [("A", "B"), ("I1", "C"), ("I2", "D")]
    assert [s["rank"] for s in made] == [2, 2, 0]
    assert d["steps"][-1]["groups"] == {"I3": ["A", "B", "C", "D"]}


def test_Q03_randomised_runs():                            # slide 14
    d = load("Q03")
    w = [r["width"] for r in d["runs"]]
    assert len(w) == 8 and d["width_range"] == [min(w), max(w)] == [6, 8]
    assert d["best"] == w.index(min(w)) and d["best_width"] == 6


def test_Q04_Q05_tie_rule():                               # slide 15
    a, b = load("Q04"), load("Q05")
    assert a["width"] == 5 and b["width"] == 4 and a["seed_range"] == [4, 5]
    assert a["seed_widths"][a["meta"]["seed"]] == max(a["seed_widths"])
    assert a["nodes"] == b["nodes"] and a["edges"] == b["edges"]


def test_Q05_matches_the_binary():
    from traces import mrs

    G, _ = fig_short.tie_graph()
    assert binary_width("minfill_mrs", G, sorted(G)) == load("Q05")["width"]
    assert [s["elim"] for s in load("Q05")["steps"]] == [str(v) for v in mrs.minfill_mrs_order(G, sorted(G))]


def test_Q06_minfillbg_on_the_grid():                      # slide 16
    d = load("Q06")
    assert d["width"] == 7 and d["minfill_width"] == 8 and d["n_bags"] == len(d["events"]) == 42
    assert d["width_after"][-1] == d["width"]
    assert d["stopped"] == {"after": 12, "width": 35, "largest_dump": 36, "n_dumped": 2}
    # the final bags form a tree decomposition of the grid
    G = nx.Graph()
    G.add_edges_from(d["edges"])
    bags = {e["bag"]: set(e["vertices"]) for e in d["events"]}
    T = nx.Graph()
    T.add_nodes_from(bags)
    T.add_edges_from((e["bag"], e["parent"]) for e in d["events"] if e["parent"] is not None)
    assert nx.is_tree(T)
    assert all(any({u, v} <= B for B in bags.values()) for u, v in G.edges())
    for v in G:
        assert nx.is_connected(T.subgraph([b for b, B in bags.items() if v in B]))


@pytest.mark.parametrize("L", [4, 5, 6, 7])
def test_mrs_widths_match_the_binaries(L):
    from traces import mrs
    from traces.core import eliminate

    G = nx.convert_node_labels_to_integers(nx.grid_2d_graph(L, L), ordering="sorted")
    nodes = sorted(G)
    assert eliminate(G, order=mrs.minfill_mrs_order(G, nodes))["width"] == binary_width("minfill_mrs", G, nodes)
    assert mrs.bg_width(mrs.minfillbg_bags(G, nodes)) == binary_width("minfillbg_mrs", G, nodes)


# ---------------------------------------------------------------------------------------------- ranker

def test_Q07_boosting_scores():                            # slide 19
    d = load("Q07")
    assert d["meta"]["toy"] is True and d["n_rounds"] == len(d["trees"]) == 4
    means = [r["mean_ndcg3"] for r in d["rounds"]]
    assert means[1:] == d["xgb_ndcg3"]                     # our NDCG@3 from the dumped trees = xgboost's own eval
    assert means[-1] == 1.0 and all(a <= b for a, b in zip(means, means[1:]))
    for r in d["rounds"]:
        assert len(r["scores"]) == d["n_groups"] * d["n_plans"]


def test_Q07_trees_reproduce_xgboost_predictions():
    xgb = pytest.importorskip("xgboost")
    import numpy as np

    d = load("Q07")
    rank, asym, speed = fig_short.toy_groups()
    X = np.stack([rank.ravel(), asym.ravel()], 1)
    dm = xgb.DMatrix(X, label=np.array([fig_short.grades(s) for s in speed]).ravel(), feature_names=fig_short.FEATURES2)
    dm.set_group([d["n_plans"]] * d["n_groups"])
    m = xgb.train(fig_short.BOOST, dm, fig_short.BOOST_ROUNDS)
    pred = m.predict(dm)
    assert max(abs(a - b) for a, b in zip(pred, d["rounds"][-1]["scores"])) < 1e-3


def test_Q09_ndcg_example():                               # slide 20
    d = load("Q09")
    assert d["top3"] == [6, 4, 5] and d["ideal_top3"] == [6, 5, 4]
    assert d["dcg"] == 87.96 and d["idcg"] == 90.06 and d["ndcg3"] == 0.977
    assert sorted(d["label_grades"]) == list(range(len(d["labels"])))
    assert d["label_grades"][d["labels"].index(max(d["labels"]))] == len(d["labels"]) - 1


def test_Q09_grades_match_qctn():
    pd = pytest.importorskip("pandas")
    train = pytest.importorskip("qctn.rank.train")
    d = load("Q09")
    df = pd.DataFrame({"base_id": [0] * len(d["labels"]), "label": d["labels"]})
    assert list(train.relevance(df)) == d["label_grades"]
