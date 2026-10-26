"""Sensitivity report for a min-cost flow problem (reference).

All quantities are properties of the optimal-cost function V and of the set of
optimal flows, not of whichever optimal flow / optimal dual a solver returns.
With integer data these are integers (network matrices are totally unimodular).

* flow_min / flow_max: range of the arc's flow over all optimal flows.  The set
  of optimal flows is the set of feasible flows complementary to one optimal
  dual; within it, the flow on an arc can move by exactly as much as can be
  re-routed around it through zero-reduced-cost arcs (a max-flow).
* raise / lower / query rates: one-sided directional derivatives of V.  For a
  linear program V'(d) = max over optimal duals of the dual change, which by
  duality is the optimal value of the first-order ("tangent") problem at any one
  optimal flow x: re-route the change d using arcs strictly inside their bounds
  freely, arcs at a bound only away from it, and capacity changes only where
  the capacity binds.  Infeasible tangent problem = the perturbed problem is
  infeasible for every small step (reported as null).
* cost_low / cost_high: V is concave and piecewise linear in one arc's cost.
  Going up from the current cost, its slope is flow_min; the next breakpoint is
  where re-routing flow away from the arc starts to pay, i.e. the cheapest
  residual path around the arc in an optimal flow that already carries only
  flow_min on it.  Symmetrically going down with flow_max.
* corridors: flow_min/flow_max for the *sum* of flow over a named group of
  arcs, again over all optimal flows at once.  This is not the sum of each
  arc's own flow_min/flow_max -- those individual extremes usually spend the
  same slack in the rest of the network twice and aren't jointly reachable.
  It reduces to one more min-cost flow on the same zero-reduced-cost residual
  graph, scoring +-1 per unit routed through a group arc's own residual edges
  and 0 elsewhere.
"""
import heapq
from collections import deque

from .flow import min_cost_flow


def _max_flow(n, edges, s, t, limit):
    """edges: list of [u, v, cap] (mutated). Returns (value, per-edge flow)."""
    adj = [[] for _ in range(n)]
    to, cap = [], []
    for u, v, c in edges:
        adj[u].append(len(to)); to.append(v); cap.append(c)
        adj[v].append(len(to)); to.append(u); cap.append(0)
    total = 0
    while total < limit:
        prev = [-1] * n
        prev[s] = -2
        q = deque([s])
        while q and prev[t] == -1:
            u = q.popleft()
            for e in adj[u]:
                if cap[e] > 0 and prev[to[e]] == -1:
                    prev[to[e]] = e
                    q.append(to[e])
        if prev[t] == -1:
            break
        push, v = limit - total, t
        while v != s:
            e = prev[v]; push = min(push, cap[e]); v = to[e ^ 1]
        v = t
        while v != s:
            e = prev[v]; cap[e] -= push; cap[e ^ 1] += push; v = to[e ^ 1]
        total += push
    return total, [edges[i][2] - cap[2 * i] for i in range(len(edges))]


def _shortest(n, x, arcs, skip, src, dst, pot):
    """Cheapest residual path src->dst for the optimal flow x, not using arc
    `skip`.  Every optimal flow is complementary to the optimal potentials, so
    all residual reduced costs are >= 0 and Dijkstra on them is exact."""
    adj = [[] for _ in range(n)]
    for k, (t, h, u, c) in enumerate(arcs):
        if k == skip:
            continue
        if x[k] < u:
            adj[t].append((h, c + pot[t] - pot[h]))
        if x[k] > 0:
            adj[h].append((t, -c + pot[h] - pot[t]))
    dist = [None] * n
    dist[src] = 0
    heap = [(0, src)]
    while heap:
        d, v = heapq.heappop(heap)
        if d > dist[v]:
            continue
        if v == dst:
            break
        for w, rcost in adj[v]:
            nd = d + rcost
            if dist[w] is None or nd < dist[w]:
                dist[w] = nd
                heapq.heappush(heap, (nd, w))
    if dist[dst] is None:
        return None
    return dist[dst] - pot[src] + pot[dst]


def _face_edges(arcs, x, rc, skip):
    edges, owner = [], []
    for k, (t, h, u, c) in enumerate(arcs):
        if k == skip or rc[k] != 0:
            continue
        if x[k] < u:
            edges.append([t, h, u - x[k]]); owner.append((k, 1))
        if x[k] > 0:
            edges.append([h, t, x[k]]); owner.append((k, -1))
    return edges, owner


def _reroute(n, arcs, x, rc, k, src, dst, limit):
    edges, owner = _face_edges(arcs, x, rc, k)
    val, fl = _max_flow(n, edges, src, dst, limit)
    y = list(x)
    for (j, sgn), f in zip(owner, fl):
        y[j] += sgn * f
    return val, y


def _corridor_delta(n, arcs, x, rc, idxs, want_max):
    """How far the combined flow on a named group of arcs can move from its
    current total, over all optimal flows at once.  Every optimal flow differs
    from x by a circulation confined to the zero-reduced-cost residual graph
    (the same graph flow_min/flow_max reroute through, arc by arc); the most
    the group's total can move by is the best-payoff circulation in that
    graph, scoring +1 per unit pushed the 'increase' way through a group arc's
    own residual edge and -1 per unit pushed the 'decrease' way -- itself just
    another min-cost flow, with zero supply everywhere, on the same solver."""
    edges, owner = _face_edges(arcs, x, rc, -1)
    group = set(idxs)
    sign = -1 if want_max else 1  # minimizing this cost maximizes (or minimizes) the group's total
    targs = [(u, v, 0, cap, sign * osgn if j in group else 0)
             for (j, osgn), (u, v, cap) in zip(owner, edges)]
    res = min_cost_flow(n, targs, [0] * n)
    paid = 0 if res is None else res[0]
    return -paid if want_max else paid


def _tangent(n, arcs, x, d_supply, d_cap):
    big = sum(abs(v) for v in d_supply) + sum(abs(v) for v in d_cap) + 1
    targs = []
    for k, (t, h, u, c) in enumerate(arcs):
        du = d_cap[k]
        if x[k] == 0 and u == 0:
            lo, hi = 0, du
        elif x[k] == 0:
            lo, hi = 0, big
        elif x[k] == u:
            lo, hi = -big, du
        else:
            lo, hi = -big, big
        if lo > hi:
            return None
        targs.append((t, h, lo, hi, c))
    res = min_cost_flow(n, targs, list(d_supply))
    return None if res is None else res[0]


def report(problem):
    n = problem["nodes"]
    supply = problem["supply"]
    arcs = [(a["tail"], a["head"], a["capacity"], a["cost"]) for a in problem["arcs"]]
    m = len(arcs)
    base = min_cost_flow(n, [(t, h, 0, u, c) for t, h, u, c in arcs], supply)
    if base is None:
        raise ValueError("infeasible network")
    V, x, pot = base
    rc = [c + pot[t] - pot[h] for t, h, u, c in arcs]
    zero_supply = [0] * n
    out_arcs = []
    for k, (t, h, u, c) in enumerate(arcs):
        if rc[k] == 0 and x[k] > 0:
            dec, y_min = _reroute(n, arcs, x, rc, k, t, h, x[k])
            y_min[k] -= dec
        else:
            dec, y_min = 0, x
        if rc[k] == 0 and x[k] < u:
            inc, y_max = _reroute(n, arcs, x, rc, k, h, t, u - x[k])
            y_max[k] += inc
        else:
            inc, y_max = 0, x
        fmin, fmax = x[k] - dec, x[k] + inc
        if fmax < u:
            raise_rate = 0
        else:
            dcap = [0] * m; dcap[k] = 1
            raise_rate = _tangent(n, arcs, x, zero_supply, dcap)
        if u == 0:
            lower_rate = None
        elif fmax < u:
            lower_rate = 0
        else:
            dcap = [0] * m; dcap[k] = -1
            lower_rate = _tangent(n, arcs, x, zero_supply, dcap)
        if fmin == 0:
            high = None
        else:
            high = _shortest(n, y_min, arcs, k, t, h, pot)
        if fmax == u:
            low = None
        else:
            p = _shortest(n, y_max, arcs, k, h, t, pot)
            low = None if p is None else -p
        out_arcs.append({"id": problem["arcs"][k]["id"], "flow_min": fmin, "flow_max": fmax,
                         "raise": raise_rate, "lower": lower_rate,
                         "cost_low": low, "cost_high": high})
    out_q = []
    for q in problem.get("queries", []):
        ds = [0] * n
        dc = [0] * m
        for v, dv in q.get("supply", []):
            ds[v] += dv
        for k, dv in q.get("capacity", []):
            dc[k] += dv
        out_q.append({"id": q["id"], "rate": _tangent(n, arcs, x, ds, dc) if sum(ds) == 0 else None})
    out_c = []
    for cdef in problem.get("corridors", []):
        idxs = cdef["arcs"]
        base = sum(x[j] for j in idxs)
        dmin = _corridor_delta(n, arcs, x, rc, idxs, want_max=False)
        dmax = _corridor_delta(n, arcs, x, rc, idxs, want_max=True)
        out_c.append({"id": cdef["id"], "flow_min": base + dmin, "flow_max": base + dmax})
    return {"cost": V, "arcs": out_arcs, "queries": out_q, "corridors": out_c}
