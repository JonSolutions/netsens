"""Ablation B1 (correct but definitional): every quantity by re-solving with the
provided solver, using integer-breakpoint shortcuts where valid.  This is the
'just perturb and re-solve' approach; it is exact but slow."""
from .flow import min_cost_flow


def report(problem):
    n = problem["nodes"]; b = problem["supply"]
    arcs = [(a["tail"], a["head"], a["capacity"], a["cost"]) for a in problem["arcs"]]
    m = len(arcs)
    def V(arcs_, b_=b, scale=1):
        r = min_cost_flow(n, [(t, h, 0, u, c) for t, h, u, c in arcs_], b_)
        return None if r is None else r
    base = V(arcs)
    V0 = base[0]
    K = 2 * sum(u for _, _, u, _ in arcs) + 1
    def lex(k, sign, costs=None):
        a2 = [(t, h, u, (c if costs is None or j != k else costs) * K + (sign if j == k else 0)) for j, (t, h, u, c) in enumerate(arcs)]
        return V(a2)[1][k]
    out = []
    bound = sum(abs(c) for *_, c in arcs) + 1
    for k, (t, h, u, c) in enumerate(arcs):
        fmin, fmax = lex(k, 1), lex(k, -1)
        a2 = list(arcs); a2[k] = (t, h, u + 1, c); raise_ = V(a2)[0] - V0
        if u == 0: lower = None
        else:
            a2[k] = (t, h, u - 1, c); r = V(a2); lower = None if r is None else r[0] - V0
        def slope_right(g): return lex(k, 1, g)
        def slope_left(g): return lex(k, -1, g)
        # cost_high: largest integer g>=c with slope_right(g)==fmin -> breakpoint = g+1 ... binary search
        if fmin == 0: high = None
        else:
            lo_, hi_ = c, c + bound
            if slope_left(hi_) == fmin: high = None
            else:
                while hi_ - lo_ > 1:
                    mid = (lo_ + hi_) // 2
                    if slope_left(mid) == fmin: lo_ = mid
                    else: hi_ = mid
                high = lo_
        if fmax == u: low = None
        else:
            lo_, hi_ = c - bound, c
            if slope_right(lo_) == fmax: low = None
            else:
                while hi_ - lo_ > 1:
                    mid = (lo_ + hi_) // 2
                    if slope_right(mid) == fmax: hi_ = mid
                    else: lo_ = mid
                low = hi_
        out.append({"id": problem["arcs"][k]["id"], "flow_min": fmin, "flow_max": fmax, "raise": raise_,
                    "lower": lower, "cost_low": low, "cost_high": high})
    qs = []
    for q in problem.get("queries", []):
        ds = [0] * n; dc = [0] * m
        for v, dv in q.get("supply", []): ds[v] += dv
        for j, dv in q.get("capacity", []): dc[j] += dv
        if sum(ds) != 0: qs.append({"id": q["id"], "rate": None}); continue
        L = sum(abs(x) for x in ds) + sum(abs(x) for x in dc)
        # exact with step 1/L after scaling everything by L
        a2 = [(t, h, u * L + dc[j], c) for j, (t, h, u, c) in enumerate(arcs)]
        if min(u for _, _, u, _ in a2) < 0: qs.append({"id": q["id"], "rate": None}); continue
        r = V(a2, [x * L + d for x, d in zip(b, ds)])
        qs.append({"id": q["id"], "rate": None if r is None else r[0] - V0 * L})
    corridors = []
    for cdef in problem.get("corridors", []):
        group = set(cdef["arcs"])
        def lex_group(sign, group=group):
            a2 = [(t, h, u, c * K + (sign if j in group else 0)) for j, (t, h, u, c) in enumerate(arcs)]
            return sum(V(a2)[1][j] for j in group)
        corridors.append({"id": cdef["id"], "flow_min": lex_group(1), "flow_max": lex_group(-1)})
    return {"cost": V0, "arcs": out, "queries": qs, "corridors": corridors}
