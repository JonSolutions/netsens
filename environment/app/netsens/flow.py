"""Exact integer min-cost flow (provided infrastructure; not part of the task).

    min_cost_flow(n, arcs, supply) -> None | (cost, flow, potential)

* ``n``      number of nodes, labelled 0..n-1
* ``arcs``   list of (tail, head, lower, upper, cost), all integers, lower <= upper
* ``supply`` list of n integers summing to zero (positive = source)

Returns ``None`` when no feasible flow exists.  Otherwise ``flow[k]`` is an
optimal integral flow on arc k and ``potential`` is an optimal dual: for every
arc, the reduced cost ``cost + potential[tail] - potential[head]`` is >= 0 when
the arc is below its upper bound and <= 0 when it is above its lower bound.
With this sign convention the optimal cost changes by ``-potential[v]`` per
unit of additional supply at v, whenever that dual is the only optimal one.

Successive shortest paths with Dijkstra on reduced costs; arcs with negative
cost start saturated so every residual cost is initially nonnegative.
"""
import heapq


def min_cost_flow(n, arcs, supply):
    excess = list(supply)
    base_cost = 0
    # residual graph: each original arc k -> forward edge 2k, backward edge 2k+1
    to, cap, cost, adj = [], [], [], [[] for _ in range(n)]
    start_flow = []
    for k, (t, h, lo, up, c) in enumerate(arcs):
        if lo > up:
            return None
        f0 = up if c < 0 else lo
        start_flow.append(f0)
        excess[t] -= f0
        excess[h] += f0
        base_cost += c * f0
        for a, b, cp, cs in ((t, h, up - f0, c), (h, t, f0 - lo, -c)):
            adj[a].append(len(to))
            to.append(b); cap.append(cp); cost.append(cs)
    if sum(excess) != 0:
        return None
    pot = [0] * n
    INF = float("inf")
    while True:
        sources = [v for v in range(n) if excess[v] > 0]
        if not sources:
            break
        dist = [INF] * n
        prev = [-1] * n
        heap = []
        for s in sources:
            dist[s] = 0
            heap.append((0, s))
        heapq.heapify(heap)
        while heap:
            d, v = heapq.heappop(heap)
            if d > dist[v]:
                continue
            for e in adj[v]:
                if cap[e] > 0:
                    w = to[e]
                    nd = d + cost[e] + pot[v] - pot[w]
                    if nd < dist[w]:
                        dist[w] = nd
                        prev[w] = e
                        heapq.heappush(heap, (nd, w))
        sink = None
        for v in range(n):
            if excess[v] < 0 and dist[v] < INF and (sink is None or dist[v] < dist[sink]):
                sink = v
        if sink is None:
            return None
        for v in range(n):
            if dist[v] < INF:
                pot[v] += dist[v]
        # walk back to the source that reached the sink
        path, v = [], sink
        while prev[v] != -1:
            e = prev[v]
            path.append(e)
            v = to[e ^ 1]
        amount = min(excess[v], -excess[sink], min((cap[e] for e in path), default=excess[v]))
        for e in path:
            cap[e] -= amount
            cap[e ^ 1] += amount
        excess[v] -= amount
        excess[sink] += amount
    flow = []
    total = base_cost
    for k, (t, h, lo, up, c) in enumerate(arcs):
        f = start_flow[k] + (cap[2 * k + 1] - (start_flow[k] - lo))
        flow.append(f)
        total += c * (f - start_flow[k])
    # optimal dual: shortest distances in the final residual graph
    dist = [0] * n
    for _ in range(n):
        changed = False
        for v in range(n):
            for e in adj[v]:
                if cap[e] > 0 and dist[v] + cost[e] < dist[to[e]]:
                    dist[to[e]] = dist[v] + cost[e]
                    changed = True
        if not changed:
            break
    return total, flow, dist
