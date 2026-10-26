"""Deterministic network generators (authoring only)."""
import random


def _feasible_supply(r, n, arcs, total):
    # route `total` units along random directed paths to build a feasible supply
    out = {}
    for a in arcs:
        out.setdefault(a[0], []).append(a)
    b = [0] * n
    load = [0] * len(arcs)
    for _ in range(total):
        v = r.randrange(n); start = v
        steps = r.randint(1, 4)
        moved = False
        for _ in range(steps):
            opts = [k for k, a in enumerate(arcs) if a[0] == v and load[k] < a[2]]
            if not opts:
                break
            k = r.choice(opts); load[k] += 1; v = arcs[k][1]; moved = True
        if moved and v != start:
            b[start] += 1; b[v] -= 1
    return b


def _make_corridors(r, arcs, count=2):
    """Group a few arcs into named 'corridors' whose combined flow a planner
    tracks as one number.  Bias toward arcs that share an endpoint (parallel
    lanes, or lanes feeding/draining the same node) so a fair share of
    corridors have their arcs' individual best cases genuinely unreachable at
    the same time, rather than always being independent."""
    m = len(arcs)
    if m < 2:
        return []
    by_tail, by_head = {}, {}
    for k, (t, h, u, c) in enumerate(arcs):
        by_tail.setdefault(t, []).append(k)
        by_head.setdefault(h, []).append(k)
    pools = [g for g in by_tail.values() if len(g) >= 2] + [g for g in by_head.values() if len(g) >= 2]
    corridors, seen = [], set()
    attempts = 0
    while len(corridors) < count and attempts < count * 6:
        attempts += 1
        if pools and r.random() < 0.7:
            g = r.choice(pools)
            size = min(len(g), r.randint(2, 3))
            idxs = tuple(sorted(r.sample(g, size)))
        else:
            size = min(m, r.randint(2, 3))
            idxs = tuple(sorted(r.sample(range(m), size)))
        if len(idxs) < 2 or idxs in seen:
            continue
        seen.add(idxs)
        corridors.append(list(idxs))
    return corridors


def _with_corridors(problem, r, arc_tuples, count=2):
    problem["corridors"] = [{"id": f"c{i}", "arcs": idxs}
                             for i, idxs in enumerate(_make_corridors(r, arc_tuples, count))]
    return problem


def degenerate(seed, n, m, cost_set=(0, 1, 1, 2, 2, 3, -1), cap_set=(0, 1, 1, 2, 2, 3, 4), nq=3):
    r = random.Random(seed)
    arcs = []
    for _ in range(m):
        t = r.randrange(n); h = r.randrange(n)
        while h == t:
            h = r.randrange(n)
        arcs.append((t, h, r.choice(cap_set), r.choice(cost_set)))
    for _ in range(max(1, m // 6)):          # parallel twins with equal cost
        t, h, u, c = r.choice(arcs); arcs.append((t, h, r.choice(cap_set[1:]), c))
    b = _feasible_supply(r, n, arcs, r.randint(n, 3 * n))
    problem = {"nodes": n, "supply": b,
               "arcs": [{"id": f"a{k}", "tail": t, "head": h, "capacity": u, "cost": c}
                        for k, (t, h, u, c) in enumerate(arcs)],
               "queries": rich_queries(r, n, len(arcs), nq)}
    return _with_corridors(problem, r, arcs, count=2 + (len(arcs) > 40))


def rich_queries(r, n, m, nq):
    """Mix of unit transfers, multi-node shifts, capacity changes of size > 1,
    combined directions, and the occasional unbalanced (infeasible) shift."""
    qs = []
    for j in range(nq):
        kind = r.random()
        sup, capq = [], []
        if kind < 0.3:
            s, t = r.sample(range(n), 2); sup = [[s, 1], [t, -1]]
        elif kind < 0.55 and n >= 3:
            a, b_, c = r.sample(range(n), 3); w = r.randint(1, 3)
            sup = [[a, w + 1], [b_, -w], [c, -1]]
        elif kind < 0.8:
            capq = [[r.randrange(m), r.choice([-3, -2, -1, 1, 2, 3])] for _ in range(r.randint(1, 3))]
        elif kind < 0.95:
            s, t = r.sample(range(n), 2); sup = [[s, 2], [t, -2]]
            capq = [[r.randrange(m), r.choice([-2, -1, 1, 2])] for _ in range(r.randint(1, 2))]
        else:
            sup = [[r.randrange(n), 1]]
        qs.append({"id": f"q{j}", "supply": sup, "capacity": capq})
    return qs


def transport(seed, ns, nd, nq=6):
    """Bipartite logistics network with heavily tied lane costs and a hub."""
    r = random.Random(seed)
    n = ns + nd + 1
    hub = n - 1
    arcs = []
    for s in range(ns):
        for d in range(ns, ns + nd):
            if r.random() < 0.55:
                arcs.append((s, d, r.randint(0, 5), r.choice((3, 4, 4, 5, 5, 6))))
        arcs.append((s, hub, r.randint(2, 8), r.choice((1, 2, 2))))
    for d in range(ns, ns + nd):
        arcs.append((hub, d, r.randint(2, 8), r.choice((2, 3, 3))))
    b = _feasible_supply(r, n, arcs, r.randint(2 * n, 3 * n))
    problem = {"nodes": n, "supply": b,
               "arcs": [{"id": f"lane{k}", "tail": t, "head": h, "capacity": u, "cost": c}
                        for k, (t, h, u, c) in enumerate(arcs)],
               "queries": rich_queries(r, n, len(arcs), nq)}
    return _with_corridors(problem, r, arcs, count=2)


def generic(seed, n, m, nq=3):
    """Distinct wide-range costs and varied capacities: typically a unique optimum."""
    r = random.Random(seed)
    costs = r.sample(range(-40, 400), m)
    arcs = []
    for k in range(m):
        t = r.randrange(n); h = r.randrange(n)
        while h == t:
            h = r.randrange(n)
        arcs.append((t, h, r.randint(3, 17), costs[k]))
    b = _feasible_supply(r, n, arcs, r.randint(2 * n, 4 * n))
    queries = []
    for j in range(nq):
        s = r.randrange(n); t = r.randrange(n)
        sup = [[s, 1], [t, -1]] if s != t else []
        capq = [[r.randrange(m), r.choice([-1, 1, 2])] for _ in range(r.randint(0, 2))]
        queries.append({"id": f"q{j}", "supply": sup, "capacity": capq})
    return {"nodes": n, "supply": b,
            "arcs": [{"id": f"a{k}", "tail": t, "head": h, "capacity": u, "cost": c}
                     for k, (t, h, u, c) in enumerate(arcs)],
            "queries": queries}


def roomy(seed, n, m, nq=4):
    """Public-example shape: a high-cost two-way backbone ring keeps every small
    perturbation feasible, and distinct wide-range costs make the optimum unique."""
    r = random.Random(seed)
    arcs = []
    costs = r.sample(range(5, 300), m)
    for k in range(m):
        t = r.randrange(n); h = r.randrange(n)
        while h == t:
            h = r.randrange(n)
        arcs.append((t, h, r.randint(2, 9), costs[k]))
    ring = r.sample(range(700, 999), 2 * n)
    for v in range(n):
        arcs.append((v, (v + 1) % n, 60, ring[2 * v]))
        arcs.append(((v + 1) % n, v, 60, ring[2 * v + 1]))
    b = _feasible_supply(r, n, arcs[:m], r.randint(2 * n, 3 * n))
    queries = []
    for j in range(nq):
        s, t = r.sample(range(n), 2)
        capq = [[r.randrange(m), r.choice([-1, 1, 2])] for _ in range(r.randint(0, 2))]
        queries.append({"id": f"q{j}", "supply": [[s, 1], [t, -1]], "capacity": capq})
    return {"nodes": n, "supply": b,
            "arcs": [{"id": f"a{k}", "tail": t, "head": h, "capacity": u, "cost": c}
                     for k, (t, h, u, c) in enumerate(arcs)],
            "queries": queries}


def clusters(seed, k, size, nq=10):
    """Dense clusters joined by a few tight bridge arcs: many one-sided changes
    are infeasible (null) while the returned dual still prices them."""
    r = random.Random(seed)
    n = k * size
    arcs = []
    for c in range(k):
        base = c * size
        for _ in range(size * 3):
            t, h = r.sample(range(base, base + size), 2)
            arcs.append((t, h, r.choice((1, 2, 2, 3, 4)), r.choice((0, 1, 1, 2, 3))))
    for c in range(k - 1):                 # a chain, not a ring: no circulation
        for _ in range(r.randint(1, 2)):
            t = c * size + r.randrange(size)
            h = (c + 1) * size + r.randrange(size)
            arcs.append((t, h, r.choice((1, 2, 3)), r.choice((1, 2, 4))))
    b = _feasible_supply(r, n, arcs[:k * size * 3], r.randint(n, 2 * n))
    # Ship exactly each bridge's capacity across it, so every bridge is
    # saturated in every feasible flow and lowering it makes the network
    # infeasible.
    for t, h, u, c in arcs[k * size * 3:]:
        b[t] += u; b[h] -= u
    problem = {"nodes": n, "supply": b,
               "arcs": [{"id": f"e{k_}", "tail": t, "head": h, "capacity": u, "cost": c}
                        for k_, (t, h, u, c) in enumerate(arcs)],
               "queries": rich_queries(r, n, len(arcs), nq)}
    return _with_corridors(problem, r, arcs, count=2)
