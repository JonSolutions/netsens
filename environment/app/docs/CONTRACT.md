# netsens report contract

`python3 -m netsens report INPUT.json OUTPUT.json` writes a sensitivity report
for one min-cost flow network. This document is the contract; where the code
and this document disagree, the code is wrong.

## The network

`INPUT.json` holds:

- `nodes`: the number of nodes `n`, labelled `0 .. n-1`;
- `supply`: `n` integers summing to zero. Positive means the node ships that
  much, negative means it receives that much;
- `arcs`: a list of objects `{"id", "tail", "head", "capacity", "cost"}` with
  integer `capacity >= 0` and integer `cost` (possibly negative). Arcs are
  directed, `tail != head`, and parallel arcs may occur. An arc's position in
  this list is its *index*;
- `queries`: a list of objects `{"id", "supply", "capacity"}`, where `supply`
  is a list of `[node, change]` pairs and `capacity` is a list of
  `[arc index, change]` pairs, all integers. Repeated entries add up.
- `corridors`: a list of objects `{"id", "arcs"}`, where `arcs` is a list of
  two or more arc indices naming a group of lanes a planner tracks as one
  number (parallel lanes between the same two points, or several lanes a
  single capital project would touch together). May be absent or empty.

A *flow* assigns each arc a real amount between 0 and its capacity such that,
at every node, outflow minus inflow equals the node's supply. Its cost is the
sum of `cost * amount` over arcs. Every input has at least one flow.

Write `V` for the minimum cost over all flows, viewed as a function of the
supplies, the capacities and the costs. A flow achieving `V` is an *optimal
flow*. A network usually has many optimal flows, and the report describes all
of them, not any particular one.

## The report

`OUTPUT.json` is
`{"cost": ..., "arcs": [...], "queries": [...], "corridors": [...]}`.

`cost` is `V` for the given data.

`arcs` has one object per input arc, in input order, with keys `id` (copied
from the input), `flow_min`, `flow_max`, `raise`, `lower`, `cost_low` and
`cost_high`:

- `flow_min` and `flow_max` are the smallest and largest amounts the arc
  carries in any optimal flow.
- `raise` is the rate at which `V` changes when this arc's capacity is
  increased by a small amount `t > 0`: the limit of
  `(V(capacity + t) - V) / t` as `t` goes to 0 from above.
- `lower` is the same limit for a decrease, `(V(capacity - t) - V) / t`. If
  the network has no flow for every small `t > 0` (including when the capacity
  is already 0), `lower` is `null`.
- `cost_low` and `cost_high` describe how far this arc's cost can move, with
  all other data fixed, while `V` stays an affine function of it (its graph is
  a straight segment). `cost_high` is the largest value `h` such that `V` is
  affine in this arc's cost on the interval from the current cost to `h`.
  `cost_low` is the smallest value `l` such that `V` is affine on the interval
  from `l` to the current cost. Use
  `null` when there is no such bound (the interval extends to infinity).

`queries` has one object per input query, in input order, with keys `id` and
`rate`. A query describes a direction of change `d`: the listed changes to
supplies and capacities. `rate` is the limit of `(V(data + t*d) - V) / t` as
`t` goes to 0 from above, where `data + t*d` applies `t` times every listed
change. If the network has no flow for every small `t > 0`, `rate` is `null`.
In particular, a query whose supply changes do not sum to zero has rate
`null`.

For integer input data, every one of these values is an integer or `null`.
Write them as JSON integers.

`corridors` has one object per input corridor, in input order, with keys `id`
(copied from the input), `flow_min` and `flow_max`: the smallest and largest
value that the sum of flow over that corridor's arcs takes, together, in a
single optimal flow. Two of a corridor's arcs can each depend on the same
spare capacity somewhere else in the network, so their own best cases from
the `arcs` section above are not generally reachable in the same optimal
flow at once, and adding up each arc's own `flow_min` (or `flow_max`) does
not give the corridor's `flow_min` (or `flow_max`) in general.
`flow_min`/`flow_max` for a corridor are properties of the group as a whole,
over the same set of optimal flows the `arcs` section describes one lane at
a time.

## Limits

Networks have at most 100 nodes, 500 arcs, 40 queries and 6 corridors, each
corridor naming at most 6 arcs, with capacities and absolute costs below 1000.
A report must finish within 15 seconds on one CPU core.

## Library

`netsens/flow.py` provides an exact integer min-cost flow solver that returns
one optimal flow together with one optimal set of node potentials. It is
correct and is not part of what needs fixing.
