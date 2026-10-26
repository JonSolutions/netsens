"""Independent oracle: every reported quantity recomputed from its definition.

Shares no code with the reference.  Its own min-cost flow is negative-cycle
cancelling over exact Fractions (a different algorithm from the provided
successive-shortest-path solver), started from a max-flow feasible flow.

* flow_min/flow_max: lexicographic re-solves (cost scaled, +-1 on the arc).
* one-sided rates: exact secant halving.  V is convex along any direction of
  (supply, capacity) change, so equal secants at t and t/2 prove V is affine on
  [0, t]; the secant is then the one-sided derivative exactly.
* cost ranges: V is concave in one arc's cost; the neighbouring breakpoints are
  found exactly by repeated tangent-line intersection (Eisner-Severance).
"""
from fractions import Fraction as F
from collections import deque


def _solve(n, arcs, supply):
    """arcs: (tail, head, cap, cost) with Fraction/int data. Returns (cost, flow) or None."""
    m = len(arcs)
    # feasible flow by max-flow from a super source
    S, T = n, n + 1
    edges = [[t, h, F(u)] for t, h, u, c in arcs]
    for v, b in enumerate(supply):
        if b > 0: edges.append([S, v, F(b)])
        if b < 0: edges.append([v, T, F(-b)])
    need = sum(F(b) for b in supply if b > 0)
    N = n + 2
    adj = [[] for _ in range(N)]; to = []; cap = []
    for u, v, c in edges:
        adj[u].append(len(to)); to.append(v); cap.append(c)
        adj[v].append(len(to)); to.append(u); cap.append(F(0))
    got = F(0)
    while got < need:
        prev = [-1] * N; prev[S] = -2; q = deque([S])
        while q and prev[T] == -1:
            u = q.popleft()
            for e in adj[u]:
                if cap[e] > 0 and prev[to[e]] == -1:
                    prev[to[e]] = e; q.append(to[e])
        if prev[T] == -1:
            return None
        push, v = need - got, T
        while v != S:
            e = prev[v]; push = min(push, cap[e]); v = to[e ^ 1]
        v = T
        while v != S:
            e = prev[v]; cap[e] -= push; cap[e ^ 1] += push; v = to[e ^ 1]
        got += push
    x = [F(arcs[k][2]) - cap[2 * k] for k in range(m)]
    # cancel negative cycles (Bellman-Ford from a virtual root)
    while True:
        dist = [F(0)] * n; pred = [None] * n; last = None
        for _ in range(n):
            last = None
            for k, (t, h, u, c) in enumerate(arcs):
                if x[k] < u and dist[t] + c < dist[h]:
                    dist[h] = dist[t] + c; pred[h] = (k, 1); last = h
                if x[k] > 0 and dist[h] - c < dist[t]:
                    dist[t] = dist[h] - c; pred[t] = (k, -1); last = t
            if last is None:
                break
        if last is None:
            break
        v = last
        for _ in range(n):
            k, s = pred[v]; v = arcs[k][0] if s == 1 else arcs[k][1]
        cyc, u0 = [], v
        while True:
            k, s = pred[v]; cyc.append((k, s)); v = arcs[k][0] if s == 1 else arcs[k][1]
            if v == u0:
                break
        delta = min((arcs[k][2] - x[k]) if s == 1 else x[k] for k, s in cyc)
        for k, s in cyc:
            x[k] += s * delta
    return sum(F(c) * x[k] for k, (t, h, u, c) in enumerate(arcs)), x


def _value(n, arcs, supply):
    r = _solve(n, arcs, supply)
    return None if r is None else r[0]


def _rate(n, arcs, supply, d_supply, d_cap, V0):
    """One-sided derivative of V along (d_supply, d_cap); None if infeasible."""
    t = F(1, 4)
    prev = None
    for _ in range(60):
        s2 = [b + t * d for b, d in zip(supply, d_supply)]
        a2 = [(tl, hd, u + t * dc, c) for (tl, hd, u, c), dc in zip(arcs, d_cap)]
        if min((u for _, _, u, _ in a2), default=0) < 0:
            val = None
        else:
            val = _value(n, a2, s2)
        if val is None:
            if prev is not None:
                raise RuntimeError('feasibility lost while halving')
            t /= 2
            continue
        sec = (val - V0) / t
        if prev is not None and sec == prev:
            return sec
        prev = sec
        t /= 2
    return None


def _cost_breakpoint(n, arcs, supply, k, direction):
    """Next breakpoint of the concave V(gamma) from the current cost of arc k."""
    c0 = F(arcs[k][3])
    bound = sum(abs(F(c)) for _, _, _, c in arcs) + 1

    def at(g):
        a2 = list(arcs); t, h, u, _ = a2[k]; a2[k] = (t, h, u, g)
        V, x = _solve(n, a2, supply)
        return V, x[k]

    def slope(g, side):
        # slope of V just to the right (side=+1) or left (side=-1) of g:
        # min / max flow on k over optimal flows at cost g (lexicographic)
        K = 2 * sum(F(u) for _, _, u, _ in arcs) + 1
        a2 = []
        for j, (t, h, u, c) in enumerate(arcs):
            cc = (g if j == k else F(c)) * K + (side if j == k else 0)
            a2.append((t, h, u, cc))
        _, x = _solve(n, a2, supply)
        return x[k]
    V0, _ = at(c0)
    s0 = slope(c0, direction)
    G = c0 + direction * bound
    VG, _ = at(G)
    if VG == V0 + s0 * (G - c0):
        return None
    while True:
        sG = slope(G, -direction)
        VG, _ = at(G)
        if sG == s0:
            raise RuntimeError('degenerate intersection')
        g = (VG - sG * G - V0 + s0 * c0) / (s0 - sG)
        Vg, _ = at(g)
        if Vg == V0 + s0 * (g - c0):
            return g
        G = g


def report(problem):
    n = problem["nodes"]
    supply = [F(b) for b in problem["supply"]]
    arcs = [(a["tail"], a["head"], F(a["capacity"]), F(a["cost"])) for a in problem["arcs"]]
    m = len(arcs)
    V0 = _value(n, arcs, supply)
    K = 2 * sum(u for _, _, u, _ in arcs) + 1
    out_arcs = []
    for k in range(m):
        lo_hi = []
        for sign in (1, -1):
            a2 = [(t, h, u, c * K + (sign if j == k else 0)) for j, (t, h, u, c) in enumerate(arcs)]
            _, x = _solve(n, a2, supply)
            lo_hi.append(x[k])
        zs = [F(0)] * n
        up = [F(0)] * m; up[k] = F(1)
        dn = [F(0)] * m; dn[k] = F(-1)
        out_arcs.append({
            "id": problem["arcs"][k]["id"],
            "flow_min": lo_hi[0], "flow_max": lo_hi[1],
            "raise": _rate(n, arcs, supply, zs, up, V0),
            "lower": _rate(n, arcs, supply, zs, dn, V0),
            "cost_low": _cost_breakpoint(n, arcs, supply, k, -1),
            "cost_high": _cost_breakpoint(n, arcs, supply, k, +1),
        })
    out_q = []
    for q in problem.get("queries", []):
        ds = [F(0)] * n; dc = [F(0)] * m
        for v, dv in q.get("supply", []): ds[v] += dv
        for j, dv in q.get("capacity", []): dc[j] += dv
        out_q.append({"id": q["id"], "rate": _rate(n, arcs, supply, ds, dc, V0) if sum(ds) == 0 else None})

    out_c = []
    for cdef in problem.get("corridors", []):
        group = set(cdef["arcs"])
        lo_hi = []
        for sign in (1, -1):
            a2 = [(t, h, u, c * K + (sign if j in group else 0)) for j, (t, h, u, c) in enumerate(arcs)]
            _, x = _solve(n, a2, supply)
            lo_hi.append(sum(x[j] for j in group))
        out_c.append({"id": cdef["id"], "flow_min": lo_hi[0], "flow_max": lo_hi[1]})

    def norm(v):
        if v is None: return None
        assert v.denominator == 1, v
        return int(v)
    for a in out_arcs:
        for key in list(a):
            if key != "id": a[key] = norm(a[key])
    for q in out_q:
        q["rate"] = norm(q["rate"])
    for c in out_c:
        for key in ("flow_min", "flow_max"):
            c[key] = norm(c[key])
    return {"cost": norm(V0), "arcs": out_arcs, "queries": out_q, "corridors": out_c}
