"""mrs.py — the two Jégou–Kanso–Terrioux PACE 2017 heuristics, re-implemented for the slides.

Read from their sources at the commits scripts/setup_solvers.sh pins (external/solvers/minfill_mrs, minfillbg_mrs):

minfill_mrs (main.cpp, tie_break_min_fill_triangulation.cpp, neighbor_future_degree_tie_break_policy.cpp)
  One MinFill elimination. A vertex whose elimination adds no edge (simplicial) is taken at once, from a
  stack. Otherwise the vertex with the fewest fill edges; ties go to the smallest "neighbour future degree":
  max(deg v, max over live neighbours u of deg u − 1), then the smaller live degree, then the smaller degree in
  the filled graph, then the smaller vertex number. The order is written out as a tree decomposition.

minfillbg_mrs (enhanced_heuristic_tree_decomposition.cpp, min_fill_first_cluster_heuristic.cpp,
               tie_break_min_fill_next_vertices_heuristic.cpp)
  Builds the decomposition top-down, one connected component at a time, without a global order:
    1. first bag: the first vertex with the fewest fill edges, plus its neighbours;
    2. for every connected component X left over, with neighbourhood V in its parent bag: make V a clique,
       run the MinFill above on G[X ∪ V], and take as the new bag the elimination clique that contains V;
    3. repeat on the components of X minus the new bag.
  On SIGTERM the remaining component is put into one bag as it is (`has_received_signal`), which is why a
  stopped run prints a few huge bags.

Vertices are numbered 0..n−1 in the order given (the .gr numbering). Widths are checked against the binaries in
tests/test_short.py.
"""
from __future__ import annotations


def _fill(adj, live, v):
    nb = [u for u in adj[v] if u in live]
    return sum(1 for i in range(len(nb)) for j in range(i + 1, len(nb)) if nb[j] not in adj[nb[i]])


def mrs_minfill(adj: dict[int, list[int]], available: set[int]):
    """minfill_mrs on the graph `adj` restricted to `available`. `adj` maps a vertex to its neighbours in
    insertion order (it is copied). Returns (order, nbrs): the elimination order and, per eliminated vertex,
    its live neighbours at that moment (fill included)."""
    g = {v: [u for u in adj[v] if u in available] for v in sorted(available)}
    gs = {v: set(n) for v, n in g.items()}
    live = set(available)
    order, nbrs = [], {}
    stack = [v for v in sorted(available) if _fill(gs, live, v) == 0]
    in_stack = set(stack)

    def futdeg(x):
        return sum(1 for u in g[x] if u in live)

    def eliminate(v):
        nb = [u for u in g[v] if u in live]
        nbrs[v] = list(nb)
        order.append(v)
        live.discard(v)
        for i, a in enumerate(nb):
            for b in nb[i + 1:]:
                if b not in gs[a]:
                    g[a].append(b); g[b].append(a); gs[a].add(b); gs[b].add(a)
        for u in nb:
            if u not in in_stack and _fill(gs, live, u) == 0:
                stack.append(u)
                in_stack.add(u)

    while live:
        while stack:
            v = stack.pop()
            in_stack.discard(v)
            if v in live and _fill(gs, live, v) == 0:
                eliminate(v)
        if not live:
            break
        cand = [v for v in sorted(live) if _fill(gs, live, v) > 0]
        best = min(_fill(gs, live, v) for v in cand)
        ties = [v for v in cand if _fill(gs, live, v) == best]

        def key(v):
            fv = futdeg(v)
            md = max([fv] + [futdeg(u) - 1 for u in g[v] if u in live])
            return (md, fv, len(g[v]), v)

        eliminate(min(ties, key=key))
    return order, nbrs


def minfill_mrs_order(G, nodes):
    """Elimination order of minfill_mrs on networkx graph G, vertices numbered by their position in `nodes`."""
    idx = {v: i for i, v in enumerate(nodes)}
    adj = {i: [] for i in range(len(nodes))}
    for a, b in sorted(sorted((idx[a], idx[b])) for a, b in G.edges()):
        adj[a].append(b); adj[b].append(a)
    order, _ = mrs_minfill(adj, set(adj))
    return [nodes[i] for i in order]


def _components(adj, verts, cluster):
    """Connected components of adj[verts − cluster], found by DFS from the smallest vertex, each with its
    neighbourhood in `cluster`."""
    rest = set(verts) - set(cluster)
    seen, out = set(), []
    for x in sorted(rest):
        if x in seen:
            continue
        comp, nbh, todo = [], set(), [x]
        seen.add(x)
        while todo:
            v = todo.pop()
            comp.append(v)
            for u in adj[v]:
                if u in cluster:
                    nbh.add(u)
                elif u in rest and u not in seen:
                    seen.add(u)
                    todo.append(u)
        out.append((sorted(comp), sorted(nbh)))
    return out


def minfillbg_bags(G, nodes, stop_after: int | None = None):
    """minfillbg_mrs on G. Returns the list of events, one per bag decision:
    {"bag": id, "vertices", "separator", "parent", "component", "extends_parent", "dumped"}.
    `stop_after=k`: after k bags, every remaining component becomes one bag as it is (a SIGTERM)."""
    idx = {v: i for i, v in enumerate(nodes)}
    n = len(nodes)
    adj = {i: [] for i in range(n)}
    for a, b in sorted(sorted((idx[a], idx[b])) for a, b in G.edges()):
        adj[a].append(b); adj[b].append(a)
    cur = {v: list(ns) for v, ns in adj.items()}       # current_g: accumulates the separator cliques
    alls = set(range(n))
    fills = {v: _fill({u: set(adj[u]) for u in adj}, alls, v) for v in range(n)}
    x = min(range(n), key=lambda v: (fills[v], v))
    first = [x] + list(adj[x])
    bags = {0: list(first)}
    events = [{"bag": 0, "vertices": sorted(first), "separator": [], "parent": None, "component": sorted(alls),
               "extends_parent": False, "dumped": False}]
    stack = [(comp, 0, sep) for comp, sep in _components(adj, alls, set(first))]
    while stack:
        X, parent, V = stack.pop()
        if len(V) == len(bags[parent]):
            bid, extends = parent, True
            cl = list(bags[parent])
        else:
            bid, extends = len(bags), False
            cl = list(V)
        stopped = stop_after is not None and len(events) >= stop_after
        if stopped:
            cl += [v for v in X if v not in cl]
        else:
            for i, a in enumerate(V):
                for b in V[i + 1:]:
                    if b not in cur[a]:
                        cur[a].append(b); cur[b].append(a)
            order, nb = mrs_minfill(cur, set(X) | set(V))
            pos = {v: i for i, v in enumerate(order)}
            first_sep = min(V, key=lambda v: pos[v])
            v = next((u for u in order[:pos[first_sep]] if all(s in nb[u] for s in V)), None)
            if v is None:
                v = first_sep
                add = nb[v]
            else:
                add = [v] + nb[v]
            cl += [u for u in add if u not in cl]
        bags[bid] = cl
        events.append({"bag": bid, "vertices": sorted(cl), "separator": sorted(V), "parent": None if extends else parent,
                       "component": sorted(X), "extends_parent": extends, "dumped": stopped})
        if not stopped:
            stack += [(c, bid, s) for c, s in _components(adj, set(X) | set(V), set(cl))]
    named = [{**e, "vertices": [nodes[i] for i in e["vertices"]], "separator": [nodes[i] for i in e["separator"]],
              "component": [nodes[i] for i in e["component"]]} for e in events]
    return named


def bg_width(events) -> int:
    final = {}
    for e in events:
        final[e["bag"]] = e["vertices"]
    return max(len(b) for b in final.values()) - 1
