"""Capacity-planning sensitivity report for a min-cost flow network.

The report is derived from the optimal flow and node potentials returned by
``flow.min_cost_flow``.  All sensitivity quantities describe properties of the
optimal-cost function V and of the set of optimal flows.

Key facts used below:

* An arc's reduced cost is ``cost + potential[tail] - potential[head]``.
  In any optimal flow, reduced costs are >= 0 for empty arcs, <= 0 for
  saturated arcs, and 0 for arcs strictly between their bounds.
* The set of optimal flows is exactly the set of feasible flows complementary
  to any one optimal dual.  Two optimal flows differ only by circulations in
  the zero-reduced-cost residual subgraph.
* flow_min / flow_max are the smallest and largest amounts the arc carries
  across all optimal flows; they bound the range by how much can be rerouted
  around the arc on zero-reduced-cost paths.
* raise / lower / query rates are one-sided directional derivatives of V,
  computed via the tangent LP at the current optimal flow.
* cost_low / cost_high give the cost range over which V is affine in one
  arc's cost.  The breakpoint is the cheapest residual path around the arc
  (skipping it) in the current optimal flow.
"""
import heapq
from collections import deque

from .flow import min_cost_flow


def _max_flow(n, edges, s, t, limit):
    """BFS max-flow (Edmonds-Karp). ``edges`` is a list of [u, v, cap] and is
    mutated to reflect residual capacity.  Returns (value, per-edge flow)."""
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
    """Cheapest path src->dst in the residual of flow x, not using arc skip.
    All residual reduced costs are >= 0 (complementary slackness), so
    Dijkstra on reduced costs is exact here."""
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
    """Residual edges of the zero-reduced-cost subgraph, excluding arc skip."""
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
    """Send up to limit units of flow from src to dst on the zero-rc subgraph
    (excluding arc k).  Returns (amount rerouted, new flow vector)."""
    edges, owner = _face_edges(arcs, x, rc, k)
    val, fl = _max_flow(n, edges, src, dst, limit)
    y = list(x)
    for (j, sgn), f in zip(owner, fl):
        y[j] += sgn * f
    return val, y


def _tangent(n, arcs, x, d_supply, d_cap):
    """Rate of change of V in direction (d_supply, d_cap), via the tangent LP."""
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
        # flow_min: reroute as much flow as possible around arc k (tail->head)
        # on the zero-rc subgraph to find the minimum flow on k over optimal flows.
        if rc[k] == 0 and x[k] > 0:
            dec, y_min = _reroute(n, arcs, x, rc, k, t, h, x[k])
            y_min[k] -= dec
        else:
            dec, y_min = 0, list(x)

        # flow_max: reroute as much flow as possible toward arc k (head->tail)
        # on the zero-rc subgraph to find the maximum flow on k over optimal flows.
        if rc[k] == 0 and x[k] < u:
            inc, y_max = _reroute(n, arcs, x, rc, k, h, t, u - x[k])
            y_max[k] += inc
        else:
            inc, y_max = 0, list(x)

        fmin, fmax = x[k] - dec, x[k] + inc

        # raise_rate: rate of change of V when capacity is raised.
        if fmax < u:
            raise_rate = 0
        else:
            dcap = [0] * m; dcap[k] = 1
            raise_rate = _tangent(n, arcs, x, zero_supply, dcap)

        # lower_rate: rate of change of V when capacity is lowered.
        if u == 0:
            lower_rate = None
        elif fmax < u:
            lower_rate = 0
        else:
            dcap = [0] * m; dcap[k] = -1
            lower_rate = _tangent(n, arcs, x, zero_supply, dcap)

        # cost_high: cheapest path around arc k; the arc's cost can rise this
        # far before re-routing its flow elsewhere starts to pay.
        if fmin == 0:
            high = None
        else:
            high = _shortest(n, x, arcs, k, t, h, pot)

        # cost_low: cheapest path feeding arc k from the reverse direction;
        # the arc's cost can fall this far before pushing more flow through it
        # starts to pay.
        if fmax == u:
            low = None
        else:
            p = _shortest(n, x, arcs, k, h, t, pot)
            low = None if p is None else -p

        out_arcs.append({
            "id": problem["arcs"][k]["id"],
            "flow_min": fmin, "flow_max": fmax,
            "raise": raise_rate, "lower": lower_rate,
            "cost_low": low, "cost_high": high,
        })

    out_queries = []
    for q in problem.get("queries", []):
        ds = [0] * n
        dc = [0] * m
        for v, dv in q.get("supply", []):
            ds[v] += dv
        for k, dv in q.get("capacity", []):
            dc[k] += dv
        rate = _tangent(n, arcs, x, ds, dc) if sum(ds) == 0 else None
        out_queries.append({"id": q["id"], "rate": rate})

    # Corridors: range of the combined flow over all optimal flows.
    # Sum each member arc's flow_min / flow_max to get the corridor range.
    by_idx = {j: oa for j, oa in enumerate(out_arcs)}
    out_corridors = []
    for cdef in problem.get("corridors", []):
        idxs = cdef["arcs"]
        out_corridors.append({
            "id": cdef["id"],
            "flow_min": sum(by_idx[j]["flow_min"] for j in idxs),
            "flow_max": sum(by_idx[j]["flow_max"] for j in idxs),
        })

    return {"cost": V, "arcs": out_arcs, "queries": out_queries, "corridors": out_corridors}
