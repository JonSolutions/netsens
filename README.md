# degenerate-flow-sensitivity

## Difficulty

Capacity planners and grid operators rely on sensitivity reports: what one
more unit of capacity on a lane is worth, what one unit less costs, and how
far a lane's cost can drift before the optimal cost stops changing linearly.
With integer data a network almost always has many optimal flows and many
optimal dual prices. The textbook report, built from the one optimal solution
a solver happens to return, is then wrong: it reports capacity values of
arcs that other optimal plans leave unsaturated, cost ranges of the wrong
width, and finite numbers where the true answer is "infeasible". The legacy
report in the task does exactly this. It is correct on the three public
examples, which have a unique optimum, and wrong on every hidden network.

A correct report has to reason about the whole set of optimal solutions.
Re-solving the network for every perturbation gives exact answers but is far
too slow at the stated sizes (up to 90 nodes and 490 arcs in 15 seconds).
The 47 hidden networks are mostly synthetic and seeded: random degenerate
networks, tied-cost logistics networks with a hub, and chains of dense
clusters joined by fully used bridge arcs (where many true answers are null),
plus two small hand-built networks that isolate the corridor requirement
below on its own.

The per-arc theory above (complementary slackness, the zero-reduced-cost
residual graph, parametric breakpoints under total unimodularity) is standard
material, and a strong agent can, and generally does, reconstruct it from
first principles. What it doesn't get for free is the `corridors` field: the
report also has to give the smallest and largest *combined* flow across a
named group of arcs, over the same set of optimal flows, and that number is
not the sum of the group's individual `flow_min`/`flow_max` values. Two arcs
can each individually reach a high flow in some optimal plan, and yet no
single optimal plan gives both of them that flow at once, because the same
spare capacity somewhere else in the network is what each of them is relying
on. Getting this right means recognising that the same machinery used for one
arc's range (a min-cost flow on the zero-reduced-cost residual graph) still
works when the payoff is spread over several arcs at once, rather than
reapplying the single-arc formula per member and adding. That composition
step has no textbook name to recall; it has to be derived and then checked
against a constructed counterexample, which is exactly what `corridor_00` in
`tests/cases/` is for (two parallel lanes into a single downstream bottleneck:
each lane alone can carry up to 5 units, but the corridor total is pinned at
exactly 5 by the bottleneck, not the naive-sum answer of 10).

## Reference solution

`solution/report.py`. It solves once, then:

* flow ranges: the optimal flows are the feasible flows consistent with the
  optimal potentials' reduced costs, so an arc's range is its flow minus or
  plus a max-flow of re-routing through zero-reduced-cost residual arcs;
* one-sided rates (capacity raise/lower and query directions): the optimal
  value of a first-order min-cost flow for the change itself at the optimum
  (arcs inside their bounds move freely, arcs at a bound only away from it,
  capacity changes bind only on saturated arcs); infeasible means null;
* cost ranges: V is concave in one arc's cost with slope flow_min to the right
  and flow_max to the left; the breakpoints are the cheapest residual detours
  around the arc in optimal flows carrying flow_min or flow_max on it;
* corridors: the same zero-reduced-cost residual graph, but the min-cost flow
  solved on it scores +-1 per unit routed through a group member's own
  residual edge (instead of one arc's), so its optimum is the most (or least)
  the group's combined flow can move from its current total.

## Verification

`tests/test_hidden.py` collects only `/app/netsens/report.py`, runs it beside
pristine copies of the provided solver and CLI as an unprivileged user under a
15-second CPU limit, and compares every field exactly with sealed expected
reports in `tests/cases/`. Each expected report was confirmed at authoring time
by an independent implementation: `authoring/oracle.py` (its own
cycle-cancelling solver over exact fractions) for small, cluster and small
logistics networks, and the exact re-solve baseline `authoring/brute_fast.py`
for the larger networks. Both independent checks compute corridor ranges by
the same lexicographic re-solve already used for single-arc flow ranges
(minimize cost, then break ties in favour of the group's combined flow),
which shares no code with the reference's residual-graph shortcut.
`authoring/ablations/N1_corridor_naive.py` is byte-identical to the reference
except that its corridors are the sum of each member's own (correctly
computed) flow_min/flow_max; against the shipped cases it matches the
reference exactly on cost, arcs and queries and disagrees only on corridors,
and only on the 9 of 109 corridors (across `small_00/02/04/10`, `medium_08`,
`large_00/04`, `clusters_02`, and the hand-built `corridor_00`) where members
actually share capacity elsewhere in the network -- the hand-built
`corridor_01` control, where two arcs sit on disjoint paths, confirms the
naive sum is only wrong when there is a real interaction, not always.

## Layout

* `environment/app`: agent workspace (solver, CLI, legacy report, contract,
  examples, smoke tests).
* `solution/`: reference report and `solve.sh`.
* `tests/`: sealed verifier, pristine package copy, 47 cases, per-case CTRF.
* `authoring/`: generators, independent oracle, re-solve baseline, case
  builder, ablations and evidence. Not used at grading time.

Rebuild the hidden cases: `python3 authoring/build_cases.py` (aborts on any
disagreement between the reference and the independent checks).
